#!/usr/bin/env python3
"""Qosmi Wholesale sur Shopify B2B (29/11/2026, Amine : l'espace pro passe par Shopify).

Crée (une fois) puis tient à jour :
  - le marché B2B « Qosmi Wholesale » (toutes les entreprises clientes ; formule Basic : pas de catalogue par entreprise)
    et son catalogue (pour les entreprises pros validées par Amine) ;
  - sa publication : seulement les fiches du catalogue pro (actives sur le site) ;
  - sa liste de prix : prix fixe par format = prix pro HT calculé dans Supabase (règles privées).
Prix saisis TVA comprise si la boutique affiche ses prix TTC (taxesIncluded) : HT × 1,21. Un pro belge paie ainsi le HT
+ 21 % ; un pro d'un autre pays de l'UE avec n° de TVA valide est exonéré (autoliquidation) et paie le HT.
Le journal n'affiche que des nombres.
Usage : --essai (défaut) | --appliquer"""
import collections, json, os, re, sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
NOM = "Qosmi Wholesale"
TVA_BE = 1.21
# 04/12/2026 (Amine, après « ce ne sont pas des prix professionnels » d'une cliente pro) :
#  - le marché pro affiche les prix HORS TVA (TVA ajoutée au paiement) → prix fixés HT ;
#  - le prix pro reste sous le prix public : on envoie le prix public HT de chaque EAN, Supabase renvoie le prix pro
#    plafonné (règle et coûts privés, jamais ici).


def norm(e):
    return re.sub(r"\D", "", e or "").lstrip("0")


def prix_pros(publics=None):
    import wholesale_catalogue as wc
    import urllib.request
    req = urllib.request.Request(wc.URL_DEPOT, data=json.dumps({"lire": True, "publics": publics or {}}).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + wc.jeton_github(), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return {norm(e): v for e, v in json.loads(r.read())["prix"].items()}


def trouver(s):
    d = s.gql("""{ catalogs(first: 50, type: MARKET) { nodes { id title status
        priceList { id currency } publication { id } } } }""")["catalogs"]["nodes"]
    return next((c for c in d if c["title"] == NOM), None)


def marche_b2b(s):
    """Sur la formule Basic, un catalogue B2B passe par un « marché B2B » (toutes les entreprises clientes)."""
    d = s.gql("{ markets(first: 50) { nodes { id name status } } }")["markets"]["nodes"]
    m = next((x for x in d if x["name"] == NOM), None)
    if m:
        return m["id"]
    r = s.gql("""mutation($i: MarketCreateInput!) { marketCreate(input: $i) { market { id } userErrors { field message } } }""",
              {"i": {"name": NOM, "status": "ACTIVE",
                     "conditions": {"companyLocationsCondition": {"applicationLevel": "ALL"}}}})["marketCreate"]
    if r["userErrors"]:
        raise RuntimeError("marché B2B : %s" % r["userErrors"])
    print("marché B2B créé", flush=True)
    return r["market"]["id"]


def creer(s):
    c = s.gql("""mutation($i: CatalogCreateInput!) { catalogCreate(input: $i) { catalog { id } userErrors { field message } } }""",
              {"i": {"title": NOM, "status": "ACTIVE", "context": {"marketIds": [marche_b2b(s)]}}})["catalogCreate"]
    if c["userErrors"]:
        raise RuntimeError("catalogue : %s" % c["userErrors"])
    cid = c["catalog"]["id"]
    p = s.gql("""mutation($i: PublicationCreateInput!) { publicationCreate(input: $i) { publication { id } userErrors { field message } } }""",
              {"i": {"catalogId": cid, "defaultState": "EMPTY", "autoPublish": False}})["publicationCreate"]
    if p["userErrors"]:
        raise RuntimeError("publication : %s" % p["userErrors"])
    l = s.gql("""mutation($i: PriceListCreateInput!) { priceListCreate(input: $i) { priceList { id } userErrors { field message } } }""",
              {"i": {"name": NOM, "currency": "EUR", "catalogId": cid,
                     "parent": {"adjustment": {"type": "PERCENTAGE_DECREASE", "value": 0}}}})["priceListCreate"]
    if l["userErrors"]:
        raise RuntimeError("liste de prix : %s" % l["userErrors"])
    print("catalogue B2B créé", flush=True)
    return trouver(s)


def deja_publies(s, pub_id):
    ids, c = set(), None
    while True:
        d = s.gql("""query($id: ID!, $c: String) { publication(id: $id) { products(first: 250, after: $c) {
            pageInfo { hasNextPage endCursor } nodes { id } } } }""", {"id": pub_id, "c": c})["publication"]["products"]
        ids |= {n["id"] for n in d["nodes"]}
        if not d["pageInfo"]["hasNextPage"]:
            return ids
        c = d["pageInfo"]["endCursor"]


def prix_fixes(s, pl_id):
    out, c = {}, None
    while True:
        d = s.gql("""query($id: ID!, $c: String) { priceList(id: $id) { prices(first: 250, after: $c, originType: FIXED) {
            pageInfo { hasNextPage endCursor } nodes { variant { id } price { amount } } } } }""",
                  {"id": pl_id, "c": c})["priceList"]["prices"]
        for n in d["nodes"]:
            out[n["variant"]["id"]] = float(n["price"]["amount"])
        if not d["pageInfo"]["hasNextPage"]:
            return out
        c = d["pageInfo"]["endCursor"]


def main():
    from shopify_api import Shopify
    import wholesale_shopify as ws
    appliquer = "--appliquer" in sys.argv
    s = Shopify()
    ttc = bool(s.gql("{ shop { taxesIncluded } }")["shop"]["taxesIncluded"])
    if appliquer:
        r = s.gql("""mutation($id: ID!, $i: MarketUpdateInput!) { marketUpdate(id: $id, input: $i) {
          market { id } userErrors { field message } } }""",
                  {"id": marche_b2b(s), "i": {"priceInclusions": {"taxPricingStrategy": "ADD_TAXES_AT_CHECKOUT"}}})["marketUpdate"]
        if r["userErrors"]:
            raise RuntimeError("affichage HT refusé : %s" % r["userErrors"])
        print("marché pro : prix affichés hors TVA", flush=True)
    facteur = 1.0  # prix pro saisis HT (le marché pro ajoute la TVA au paiement)
    fiches, variantes = ws.boutique_complete(s)
    publics = {}
    for v in variantes:
        f = fiches.get(v["produit"])
        e = norm(v.get("barcode"))
        if f and f["status"] == "ACTIVE" and e and float(v.get("price") or 0) > 0:
            ht = float(v["price"]) / (TVA_BE if ttc else 1.0)
            publics[e] = round(min(publics.get(e, ht), ht), 2)
    prix = prix_pros(publics)
    print("prix pro ramenés sous le public : %d ; encore au niveau du public : %d" % (
        sum(1 for x in prix.values() if x.get("plafonne")), sum(1 for x in prix.values() if x.get("sous_public") is False)), flush=True)
    voulus = {}  # variante -> prix à saisir
    produits = set()
    for v in variantes:
        f = fiches.get(v["produit"])
        e = norm(v.get("barcode"))
        if not f or f["status"] != "ACTIVE" or e not in prix or prix[e]["prix_ht"] is None:
            continue
        voulus[v["id"]] = round(prix[e]["prix_ht"] * facteur, 2)
        produits.add(f["id"])
    print("boutique : prix %s ; catalogue pro : %d EAN ; sur le site : %d formats dans %d fiches"
          % ("TTC" if ttc else "HT", len(prix), len(voulus), len(produits)), flush=True)
    cat = trouver(s)
    if not cat:
        if not appliquer:
            print("ESSAI : le catalogue B2B « %s » serait créé, avec %d fiches et %d prix fixes" % (NOM, len(produits), len(voulus)))
            return
        cat = creer(s)
    pub, pl = cat["publication"]["id"], cat["priceList"]["id"]
    publies = deja_publies(s, pub)
    actuels = prix_fixes(s, pl)
    a_publier = sorted(produits - publies)
    a_retirer = sorted(publies - produits)
    a_fixer = [(vid, p) for vid, p in voulus.items() if abs(actuels.get(vid, -1) - p) > 0.004]
    a_effacer = sorted(set(actuels) - set(voulus))
    print("%s : %d fiches à ajouter, %d à retirer, %d prix à poser, %d prix à effacer"
          % ("MISE À JOUR" if appliquer else "ESSAI", len(a_publier), len(a_retirer), len(a_fixer), len(a_effacer)), flush=True)
    if not appliquer:
        return
    err = collections.Counter()
    M_PUB = """mutation($id: ID!, $i: PublicationUpdateInput!) { publicationUpdate(id: $id, input: $i) { userErrors { message } } }"""
    for i in range(0, len(a_publier), 50):
        if s.gql(M_PUB, {"id": pub, "i": {"publishablesToAdd": a_publier[i:i + 50]}})["publicationUpdate"]["userErrors"]:
            err["publication"] += 1
    for i in range(0, len(a_retirer), 50):
        if s.gql(M_PUB, {"id": pub, "i": {"publishablesToRemove": a_retirer[i:i + 50]}})["publicationUpdate"]["userErrors"]:
            err["retrait"] += 1
    M_PRIX = """mutation($id: ID!, $a: [PriceListPriceInput!]!, $d: [ID!]!) {
      priceListFixedPricesUpdate(priceListId: $id, pricesToAdd: $a, variantIdsToDelete: $d) { userErrors { field message } } }"""
    for i in range(0, max(len(a_fixer), len(a_effacer)), 250):
        a = [{"variantId": vid, "price": {"amount": "%.2f" % p, "currencyCode": "EUR"}} for vid, p in a_fixer[i:i + 250]]
        d = s.gql(M_PRIX, {"id": pl, "a": a, "d": a_effacer[i:i + 250]})["priceListFixedPricesUpdate"]
        if d["userErrors"]:
            err["prix"] += 1
            print("  erreur prix :", d["userErrors"][0]["message"][:160])
    print("FAIT ; erreurs :", dict(err))


if __name__ == "__main__":
    main()
