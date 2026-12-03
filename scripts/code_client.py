#!/usr/bin/env python3
"""Code promo personnel pour un client (02/12/2026, Amine : « crée un code promo pour lui »).
Ramène UN format (EAN) au prix final convenu : remise = prix actuel de la fiche − prix final, sur ce seul format,
1 utilisation, 1 fois par client, valable N jours. Le dépôt est public : le code est lu dans l'événement du workflow
et masqué dans le journal ; le titre de la remise ne porte aucun nom de client.
Entrées du workflow code.yml : code, ean, prix_final (TTC), jours."""
import datetime as dt, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify  # noqa: E402

ev = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8")).get("inputs") or {}
code = re.sub(r"[^A-Z0-9-]", "", (ev.get("code") or "").upper())
print("::add-mask::" + code)
ean = re.sub(r"\D", "", ev.get("ean") or "")
final = float((ev.get("prix_final") or "0").replace(",", "."))
jours = int(ev.get("jours") or 7)
pct = float((ev.get("pourcentage") or "0").replace(",", ".") or 0)
if len(code) < 8:
    raise SystemExit("code de 8 caractères minimum")
if pct:
    # 03/12/2026 : code d'excuse « −X % sur la prochaine commande », toute la boutique, 1 utilisation
    s = Shopify()
    debut = dt.datetime.now(dt.timezone.utc)
    r = s.gql("""mutation($d: DiscountCodeBasicInput!) { discountCodeBasicCreate(basicCodeDiscount: $d) {
        codeDiscountNode { id } userErrors { field message } } }""", {"d": {
        "title": "Geste commercial %d %% %s" % (pct, debut.strftime("%d/%m/%Y %H:%M")), "code": code, "startsAt": debut.isoformat(),
        "endsAt": (debut + dt.timedelta(days=jours)).isoformat(),
        "customerGets": {"value": {"percentage": pct / 100}, "items": {"all": True}},
        "context": {"all": "ALL"}, "usageLimit": 1, "appliesOncePerCustomer": True,
        "combinesWith": {"orderDiscounts": False, "productDiscounts": False, "shippingDiscounts": True}}})["discountCodeBasicCreate"]
    if r["userErrors"]:
        raise SystemExit("code refusé : %s" % r["userErrors"])
    print("CODE CRÉÉ · −%g %% sur toute la commande · valable %d jours · 1 utilisation" % (pct, jours))
    raise SystemExit(0)
if not ean or final <= 0:
    raise SystemExit("ean et prix_final obligatoires (ou pourcentage)")

s = Shopify()
v = s.gql('query($q: String!) { productVariants(first: 5, query: $q) { nodes { id title price product { title status } } } }',
          {"q": "barcode:%s" % ean})["productVariants"]["nodes"]
v = [x for x in v if x["product"]["status"] == "ACTIVE"]
if not v:
    raise SystemExit("aucune fiche active avec cet EAN")
v = v[0]
prix = float(v["price"])
remise = round(prix - final, 2)
print("Fiche : %s · %s · prix actuel %.2f € → prix final %.2f € (remise %.2f €)" % (v["product"]["title"], v["title"], prix, final, remise))
if remise <= 0:
    raise SystemExit("le prix de la fiche n'est pas au-dessus du prix final : pas de code")
debut = dt.datetime.now(dt.timezone.utc)
r = s.gql("""mutation($d: DiscountCodeBasicInput!) { discountCodeBasicCreate(basicCodeDiscount: $d) {
    codeDiscountNode { id } userErrors { field message } } }""", {"d": {
    "title": "Prix convenu client %s" % debut.strftime("%d/%m/%Y %H:%M"), "code": code, "startsAt": debut.isoformat(),
    "endsAt": (debut + dt.timedelta(days=jours)).isoformat(),
    "customerGets": {"value": {"discountAmount": {"amount": "%.2f" % remise, "appliesOnEachItem": False}},
                     "items": {"products": {"productVariantsToAdd": [v["id"]]}}},
    "context": {"all": "ALL"}, "usageLimit": 1, "appliesOncePerCustomer": True,
    "combinesWith": {"orderDiscounts": False, "productDiscounts": False, "shippingDiscounts": True}}})["discountCodeBasicCreate"]
if r["userErrors"]:
    raise SystemExit("code refusé : %s" % r["userErrors"])
print("CODE CRÉÉ · valable %d jours · 1 utilisation" % jours)
