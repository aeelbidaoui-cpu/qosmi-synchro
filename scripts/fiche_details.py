#!/usr/bin/env python3
"""Détail des fiches dont le titre contient un texte (02/12/2026) : id, adresse, statut, canaux de vente, étiquettes,
type, préfixe des SKU, stock. Lecture seule ; ni prix d'achat ni fournisseur. Entrée : champ « fiche » du workflow theme."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8")).get("inputs") or {}
t = (ev.get("fiche") or "").strip()
s = Shopify()
d = s.gql("""query($q: String!) { products(first: 20, query: $q) { nodes { id handle title status productType tags createdAt
  resourcePublicationsV2(first: 10) { nodes { publication { name } isPublished } }
  variants(first: 20) { nodes { title sku barcode inventoryQuantity price } } } } }""", {"q": 'title:*%s*' % t.replace('"', '')})
for p in d["products"]["nodes"]:
    pubs = [x["publication"]["name"] for x in p["resourcePublicationsV2"]["nodes"] if x["isPublished"]]
    print("### %s | %s | %s | créé %s | type %s" % (p["id"].rsplit("/", 1)[-1], p["handle"], p["status"], p["createdAt"][:10], p["productType"]))
    print("    canaux : %s" % (", ".join(pubs) or "aucun"))
    print("    étiquettes : %s" % ", ".join(p["tags"][:12]))
    for v in p["variants"]["nodes"]:
        print("    - %s | SKU %s… | EAN %s | stock %s | %s €" % (v["title"], (v["sku"] or "")[:4], v["barcode"], v["inventoryQuantity"], v["price"]))
