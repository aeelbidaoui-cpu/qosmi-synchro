#!/usr/bin/env python3
"""Commande passée en « retrait sur place » par erreur → la passer en envoi (03/12/2026, Amine, commande #1005).
Modification de commande Shopify : la ligne « retrait » est remplacée par « Livraison à domicile » à 0 €, sans e-mail au
client. Ensuite, dans l'admin, la commande a un bouton « Traiter » où l'on ajoute le numéro de suivi.
Le dépôt est public : aucune donnée personnelle n'est imprimée (seulement l'état de la commande).
Champ `fiche` = numéro de commande (#1005)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify

ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8")).get("inputs") or {}
nom = "#" + re.sub(r"[^0-9]", "", ev.get("fiche") or "")
s = Shopify()
LIRE = """query($q: String!) { orders(first: 1, query: $q) { nodes { id name displayFulfillmentStatus
  shippingLines(first: 5) { nodes { id title source originalPriceSet { shopMoney { amount } } } }
  fulfillmentOrders(first: 10) { nodes { id status requestStatus deliveryMethod { methodType }
    supportedActions { action } } } } } }"""


def etat(titre):
    o = s.gql(LIRE, {"q": "name:%s" % nom})["orders"]["nodes"]
    if not o:
        sys.exit("AUCUNE COMMANDE " + nom)
    o = o[0]
    print("== %s : %s · envoi %s" % (titre, o["name"], o["displayFulfillmentStatus"]))
    for l in o["shippingLines"]["nodes"]:
        print("   ligne de livraison : %s (%s) %s €" % (l["title"], l["source"], l["originalPriceSet"]["shopMoney"]["amount"]))
    for f in o["fulfillmentOrders"]["nodes"]:
        print("   ordre d'expédition : %s · %s · %s · actions %s" % (f["status"], f["requestStatus"], f["deliveryMethod"]["methodType"],
              ",".join(a["action"] for a in f["supportedActions"])))
    return o


o = etat("AVANT")
if ev.get("essai") in ("true", True, "oui"):
    sys.exit(0)

def err(r, k):
    e = r[k].get("userErrors") or []
    if e:
        sys.exit("REFUS %s : %s" % (k, json.dumps(e, ensure_ascii=False)))
    return r[k]

r = err(s.gql("""mutation($id: ID!) { orderEditBegin(id: $id) { calculatedOrder { id
  shippingLines { id title stagedStatus } } userErrors { field message } } }""", {"id": o["id"]}), "orderEditBegin")
co = r["calculatedOrder"]
for l in co["shippingLines"]:
    err(s.gql("""mutation($id: ID!, $l: ID!) { orderEditRemoveShippingLine(id: $id, shippingLineId: $l) {
      calculatedOrder { id } userErrors { field message } } }""", {"id": co["id"], "l": l["id"]}), "orderEditRemoveShippingLine")
    print("   retirée :", l["title"])
err(s.gql("""mutation($id: ID!, $sl: OrderEditAddShippingLineInput!) { orderEditAddShippingLine(id: $id, shippingLine: $sl) {
  calculatedOrder { id } userErrors { field message } } }""",
          {"id": co["id"], "sl": {"title": "Livraison à domicile", "price": {"amount": "0.00", "currencyCode": "EUR"}}}),
    "orderEditAddShippingLine")
err(s.gql("""mutation($id: ID!) { orderEditCommit(id: $id, notifyCustomer: false,
  staffNote: "Retrait choisi par erreur : envoi à domicile offert (03/12/2026)") { order { id } userErrors { field message } } }""",
          {"id": co["id"]}), "orderEditCommit")
etat("APRÈS")
