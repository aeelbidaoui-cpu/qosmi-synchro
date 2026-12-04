#!/usr/bin/env python3
"""Vérifie qu'un pro voit bien ses prix (04/12/2026 : une cliente pro dit voir les mêmes prix que le public).
Lecture seule. Journal = nombres et états seulement (aucun prix, aucune donnée personnelle)."""
import os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
import wholesale_b2b as wb

s = Shopify()
try:
    print("comptes clients :", s.gql("{ shop { customerAccountsV2 { customerAccountsVersion loginRequiredAtCheckout } } }")["shop"]["customerAccountsV2"])
except Exception as e:
    print("comptes clients illisibles :", str(e)[:150])
mk = s.gql("""{ markets(first: 50) { nodes { id name status type } } }""")["markets"]["nodes"]
m = next((x for x in mk if x["name"] == wb.NOM), None)
print("TVA du marché pro :", s.gql("""query($id: ID!) { market(id: $id) { priceInclusions { inclusiveTaxPricingStrategy } } }""", {"id": m["id"]})["market"]["priceInclusions"])
print("marché B2B :", m and {k: m[k] for k in ("status", "type")})
try:
    cond = s.gql("""query($id: ID!) { market(id: $id) { conditions { companyLocationsCondition { applicationLevel } } } }""", {"id": m["id"]})
    print("conditions du marché :", cond["market"]["conditions"])
except Exception as e:
    print("conditions illisibles :", str(e)[:200])
c = wb.trouver(s)
print("catalogue :", c and {"status": c["status"], "liste_de_prix": bool(c.get("priceList")), "publication": bool(c.get("publication"))})
fixes = wb.prix_fixes(s, c["priceList"]["id"])
print("prix pro fixés :", len(fixes))
# comparaison avec le prix public (rapport seulement)
ids = list(fixes)[:250]
d = s.gql("""query($ids: [ID!]!) { nodes(ids: $ids) { ... on ProductVariant { id price } } }""", {"ids": ids})["nodes"]
rap = [fixes[n["id"]] / (float(n["price"]) / 1.21) for n in d if n and float(n["price"]) > 0]  # pro HT / public HT
if rap:
    print("prix pro HT / prix public HT (250 formats) : médiane %.3f, min %.3f, max %.3f ; pro ≥ public : %d" % (
        statistics.median(rap), min(rap), max(rap), sum(1 for r in rap if r >= 0.999)))
# entreprises
co = s.gql("""{ companies(first: 20, sortKey: CREATED_AT, reverse: true) { nodes { id name contactsCount { count } mainContact { customer { id } }
  locations(first: 5) { nodes { id buyerExperienceConfiguration { checkoutToDraft paymentTermsTemplate { name } }
    catalogs(first: 5) { nodes { title status } } } } } } }""")["companies"]["nodes"]
for x in co:
    for l in x["locations"]["nodes"]:
        print("entreprise %s : contacts %s, contact principal %s, catalogues sur le site d'entreprise %s, commande -> brouillon %s" % (
            "SRL Celui" if "celui" in x["name"].lower() else "autre", x["contactsCount"]["count"], bool(x["mainContact"]),
            [k["title"] + "/" + k["status"] for k in l["catalogs"]["nodes"]], l["buyerExperienceConfiguration"] and l["buyerExperienceConfiguration"].get("checkoutToDraft")))
