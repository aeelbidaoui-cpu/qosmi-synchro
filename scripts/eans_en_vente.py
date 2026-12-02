#!/usr/bin/env python3
"""EAN des parfums que nous vendons (02/12/2026, Amine : « on prend que les parfums que nous vendons ») :
formats des fiches actives, en vente (disponibles), hors testeurs. Sert au relevé du concurrent de référence toutes les 6 h.
Sortie : rapports/theme/eans_en_vente.json (liste d'EAN sans zéros de tête). Le journal n'affiche que des comptes."""
import json, os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from shopify_api import Shopify  # noqa: E402

Q = """query($a: String) { productVariants(first: 250, after: $a, query: "product_status:active") {
  pageInfo { hasNextPage endCursor } nodes { barcode title availableForSale } } }"""
s = Shopify()
a, vs = None, []
while True:
    d = s.gql(Q, {"a": a})["productVariants"]
    vs += d["nodes"]
    if not d["pageInfo"]["hasNextPage"]:
        break
    a = d["pageInfo"]["endCursor"]
eans = sorted({(v.get("barcode") or "").strip().lstrip("0") for v in vs
               if v.get("availableForSale") and "testeur" not in (v.get("title") or "").lower()
               and (v.get("barcode") or "").strip().isdigit()})
os.makedirs(os.path.join(os.path.dirname(ICI), "rapports", "theme"), exist_ok=True)
json.dump(eans, open(os.path.join(os.path.dirname(ICI), "rapports", "theme", "eans_en_vente.json"), "w"))
print("Formats actifs : %d · EAN en vente (hors testeurs) : %d" % (len(vs), len(eans)))
