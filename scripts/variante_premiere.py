#!/usr/bin/env python3
"""Met un format en 1re position sur une fiche (c'est celui que la page affiche à l'ouverture).
29/11/2026 (Amine : « faut que celui qui est affiché en premier c'est le parfum 80 ml et non 10 ml », Good Girl).
Variable FICHE : « adresse-de-la-fiche|80 ml » (plusieurs fiches séparées par « ; »). Le format est cherché au début du
nom de la variante ; si plusieurs variantes commencent pareil (normal, bon plan, testeur), on prend d'abord celle en vente
qui n'est pas un testeur, la normale avant le bon plan. La photo de ce format devient aussi la photo principale de la fiche
(vignette de la recherche et des collections). ESSAI=1 : affiche seulement."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
s = Shopify()
Q = """query($h: String!) { productByHandle(handle: $h) { id title variants(first: 50) { nodes { id title barcode position availableForSale media(first: 1) { nodes { id } } } }
  media(first: 30) { nodes { id } } } }"""
MP = """mutation($p: ID!, $m: [MoveInput!]!) { productReorderMedia(id: $p, moves: $m) { mediaUserErrors { field message } } }"""
M = """mutation($p: ID!, $pos: [ProductVariantPositionInput!]!) { productVariantsBulkReorder(productId: $p, positions: $pos) {
  userErrors { field message } } }"""
essai = os.environ.get("ESSAI") == "1"
for item in [x.strip() for x in (os.environ.get("FICHE") or "").split(";") if x.strip()]:
    h, fmt = [x.strip() for x in item.split("|", 1)]
    p = s.gql(Q, {"h": h})["productByHandle"]
    if not p:
        print("%s : fiche introuvable" % h); continue
    vs = sorted(p["variants"]["nodes"], key=lambda v: v["position"])
    print("%s — avant : %s" % (p["title"], " / ".join("%d. %s [%s]%s" % (v["position"], v["title"], v.get("barcode") or "", "" if v["availableForSale"] else " (épuisé)") for v in vs)))
    c = [v for v in vs if v["title"].lower().startswith(fmt.lower())]
    c.sort(key=lambda v: (not v["availableForSale"], "testeur" in v["title"].lower(), "bon plan" in v["title"].lower()))
    if not c:
        print("  format « %s » absent de la fiche" % fmt); continue
    choisi = c[0]
    # 29/11/2026 : la photo du format choisi passe aussi en 1re (c'est elle qu'on voit dans la recherche et les collections)
    photo = (choisi.get("media") or {}).get("nodes") or []
    medias = [m["id"] for m in p["media"]["nodes"]]
    if photo and medias and medias[0] != photo[0]["id"]:
        if essai:
            print("  (essai) sa photo passerait en 1re position (actuellement n° %d)" % (medias.index(photo[0]["id"]) + 1 if photo[0]["id"] in medias else 0))
        else:
            r = s.gql(MP, {"p": p["id"], "m": [{"id": photo[0]["id"], "newPosition": "0"}]})["productReorderMedia"]
            print("  photo : %s" % ("erreur %s" % r["mediaUserErrors"] if r["mediaUserErrors"] else "photo du format mise en 1re position"))
    elif not photo:
        print("  ce format n'a pas de photo propre : photo principale inchangée")
    if choisi["position"] == 1:
        print("  déjà en 1re position : %s" % choisi["title"]); continue
    if essai:
        print("  (essai) passerait en 1re position : %s" % choisi["title"]); continue
    r = s.gql(M, {"p": p["id"], "pos": [{"id": choisi["id"], "position": 1}]})["productVariantsBulkReorder"]
    print("  %s" % ("erreur : %s" % r["userErrors"] if r["userErrors"] else "→ « %s » en 1re position" % choisi["title"]))
    vs = sorted(s.gql(Q, {"h": h})["productByHandle"]["variants"]["nodes"], key=lambda v: v["position"])
    print("  après : %s" % " / ".join("%d. %s" % (v["position"], v["title"]) for v in vs))
