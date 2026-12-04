#!/usr/bin/env python3
"""Lecture : comment le marché B2B gère la TVA dans l'affichage (introspection + état). Rien n'est modifié."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
s = Shopify()
for t in ("MarketPriceInclusions", "MarketPriceInclusionsInput", "MarketUpdateInput", "InclusiveTaxPricingStrategy", "TaxPricingStrategy"):
    try:
        d = s.gql('query($n: String!) { __type(name: $n) { name kind fields { name } inputFields { name } enumValues { name } } }', {"n": t})["__type"]
        print(t, json.dumps(d))
    except Exception as e:
        print(t, "?", str(e)[:150])
try:
    mk = s.gql("{ markets(first: 50) { nodes { name priceInclusions { inclusiveTaxPricingStrategy inclusiveDutiesPricingStrategy } } } }")
    print(json.dumps(mk))
except Exception as e:
    print("lecture priceInclusions :", str(e)[:300])
