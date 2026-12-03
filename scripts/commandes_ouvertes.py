#!/usr/bin/env python3
"""Commandes payées pas encore envoyées (03/12/2026) : numéro, date, mode de livraison choisi, pays, articles.
Lecture seule ; aucune donnée personnelle imprimée (dépôt public). Champ « fiche » facultatif : un indice (code postal,
nom…) lu dans l'événement et masqué ; on marque seulement « ← correspond » sur la commande dont l'adresse le contient."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8")).get("inputs") or {}
indice = (ev.get("fiche") or "").strip().lower()
for m in indice.split():
    print("::add-mask::" + m)
s = Shopify()
d = s.gql("""{ orders(first: 50, query: "fulfillment_status:unfulfilled AND financial_status:paid AND status:open", sortKey: CREATED_AT, reverse: true) {
  nodes { name confirmationNumber createdAt displayFulfillmentStatus
  shippingLine { title code source } shippingAddress { countryCodeV2 zip city address1 lastName firstName }
  billingAddress { zip city lastName firstName address1 }
  lineItems(first: 10) { nodes { title quantity } } } } }""")["orders"]["nodes"]
for o in d:
    adr = " ".join(str(v) for a in (o["shippingAddress"], o["billingAddress"]) if a for v in a.values() if v).lower()
    ok = indice and all(m in adr for m in indice.split())
    print("%s · %s · %s · livraison : %s · adresse de livraison : %s %s%s" % (
        o["name"], o["confirmationNumber"], o["createdAt"][:16], (o["shippingLine"] or {}).get("title") or "—",
        "oui" if o["shippingAddress"] else "non", (o["shippingAddress"] or {}).get("countryCodeV2") or "",
        "  ← correspond" if ok else ""))
    for l in o["lineItems"]["nodes"]:
        print("    - %s × %s" % (l["quantity"], l["title"]))
