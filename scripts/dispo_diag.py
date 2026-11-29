#!/usr/bin/env python3
"""Diagnostic de disponibilité d'une fiche (lecture seule). 30/11/2026 (Amine : Wild Aoud « Épuisé » dans la collection Montale
mais achetable sur la fiche). Variable FICHES : adresses de fiches séparées par « ; ». Affiche pour chaque format : suivi du stock,
politique hors stock, quantités par emplacement (disponible / engagé / en main), « en vente », canaux de vente et catalogues."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
s = Shopify()
Q = """query($h: String!) { productByHandle(handle: $h) { id title status updatedAt totalInventory tracksInventory
  resourcePublicationsV2(first: 20) { nodes { isPublished publication { name } } }
  variants(first: 20) { nodes { id title sku inventoryPolicy availableForSale inventoryQuantity updatedAt
    inventoryItem { tracked inventoryLevels(first: 10) { nodes { location { name }
      quantities(names: ["available", "committed", "on_hand", "incoming", "reserved"]) { name quantity } } } } } } } }"""
QC = """{ catalogs(first: 20) { nodes { __typename title status publication { id } priceList { name } } } }"""
for h in [x.strip() for x in (os.environ.get("FICHES") or "").split(";") if x.strip()]:
    p = s.gql(Q, {"h": h})["productByHandle"]
    if not p:
        print(h, ": introuvable"); continue
    print("### %s [%s] modifiée %s · stock total %s · suivi %s" % (p["title"], p["status"], p["updatedAt"], p["totalInventory"], p["tracksInventory"]))
    print("  canaux : " + ", ".join("%s%s" % (n["publication"]["name"], "" if n["isPublished"] else " (NON publié)") for n in p["resourcePublicationsV2"]["nodes"]))
    for v in p["variants"]["nodes"]:
        niv = "; ".join("%s : %s" % (l["location"]["name"], " ".join("%s=%s" % (q["name"], q["quantity"]) for q in l["quantities"]))
                        for l in v["inventoryItem"]["inventoryLevels"]["nodes"])
        print("  - %s (%s) · suivi %s · hors stock %s · qté %s · en vente %s · modifiée %s\n      %s"
              % (v["title"], v["sku"], v["inventoryItem"]["tracked"], v["inventoryPolicy"], v["inventoryQuantity"],
                 v["availableForSale"], v["updatedAt"], niv))
try:
    print("catalogues :", "; ".join("%s %s (%s)" % (c["__typename"], c["title"], c["status"]) for c in s.gql(QC)["catalogs"]["nodes"]))
except Exception as e:
    print("catalogues illisibles :", str(e)[:150])
