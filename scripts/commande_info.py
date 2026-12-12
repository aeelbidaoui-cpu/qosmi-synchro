#!/usr/bin/env python3
"""État d'une commande à partir de son numéro de confirmation (ex. J9HHM1G2E) ou de son numéro (#1009). 03/12/2026.
Lecture seule. Le dépôt est public : aucune donnée personnelle (ni nom, ni e-mail, ni adresse) n'est imprimée ;
seulement l'état, les articles et le pays."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8")).get("inputs") or {}
t = re.sub(r"[^A-Za-z0-9#]", "", ev.get("fiche") or "").upper()
s = Shopify()
q = "name:%s" % t if t.startswith("#") else "confirmation_number:%s" % t
d = s.gql("""query($q: String!) { orders(first: 5, query: $q, sortKey: CREATED_AT, reverse: true) { nodes { name confirmationNumber createdAt
  displayFinancialStatus displayFulfillmentStatus cancelledAt test sourceName customerAcceptsMarketing
  discountCodes totalDiscountsSet { shopMoney { amount } }
  customer { id state } shippingAddress { countryCodeV2 } totalPriceSet { shopMoney { amount } }
  lineItems(first: 20) { nodes { title quantity sku originalUnitPriceSet { shopMoney { amount } } discountedUnitPriceSet { shopMoney { amount } } variant { price } } } } } }""", {"q": q})["orders"]["nodes"]
if not d:
    print("AUCUNE COMMANDE pour", t)
for o in d:
    print("COMMANDE %s · confirmation %s · créée %s · paiement %s · envoi %s · annulée %s · test %s · canal %s · pays %s · %s €" % (
        o["name"], o["confirmationNumber"], o["createdAt"], o["displayFinancialStatus"], o["displayFulfillmentStatus"],
        o["cancelledAt"] or "non", o["test"], o["sourceName"], (o["shippingAddress"] or {}).get("countryCodeV2"),
        o["totalPriceSet"]["shopMoney"]["amount"]))
    print("    remise : %s € (codes : %s)" % (o["totalDiscountsSet"]["shopMoney"]["amount"], ", ".join(o["discountCodes"]) or "aucun"))
    print("    compte client : %s" % ((o["customer"] or {}).get("state") or "aucun (commande invitée)"))
    for l in o["lineItems"]["nodes"]:
        print("    - %s × %s (SKU %s…) · prix catalogue au moment de la commande %s € · payé %s € · prix de la fiche aujourd'hui %s €" % (
            l["quantity"], l["title"], (l["sku"] or "")[:4], l["originalUnitPriceSet"]["shopMoney"]["amount"],
            l["discountedUnitPriceSet"]["shopMoney"]["amount"], (l["variant"] or {}).get("price")))
