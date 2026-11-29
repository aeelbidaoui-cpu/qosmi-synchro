#!/usr/bin/env python3
"""Qosmi Wholesale : remplit le catalogue de l'espace pro (29/11/2026, demande d'Amine).

Lit les listes des grossistes et le stock propre de la boutique, garde les parfums des grandes marques (+ tout le
stock propre), puis dépose fiches et prix d'achat dans Supabase (fonction qosmi-wholesale, jeton OIDC GitHub,
aucun secret partagé). Les règles de prix pro sont dans Supabase (table privée), PAS dans ce dépôt public.
Le journal n'affiche que des nombres. Usage : python scripts/wholesale_catalogue.py [--essai]"""
import json, os, re, sys, urllib.error, urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)
URL_DEPOT = "https://kvmphxitsaaphkewnyxo.supabase.co/functions/v1/qosmi-wholesale"

PARFUMS = {"eau de parfum", "eau de toilette", "perfume extract", "perfume", "eau de cologne", "parfum",
           "extrait de parfum", "eau fraiche"}
GRANDES = ["dior", "chanel", "yves saint laurent", "ysl", "giorgio armani", "armani", "lancome", "lancôme", "gucci",
           "prada", "versace", "hugo boss", "boss", "calvin klein", "paco rabanne", "rabanne", "carolina herrera",
           "jean paul gaultier", "givenchy", "dolce & gabbana", "dolce&gabbana", "burberry", "valentino", "montblanc",
           "mont blanc", "azzaro", "mugler", "thierry mugler", "lacoste", "chloe", "chloé", "narciso rodriguez",
           "marc jacobs", "tom ford", "viktor & rolf", "viktor&rolf", "kenzo", "hermes", "hermès", "guerlain",
           "bvlgari", "bulgari", "cartier", "davidoff", "issey miyake", "jimmy choo", "michael kors", "ralph lauren",
           "tommy hilfiger", "moschino", "diesel", "hugo", "emporio armani", "elie saab", "loewe", "chopard", "coach",
           "joop!", "joop", "cacharel", "nina ricci", "estee lauder", "estée lauder", "clinique", "escada",
           "bottega veneta", "salvatore ferragamo", "ferragamo", "dsquared2", "zadig & voltaire",
           "abercrombie & fitch", "police"]
TYPES_COURTS = {"edp": "Eau de Parfum", "edt": "Eau de Toilette", "edc": "Eau de Cologne", "parfum": "Parfum",
                "extrait": "Extrait de Parfum", "elixir": "Elixir", "cologne": "Eau de Cologne"}
EXCLUS_TRISTA = re.compile(r"\b(set|gift|coffret|body|lotion|cream|shower|deo|deodorant|mist|gel|balm|soap|"
                           r"miniature|mini|vial|sample)\b", re.I)
EST_PARFUM = re.compile(r"\b(edp|edt|edc|parfum|extrait|eau de|cologne|elixir)\b", re.I)


def norm(e):
    return re.sub(r"\D", "", e or "").lstrip("0")


def ean13(e):
    e = re.sub(r"\D", "", e or "")
    return e.zfill(13) if len(e) < 13 else e


def marque_en_tete(nom):
    bas = (nom or "").lower()
    for m in sorted(GRANDES, key=len, reverse=True):
        if bas.startswith(m + " "):
            return nom[:len(m)]
    return None


def lire_trista(t):
    """« Armaf Club De Nuit (L) EDP 105ml Tester » -> marque, nom, type, contenance, testeur."""
    nom = t["nom"] or ""
    marque = marque_en_tete(nom)
    reste = nom[len(marque):].strip() if marque else nom
    testeur = bool(re.search(r"\btester\b", reste, re.I))
    vol = re.search(r"(\d+(?:[.,]\d+)?)\s*ml\b", reste, re.I)
    typ = None
    for court, long_ in TYPES_COURTS.items():
        if re.search(r"\b%s\b" % court, reste, re.I):
            typ = long_
            break
    propre = re.sub(r"\((?:m|l|u|w|f)\)", " ", reste, flags=re.I)
    propre = re.sub(r"\b(edp|edt|edc|tester|eau de parfum|eau de toilette|eau de cologne)\b", " ", propre, flags=re.I)
    propre = re.sub(r"(\d+(?:[.,]\d+)?)\s*ml\b", " ", propre, flags=re.I)
    propre = re.sub(r"\s+", " ", propre).strip(" -–")
    return {"marque": marque, "nom": propre or reste, "type": typ,
            "contenance": (vol.group(1).replace(",", ".") + " ml") if vol else None, "testeur": testeur}


def interdits():
    try:
        d = json.load(open(os.path.join(RACINE, "config", "selection.json"), encoding="utf-8"))
        return {norm(e) for e in d.get("ean_interdits", {})}
    except (OSError, ValueError):
        return set()


def boutique():
    """Images des fiches (par EAN) et stock propre (SKU QD-) de la boutique."""
    from shopify_api import Shopify
    s = Shopify()
    Q = """query($c: String) { productVariants(first: 250, after: $c) { pageInfo { hasNextPage endCursor }
      nodes { sku barcode inventoryQuantity title image { url }
        product { title vendor productType featuredMedia { preview { image { url } } } }
        inventoryItem { unitCost { amount } } } } }"""
    images, propre, c = {}, [], None
    while True:
        d = s.gql(Q, {"c": c})["productVariants"]
        for v in d["nodes"]:
            e = norm(v["barcode"])
            p = v["product"] or {}
            img = (v.get("image") or {}).get("url") or ((((p.get("featuredMedia") or {}).get("preview") or {})
                                                         .get("image") or {}).get("url"))
            if e and img and e not in images:
                images[e] = img
            if (v["sku"] or "").startswith("QD-") and e:
                cout = float(((v["inventoryItem"] or {}).get("unitCost") or {}).get("amount") or 0)
                propre.append({"ean": e, "titre": p.get("title") or "", "marque": p.get("vendor") or "",
                               "variante": v["title"], "stock": max(0, v["inventoryQuantity"] or 0), "achat": cout,
                               "image": img})
        if not d["pageInfo"]["hasNextPage"]:
            break
        c = d["pageInfo"]["endCursor"]
    return images, propre


def lire_propre(p):
    """« Essential Parfums Bois Impérial — Eau de Parfum 100 ml » -> champs séparés."""
    titre, marque = p["titre"], p["marque"]
    nom, _, suite = titre.partition(" — ")
    if marque and nom.lower().startswith(marque.lower() + " "):
        nom = nom[len(marque):].strip()
    vol = re.search(r"(\d+(?:[.,]\d+)?)\s*ml\b", suite + " " + (p["variante"] or ""), re.I)
    typ = re.sub(r"(\d+(?:[.,]\d+)?)\s*ml\b", "", suite, flags=re.I).strip() or None
    return {"marque": marque or "—", "nom": nom.strip() or titre, "type": typ,
            "contenance": (vol.group(1).replace(",", ".") + " ml") if vol else None,
            "testeur": bool(re.search(r"testeur|tester", titre + " " + (p["variante"] or ""), re.I))}


def construire():
    from wholesale_analyse import grossiste, trista
    exclus = interdits()
    produits, sources = {}, []

    sol = [r for r in grossiste() if (r["type"] or "").lower() in PARFUMS and not r["coffret"] and not r["abime"]
           and r["achat"] > 0 and (r["marque"] or "").lower().strip() in GRANDES and norm(r["ean"])]
    for r in sol:
        e = norm(r["ean"])
        sources.append({"ean": ean13(e), "source": "soleluna", "achat": round(r["achat"], 2), "stock": r["stock"]})
        if r["stock"] > 0 and e not in produits:
            produits[e] = {"ean": ean13(e), "marque": r["marque"], "nom": r["titre"], "type": r["type"],
                           "contenance": r["vol"], "testeur": r["testeur"], "segment": "grandes"}

    tri = [t for t in trista() if t["achat"] > 0 and norm(t["ean"]) and EST_PARFUM.search(t["nom"] or "")
           and not EXCLUS_TRISTA.search(t["nom"] or "") and marque_en_tete(t["nom"])]
    for t in tri:
        e = norm(t["ean"])
        sources.append({"ean": ean13(e), "source": "trista", "achat": round(t["achat"], 2), "stock": t["stock"]})
        if t["stock"] > 0 and e not in produits:
            produits[e] = dict(lire_trista(t), ean=ean13(e), segment="grandes")

    images, propre = boutique()
    sans_cout = 0
    for p in propre:
        e = p["ean"]
        if p["achat"] <= 0:
            sans_cout += 1
            continue
        sources.append({"ean": ean13(e), "source": "propre", "achat": round(p["achat"], 2), "stock": p["stock"]})
        if p["stock"] > 0 and e not in produits:
            produits[e] = dict(lire_propre(p), ean=ean13(e), segment="stock")

    retires = 0
    for e, p in list(produits.items()):
        if e in exclus:
            del produits[e]
            retires += 1
            continue
        p["image"] = images.get(e)
    gardes = {p["ean"] for p in produits.values()}
    sources = [s for s in sources if s["ean"] in gardes]
    print("fiches : %d (grandes marques SoleLuna %d lignes, Trista %d lignes, stock propre %d ; %d avec photo ; "
          "%d stock propre sans coût ignorés ; %d EAN interdits retirés)"
          % (len(produits), len(sol), len(tri), len(propre), sum(1 for p in produits.values() if p["image"]),
             sans_cout, len(exclus & set(images) & set(produits))), flush=True)
    return list(produits.values()), sources


def jeton_github():
    url, tok = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not tok:
        raise RuntimeError("jeton OIDC GitHub indisponible (le workflow doit avoir « id-token: write »)")
    req = urllib.request.Request(url + "&audience=qosmi-wholesale", headers={"Authorization": "bearer " + tok})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())["value"]


def deposer(produits, sources):
    corps = json.dumps({"produits": produits, "sources": sources}, ensure_ascii=False).encode()
    req = urllib.request.Request(URL_DEPOT, data=corps, method="POST",
                                 headers={"Authorization": "Bearer " + jeton_github(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError("dépôt refusé : %s %s" % (e.code, e.read()[:300].decode("utf-8", "replace")))


def main():
    produits, sources = construire()
    if "--essai" in sys.argv:
        print("ESSAI : rien déposé (%d fiches, %d lignes de prix)" % (len(produits), len(sources)))
        return
    print("Supabase :", deposer(produits, sources)["ok"])


if __name__ == "__main__":
    main()
