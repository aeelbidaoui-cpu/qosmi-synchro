#!/usr/bin/env python3
"""Qosmi Wholesale sur Shopify (29/11/2026, décision d'Amine à 11 h 09) : les pros achètent les fiches du site.
Une fiche du catalogue pro doit être ACTIVE (épuisée = reste en ligne, étiquette « garder-en-ligne ») ; celles sans
bonne photo restent masquées pour tout le monde jusqu'à ce qu'on trouve leur photo.

  --activer [--essai] : met en ligne les brouillons du catalogue pro qui ont une bonne photo (hors sélection ou hors
                 liste de la synchro), avec l'étiquette « garder-en-ligne » (la synchro ne les remasque plus ; sans stock,
                 ils restent affichés « épuisé »). Ceux sans bonne photo ne bougent pas (accord d'Amine, 29/11 11 h 09).
  --diagnostic : lecture seule. Classe chaque parfum du catalogue pro selon son état sur Shopify (rapport CSV dans
                 rapports/theme/wholesale_shopify.csv, aucun prix ni coût).
Le journal n'affiche que des nombres."""
import collections, csv, json, os, re, sys, time, urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)
RAPPORT = os.path.join(RACINE, "rapports", "theme")

Q_TOUT = """{ products { edges { node { id handle title status tags featuredMedia { status }
  variants { edges { node { id sku barcode inventoryQuantity price } } } } } } }"""


def boutique_complete(s):
    """Toutes les fiches (actives, brouillons, archivées) avec les codes-barres, en lecture groupée."""
    d = s.gql("""mutation($q: String!) { bulkOperationRunQuery(query: $q) { bulkOperation { id } userErrors { message } } }""",
              {"q": Q_TOUT})["bulkOperationRunQuery"]
    if d["userErrors"]:
        raise RuntimeError("lecture refusée : %s" % d["userErrors"])
    op = d["bulkOperation"]["id"]
    while True:
        b = s.gql("query($id: ID!) { bulkOperation(id: $id) { status errorCode url } }", {"id": op})["bulkOperation"]
        if b["status"] in ("COMPLETED", "FAILED", "CANCELED", "EXPIRED"):
            break
        time.sleep(8)
    if b["status"] != "COMPLETED":
        raise RuntimeError("lecture impossible (%s)" % b.get("errorCode"))
    produits = {}
    variantes = []
    with urllib.request.urlopen(b["url"], timeout=300) as r:
        for l in r.read().decode("utf-8").splitlines():
            x = json.loads(l)
            if "__parentId" in x:
                x["produit"] = x.pop("__parentId")
                variantes.append(x)
            else:
                produits[x["id"]] = x
    return produits, variantes


def norm(e):
    return re.sub(r"\D", "", e or "").lstrip("0")


A_ACTIVER = ("brouillon, hors sélection (photo ok)", "brouillon, hors liste de la synchro (photo ok)")


def diagnostic(rendre=False):
    import wholesale_catalogue as wc
    import site_synchro as ss
    import site_variantes as sv
    from shopify_api import Shopify
    pro, _ = wc.construire()  # fiches du catalogue pro (grandes marques SoleLuna + Trista + stock propre)
    eans_pro = {norm(p["ean"]): p for p in pro}
    # ce que la synchro pense de chaque parfum : bonne photo ? marque et catégorie dans la sélection ?
    sel = ss.selection()
    produits_sync = sv.preparer(exemples=False)
    avis = {}
    for p in produits_sync:
        dans_sel = sel is None or (p["marque"].lower() in sel[0] and p["type_fr"] in sel[1])
        for v in p["variantes"]:
            e = norm(v.get("ean"))
            if e:
                avis.setdefault(e, {"photo_ok": bool(p.get("photo_ok", True)), "selection": dans_sel})
    s = Shopify()
    fiches, variantes = boutique_complete(s)
    par_ean = collections.defaultdict(list)
    for v in variantes:
        e = norm(v.get("barcode"))
        if e:
            par_ean[e].append(v)
    lignes, cpt = [], collections.Counter()
    for e, p in eans_pro.items():
        vs = par_ean.get(e, [])
        statuts = {fiches[v["produit"]]["status"] for v in vs if v["produit"] in fiches}
        a = avis.get(e)
        if "ACTIVE" in statuts:
            cas = "active"
        elif not vs:
            cas = "sans fiche"
        elif a and not a["photo_ok"]:
            cas = "brouillon, sans bonne photo"
        elif "DRAFT" in statuts:
            f = next(fiches[v["produit"]] for v in vs if fiches.get(v["produit"], {}).get("status") == "DRAFT")
            media = (f.get("featuredMedia") or {}).get("status")
            if media != "READY":
                cas = "brouillon, photo non chargée"
            elif a and not a["selection"]:
                cas = "brouillon, hors sélection (photo ok)"
            elif a is None:
                cas = "brouillon, hors liste de la synchro (photo ok)"
            else:
                cas = "brouillon, photo ok (autre raison)"
        else:
            cas = "archivée"
        cpt[cas] += 1
        f0 = fiches.get(vs[0]["produit"]) if vs else None
        if cas in A_ACTIVER:
            f0 = next(fiches[v["produit"]] for v in vs if fiches.get(v["produit"], {}).get("status") == "DRAFT")
        lignes.append({"ean": p["ean"], "marque": p["marque"], "nom": p["nom"], "contenance": p.get("contenance") or "",
                       "testeur": "oui" if p.get("testeur") else "", "segment": p["segment"], "cas": cas,
                       "fiche": (f0 or {}).get("handle", ""), "statut": "/".join(sorted(statuts)),
                       "sku": " ".join(sorted({v.get("sku") or "" for v in vs})), "_id": (f0 or {}).get("id", "")})
    os.makedirs(RAPPORT, exist_ok=True)
    with open(os.path.join(RAPPORT, "wholesale_shopify.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in lignes[0].keys() if k != "_id"], delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(lignes, key=lambda x: (x["cas"], x["marque"].lower(), x["nom"].lower())))
    print("DIAGNOSTIC (%d parfums du catalogue pro)" % len(lignes))
    for cas, n in cpt.most_common():
        print("  %-45s %d" % (cas, n))
    seg = collections.Counter((x["segment"], x["cas"]) for x in lignes)
    print("par segment :", dict(seg))
    if rendre:
        return s, fiches, lignes


def activer(essai):
    import site_synchro as ss
    s, fiches, lignes = diagnostic(rendre=True)
    ids = sorted({x["_id"] for x in lignes if x["cas"] in A_ACTIVER and x["_id"]})
    print("%s : %d fiches à mettre en ligne (étiquette garder-en-ligne)" % ("ESSAI" if essai else "ACTIVATION", len(ids)))
    if essai:
        return
    M = """mutation($p: ProductUpdateInput!) { productUpdate(product: $p) { product { id status } userErrors { message } } }"""
    MT = """mutation($id: ID!, $t: [String!]!) { tagsAdd(id: $id, tags: $t) { userErrors { message } } }"""
    ok, err = [], 0
    for pid in ids:
        e = s.gql(MT, {"id": pid, "t": ["garder-en-ligne", "wholesale"]})["tagsAdd"]["userErrors"]
        d = s.gql(M, {"p": {"id": pid, "status": "ACTIVE"}})["productUpdate"]
        if e or d["userErrors"]:
            err += 1
            print("  erreur :", (e or d["userErrors"])[0]["message"][:120])
        else:
            ok.append(pid)
    ss.publier_fiches(s, ok)
    print("mises en ligne : %d, erreurs : %d" % (len(ok), err))


if __name__ == "__main__":
    if "--diagnostic" in sys.argv:
        diagnostic()
    elif "--activer" in sys.argv:
        activer("--essai" in sys.argv)
    else:
        sys.exit("usage : --diagnostic | --activer [--essai]")
