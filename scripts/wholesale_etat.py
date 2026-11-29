#!/usr/bin/env python3
"""Wholesale B2B (29/11/2026) : état avant construction. Droits de l'app, formule Shopify, comptes clients, B2B.
Lecture seule. N'affiche aucun prix ni nom de fournisseur."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
s = Shopify()
d = s.gql("""{ currentAppInstallation { accessScopes { handle } }
  shop { plan { displayName partnerDevelopment shopifyPlus } features { b2bCatalogs: storefront } } }""") if False else None
sc = s.gql("{ currentAppInstallation { accessScopes { handle } } }")["currentAppInstallation"]["accessScopes"]
h = sorted(x["handle"] for x in sc)
print("DROITS", ",".join(h))
for besoin in ("read_companies", "write_companies", "read_price_lists", "write_price_lists", "read_publications",
               "write_publications", "write_draft_orders", "read_customers", "write_customers", "read_markets", "write_markets"):
    print("  %s %s" % ("OK " if besoin in h else "MANQUE", besoin))
try:
    p = s.gql("{ shop { plan { displayName shopifyPlus } } }")["shop"]["plan"]
    print("FORMULE", p)
except Exception as e:
    print("FORMULE ?", str(e)[:200])
for q in ("{ companies(first: 1) { nodes { id } } }", "{ catalogs(first: 5) { nodes { id title status __typename } } }",
          "{ shop { customerAccountsV2 { customerAccountsVersion loginRequiredAtCheckout } } }"):
    try:
        print("LECTURE", q[:40], s.gql(q))
    except Exception as e:
        print("LECTURE", q[:40], "ERREUR", str(e)[:200])
