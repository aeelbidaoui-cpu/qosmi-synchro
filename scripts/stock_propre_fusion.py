#!/usr/bin/env python3
"""Stock propre (dépôt) rangé dans la fiche du parfum (29/11/2026, Amine : « on peut centraliser dans 1 fiche ? et mettre
livraison en 24h sur ceux qu'on a au dépôt »).

Pour chaque format du stock propre (SKU « QD-<EAN> ») avec du stock :
  - si une fiche du même parfum existe (même EAN, sinon même nom + type + genre), on y ajoute un format
    « <contenance> · En stock » (NL « · Op voorraad ») : même prix que la fiche du stock propre, même stock, même coût.
    Le stock de l'ancienne fiche du stock propre passe à 0 (elle reste archivée) : pas de double compte.
  - sinon, la fiche du stock propre elle-même est remise en ligne si sa photo est bonne (étiquettes garder-en-ligne,
    stock-propre), son format renommé « <contenance> · En stock ».
Sur la fiche, le thème affiche « En stock chez nous : expédié sous 24 h (jours ouvrables) » quand ce format est choisi.
La synchro garde ces formats (nom de format différent des formats du grossiste, SKU hors « QS- »).
Usage : --essai (défaut, rien n'est modifié) | --appliquer"""
import collections, json, os, re, sys, time, urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
MOT = " · En stock"
MOT_NL = " · Op voorraad"

Q = """{ products { edges { node { id handle title status tags featuredMedia { status } options { name }
  variants { edges { node { id sku barcode price inventoryQuantity selectedOptions { name value }
    inventoryItem { id unitCost { amount } } } } } } } } }"""


def lire(s):
    d = s.gql("""mutation($q: String!) { bulkOperationRunQuery(query: $q) { bulkOperation { id } userErrors { message } } }""",
              {"q": Q})["bulkOperationRunQuery"]
    if d["userErrors"]:
        raise RuntimeError(d["userErrors"])
    while True:
        b = s.gql("query($id: ID!) { bulkOperation(id: $id) { status errorCode url } }",
                  {"id": d["bulkOperation"]["id"]})["bulkOperation"]
        if b["status"] in ("COMPLETED", "FAILED", "CANCELED", "EXPIRED"):
            break
        time.sleep(8)
    if b["status"] != "COMPLETED":
        raise RuntimeError(b.get("errorCode"))
    fiches = {}
    with urllib.request.urlopen(b["url"], timeout=300) as r:
        for l in r.read().decode("utf-8").splitlines():
            x = json.loads(l)
            if "__parentId" in x:
                fiches[x.pop("__parentId")].setdefault("variantes", []).append(x)
            else:
                x["variantes"] = []
                fiches[x["id"]] = x
    return fiches


def norm(e):
    return re.sub(r"\D", "", e or "").lstrip("0")


def sans_taille(titre):
    t = re.sub(r"\s*\((?:testeur|tester)\)", "", titre or "", flags=re.I)
    return re.sub(r"\s*\d+(?:[.,]\d+)?\s*ml\b", "", t, flags=re.I).strip()


def plan(fiches):
    import site_variantes as sv
    import site_synchro as ss
    vivantes = {pid: f for pid, f in fiches.items() if f["status"] in ("ACTIVE", "DRAFT")}
    par_ean, par_cle = collections.defaultdict(list), collections.defaultdict(list)
    for pid, f in vivantes.items():
        if "stock-propre" in (f.get("tags") or []) and all((v.get("sku") or "").startswith("QD-") for v in f["variantes"]):
            continue  # fiche du stock propre seule : pas une cible
        for v in f["variantes"]:
            if (v.get("sku") or "").startswith("QS-") and norm(v.get("barcode")):
                par_ean[norm(v["barcode"])].append(pid)
        k = sv.cle_fiche({"titre_fr": sans_taille(f["title"])})
        if k:
            par_cle[k].append(pid)
    actions = []
    for pid, f in fiches.items():
        if not f["variantes"] or not all((x.get("sku") or "").startswith("QD-") for x in f["variantes"]):
            continue  # seulement les fiches du stock propre (un format « En stock » déjà rangé ailleurs n'est pas repris)
        for v in f["variantes"]:
            sku = v.get("sku") or ""
            if not sku.startswith("QD-") or int(v.get("inventoryQuantity") or 0) <= 0:
                continue
            opts = {o["name"]: o["value"] for o in v.get("selectedOptions") or []}
            fmt = next(iter(opts.values()), "") if len(opts) == 1 else ""
            if not fmt or fmt == "Default Title":
                m = re.search(r"(\d+(?:[.,]\d+)?)\s*ml\b", f["title"], re.I)
                fmt = (m.group(1).replace(",", ".") + " ml") if m else "Format unique"
            fmt = fmt.replace(MOT, "")
            if "testeur" in f["title"].lower() and "testeur" not in fmt.lower():
                fmt += " – testeur"
            e = norm(v.get("barcode"))
            cible = None
            cands = [c for c in par_ean.get(e, []) if c != pid]
            if cands:
                cible = sorted(cands, key=lambda c: vivantes[c]["status"] != "ACTIVE")[0]
                raison = "même EAN"
            else:
                k = sv.cle_fiche({"titre_fr": sans_taille(f["title"])})
                cands = [c for c in par_cle.get(k, []) if c != pid] if k else []
                g = ss.genre_de(f["title"])
                memes = [c for c in cands if ss.genre_de(vivantes[c]["title"]) == g]
                if len(memes) == 1:
                    cible, raison = memes[0], "même parfum"
                elif len(cands) == 1 and (g in ("mixte", "") or ss.genre_de(vivantes[cands[0]]["title"]) in ("mixte", "")):
                    cible, raison = cands[0], "même parfum"
            if cible and len(vivantes[cible]["options"]) != 1:
                cible = None  # fiche à plusieurs options : on ne la touche pas
            cout = float(((v.get("inventoryItem") or {}).get("unitCost") or {}).get("amount") or 0)
            base = {"pid": pid, "variante": v["id"], "item": v["inventoryItem"]["id"], "sku": sku, "ean": v.get("barcode"),
                    "format": fmt, "prix": v["price"], "stock": int(v["inventoryQuantity"]), "cout": cout,
                    "titre": f["title"], "photo": (f.get("featuredMedia") or {}).get("status")}
            if cible:
                cf = vivantes[cible]
                deja = any((x.get("sku") or "") == sku for x in cf["variantes"])
                actions.append(dict(base, type="deja" if deja else "ajouter", cible=cible, cible_titre=cf["title"],
                                    cible_statut=cf["status"], option=cf["options"][0]["name"], raison=raison))
            else:
                actions.append(dict(base, type="fiche propre", statut=f["status"]))
    return actions


def appliquer(s, actions):
    import site_charger as sc
    import site_synchro as ss
    lieu = sc.lieu(s)
    M_CREER = """mutation($p: ID!, $v: [ProductVariantsBulkInput!]!) { productVariantsBulkCreate(productId: $p, variants: $v) {
      productVariants { id inventoryItem { id } } userErrors { field message } } }"""
    M_QTE = """mutation($i: InventorySetQuantitiesInput!, $cle: String!) { inventorySetQuantities(input: $i) @idempotent(key: $cle) {
      userErrors { message } } }"""
    M_VAR = """mutation($p: ID!, $v: [ProductVariantsBulkInput!]!) { productVariantsBulkUpdate(productId: $p, variants: $v) {
      userErrors { field message } } }"""
    M_STATUT = """mutation($p: ProductUpdateInput!) { productUpdate(product: $p) { userErrors { message } } }"""
    MT = """mutation($id: ID!, $t: [String!]!) { tagsAdd(id: $id, tags: $t) { userErrors { message } } }"""

    def stock(item, qte):
        import uuid
        e = s.gql(M_QTE, {"cle": str(uuid.uuid4()), "i": {
            "name": "available", "reason": "correction", "referenceDocumentUri": "qosmi://stock-propre-fusion",
            "quantities": [{"inventoryItemId": item, "locationId": lieu, "quantity": qte, "changeFromQuantity": None}]}})
        return e["inventorySetQuantities"]["userErrors"]

    ok, err, publier = collections.Counter(), [], []
    for a in actions:
        try:
            if a["type"] == "deja":  # format déjà rangé dans la fiche du parfum : l'ancienne fiche ne compte plus ce stock
                e = stock(a["item"], 0)
                if e:
                    raise RuntimeError(e[0]["message"])
                ok["ancien stock remis à 0"] += 1
            elif a["type"] == "ajouter":
                v = {"optionValues": [{"optionName": a["option"], "name": a["format"] + MOT}], "price": a["prix"],
                     "barcode": a["ean"], "inventoryPolicy": "DENY",
                     "inventoryItem": {"sku": a["sku"], "tracked": True, **({"cost": a["cout"]} if a["cout"] else {})},
                     "inventoryQuantities": [{"locationId": lieu, "availableQuantity": a["stock"]}]}
                d = s.gql(M_CREER, {"p": a["cible"], "v": [v]})["productVariantsBulkCreate"]
                if d["userErrors"]:
                    raise RuntimeError(d["userErrors"][0]["message"])
                e = stock(a["item"], 0)  # l'ancienne fiche (archivée) ne compte plus ce stock
                if e:
                    raise RuntimeError(e[0]["message"])
                s.gql(MT, {"id": a["cible"], "t": ["stock-propre"]})
                ok["format ajouté"] += 1
            elif a["type"] == "fiche propre":
                if a["photo"] != "READY":
                    ok["fiche propre sans photo, laissée"] += 1
                    continue
                opt = s.gql("query($id: ID!) { productVariant(id: $id) { selectedOptions { name value } } }",
                            {"id": a["variante"]})["productVariant"]["selectedOptions"]
                if len(opt) == 1 and opt[0]["name"] != "Title":
                    d = s.gql(M_VAR, {"p": a["pid"], "v": [{"id": a["variante"], "optionValues": [
                        {"optionName": opt[0]["name"], "name": a["format"] + MOT}]}]})["productVariantsBulkUpdate"]
                    if d["userErrors"]:
                        raise RuntimeError(d["userErrors"][0]["message"])
                s.gql(MT, {"id": a["pid"], "t": ["garder-en-ligne", "stock-propre"]})
                if a.get("statut") != "ACTIVE":
                    e = s.gql(M_STATUT, {"p": {"id": a["pid"], "status": "ACTIVE"}})["productUpdate"]["userErrors"]
                    if e:
                        raise RuntimeError(e[0]["message"])
                    publier.append(a["pid"])
                ok["fiche propre en ligne"] += 1
        except Exception as e:
            err.append("%s : %s" % (a["sku"], str(e)[:140]))
    if publier:
        ss.publier_fiches(s, publier)
    print("FAIT :", dict(ok), "| erreurs :", len(err))
    for x in err[:20]:
        print("  ", x)


def main():
    from shopify_api import Shopify
    s = Shopify()
    actions = plan(lire(s))
    c = collections.Counter(a["type"] for a in actions)
    print("STOCK PROPRE : %d formats avec stock -> %s" % (len(actions), dict(c)))
    print("  formats ajoutés sur une fiche en brouillon :", sum(1 for a in actions if a["type"] == "ajouter" and a["cible_statut"] != "ACTIVE"))
    print("  fiches propres sans bonne photo :", sum(1 for a in actions if a["type"] == "fiche propre" and a["photo"] != "READY"))
    for a in actions[:80]:
        if a["type"] in ("ajouter", "deja"):
            print("  + %s | %s%s → %s (%s, %s)" % (a["titre"][:60], a["format"], MOT, a["cible_titre"][:60], a["cible_statut"], a["raison"]))
        else:
            print("  = %s | %s%s (fiche propre, %s, photo %s)" % (a["titre"][:60], a["format"], MOT, a["statut"], a["photo"]))
    if "--appliquer" in sys.argv:
        appliquer(s, actions)


if __name__ == "__main__":
    main()
