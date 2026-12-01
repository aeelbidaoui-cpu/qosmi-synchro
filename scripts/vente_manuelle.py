#!/usr/bin/env python3
"""Vente hors site (remise en main propre, paiement par virement) enregistrée comme commande Shopify. 01/12/2026.
Crée (ou retrouve) le client, crée un brouillon de commande et le termine « paiement en attente » : le stock baisse,
la commande apparaît dans Shopify et le tableau de bord ; Amine la marque payée à la réception du virement.
Le dépôt est public : le nom du client est lu dans l'événement du workflow (jamais dans une variable affichée)
et n'est jamais imprimé. Entrées du workflow vente.yml : client, ean, prix (TTC, vide = prix de la fiche), quantite, note."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify  # noqa: E402

ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8")).get("inputs") or {}
client = re.sub(r"\s+", " ", ev.get("client") or "").strip()
ean = re.sub(r"\D", "", ev.get("ean") or "")
prix = (ev.get("prix") or "").replace(",", ".").strip()
qte = int(ev.get("quantite") or 1)
note = (ev.get("note") or "").strip()
essai = str(ev.get("essai") or "").lower() == "true"
for mot in client.split():
    print("::add-mask::" + mot)
if not client or not ean:
    raise SystemExit("client et ean obligatoires")

s = Shopify()
v = s.gql('query($q: String!) { productVariants(first: 5, query: $q) { nodes { id sku price inventoryQuantity product { title status } } } }',
          {"q": "barcode:%s" % ean})["productVariants"]["nodes"]
v = sorted(v, key=lambda x: (not x["sku"].startswith("QD-"), -(x["inventoryQuantity"] or 0)))
if not v:
    raise SystemExit("aucune variante avec cet EAN")
v = v[0]
print("Produit : %s · SKU %s · prix fiche %s € · stock %s" % (v["product"]["title"], v["sku"], v["price"], v["inventoryQuantity"]))

prenom, _, nom = client.partition(" ")
c = s.gql('query($q: String!) { customers(first: 5, query: $q) { nodes { id firstName lastName } } }',
          {"q": 'first_name:"%s" last_name:"%s"' % (prenom, nom)})["customers"]["nodes"]
c = next((x for x in c if (x["firstName"] or "").lower() == prenom.lower() and (x["lastName"] or "").lower() == nom.lower()), None)
print("Client : %s" % ("existant" if c else "nouveau"))
if essai:
    raise SystemExit(0)
if not c:
    r = s.gql('mutation($i: CustomerInput!) { customerCreate(input: $i) { customer { id } userErrors { field message } } }',
              {"i": {"firstName": prenom, "lastName": nom or None, "tags": ["vente-directe"]}})["customerCreate"]
    if r["userErrors"]:
        raise SystemExit("client : %s" % r["userErrors"])
    c = r["customer"]

ligne = {"variantId": v["id"], "quantity": qte}
if prix and abs(float(prix) - float(v["price"])) > 0.001:
    ligne["priceOverride"] = {"amount": "%.2f" % float(prix), "currencyCode": "EUR"}
d = s.gql("""mutation($i: DraftOrderInput!) { draftOrderCreate(input: $i) { draftOrder { id totalPriceSet { shopMoney { amount } } }
  userErrors { field message } } }""",
          {"i": {"purchasingEntity": {"customerId": c["id"]}, "lineItems": [ligne],
                 "tags": ["remise-en-main-propre", "virement", "vente-directe"],
                 "note": note or "Remise en main propre. Paiement par virement sur le compte de Deway BV."}})["draftOrderCreate"]
if d["userErrors"]:
    raise SystemExit("brouillon : %s" % d["userErrors"])
o = s.gql("""mutation($id: ID!) { draftOrderComplete(id: $id, paymentPending: true) { draftOrder { order { id name
  displayFinancialStatus totalPriceSet { shopMoney { amount } } } } userErrors { field message } } }""",
          {"id": d["draftOrder"]["id"]})["draftOrderComplete"]
if o["userErrors"]:
    raise SystemExit("commande : %s" % o["userErrors"])
o = o["draftOrder"]["order"]
print("COMMANDE %s · %s € · %s" % (o["name"], o["totalPriceSet"]["shopMoney"]["amount"], o["displayFinancialStatus"]))
