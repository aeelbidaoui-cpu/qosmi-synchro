#!/usr/bin/env python3
"""Supprime l'essai Qosmi Wholesale du 29/11/2026 (accord d'Amine) : brouillons de commande de l'entreprise d'essai, puis
l'entreprise elle-même (le compte client reste). Cible stricte : nom de société commençant par « ESSAI Deway »."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify

s = Shopify()
cs = [c for c in s.gql('{ companies(first: 10, query: "name:ESSAI*") { nodes { id name } } }')["companies"]["nodes"]
      if c["name"].startswith("ESSAI Deway")]
print("entreprises d'essai :", len(cs))
for c in cs:
    d = s.gql("""{ draftOrders(first: 50) { nodes { id status purchasingEntity { ... on PurchasingCompany { company { id } } } } } }""")
    brouillons = [x["id"] for x in d["draftOrders"]["nodes"]
                  if ((x.get("purchasingEntity") or {}).get("company") or {}).get("id") == c["id"] and x["status"] != "COMPLETED"]
    for b in brouillons:
        e = s.gql("mutation($i: DraftOrderDeleteInput!) { draftOrderDelete(input: $i) { userErrors { message } } }", {"i": {"id": b}})
        print("brouillon supprimé" if not e["draftOrderDelete"]["userErrors"] else "brouillon : %s" % e["draftOrderDelete"]["userErrors"])
    e = s.gql("mutation($id: ID!) { companyDelete(id: $id) { deletedCompanyId userErrors { message } } }", {"id": c["id"]})["companyDelete"]
    print("entreprise supprimée" if e["deletedCompanyId"] else "entreprise : %s" % e["userErrors"])
