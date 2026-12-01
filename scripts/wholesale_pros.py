#!/usr/bin/env python3
"""Qosmi Wholesale : comptes pros (29/11/2026). Lancé à chaque passage de la synchro (toutes les heures).

1. Nouvelle demande d'accès (formulaire de qosmi.be/pages/wholesale, n° de TVA déjà vérifié sur VIES) :
   e-mail à wholesale@qosmi.be (→ contact@deway.be) avec un bouton « Valider / Refuser » (lien à jeton unique).
2. Pro validé par Amine : création de l'entreprise dans Shopify B2B (société, contact, adresse, n° de TVA ; commande en
   « commande provisoire » à vérifier), puis e-mail de bienvenue au pro (se connecter sur qosmi.be avec son e-mail).
Les pros voient alors les prix du catalogue B2B « Qosmi Wholesale » (marché B2B : toutes les entreprises).
Le journal n'affiche ni nom, ni e-mail, ni n° de TVA (dépôt public)."""
import json, os, re, smtplib, sys, urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import formataddr
from html import escape

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
BOITE = "contact@deway.be"
EXPEDITEUR = formataddr(("Qosmi Wholesale", "wholesale@qosmi.be"))
VALIDATION = "https://deway-admin.onrender.com/pro/admin/pro/%s?t=%s"
LOGO = "https://deway-admin.onrender.com/pro/logo.png"
ESSAI = "--essai" in sys.argv


def appel(corps):
    import wholesale_catalogue as wc
    req = urllib.request.Request(wc.URL_DEPOT, data=json.dumps(corps).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + wc.jeton_github(), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def maintenant():
    return datetime.now(timezone.utc).isoformat()


def envoyer(dest, sujet, html):
    m = EmailMessage()
    m["From"], m["To"], m["Reply-To"], m["Subject"] = EXPEDITEUR, dest, "wholesale@qosmi.be", sujet
    m.set_content(re.sub(r"<[^>]+>", " ", html))
    m.add_alternative(html, subtype="html")
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
        s.starttls()
        s.login(BOITE, re.sub(r"\s+", "", os.environ["GMAIL_APP_PASSWORD"]))
        s.send_message(m)


def gabarit(titre, corps):
    return ("<!doctype html><html><body style=\"margin:0;background:#f4f4f4;font-family:Helvetica,Arial,sans-serif;color:#111\">"
            "<table width=\"100%%\" cellpadding=\"0\" cellspacing=\"0\"><tr><td align=\"center\" style=\"padding:32px 12px\">"
            "<table width=\"560\" cellpadding=\"0\" cellspacing=\"0\" style=\"max-width:560px;background:#fff\">"
            "<tr><td style=\"padding:28px 32px 8px\"><img src=\"%s\" alt=\"Qosmi Wholesale\" width=\"220\" style=\"display:block\"></td></tr>"
            "<tr><td style=\"padding:16px 32px 32px;font-size:15px;line-height:1.55\"><h1 style=\"font-size:18px;font-weight:600;"
            "margin:0 0 16px\">%s</h1>%s</td></tr><tr><td style=\"padding:16px 32px;border-top:1px solid #eee;font-size:12px;"
            "color:#777\">Qosmi Wholesale · wholesale@qosmi.be</td></tr></table></td></tr></table></body></html>"
            % (LOGO, escape(titre), corps))


def bouton(url, texte):
    return ("<p style=\"margin:22px 0\"><a href=\"%s\" style=\"background:#111;color:#fff;padding:13px 22px;"
            "text-decoration:none;letter-spacing:.06em;text-transform:uppercase;font-size:13px\">%s</a></p>" % (url, texte))


def signaler(p):
    vies = {True: "valide", False: "NON valide", None: "VIES injoignable, à vérifier"}[p["vies_valide"]]
    lignes = [("Société", p["societe"]), ("TVA", "%s (%s)" % (p["tva"], vies)), ("Nom VIES", p.get("vies_nom") or "—"),
              ("Adresse VIES", p.get("vies_adresse") or "—"),
              ("Adresse donnée", "%s, %s %s" % (p["adresse"], p["code_postal"], p["ville"])),
              ("Contact", p["contact"]), ("Téléphone", p.get("telephone") or "—"), ("E-mail", p["email"]),
              ("Langue", p.get("langue") or "fr")]
    table = "".join("<tr><td style='color:#777;padding:4px 12px 4px 0'>%s</td><td>%s</td></tr>" % (escape(a), escape(str(b)))
                    for a, b in lignes)
    envoyer("wholesale@qosmi.be", "Wholesale : nouvelle demande de %s" % p["societe"],
            gabarit("Nouvelle demande d'accès pro", "<table>%s</table>%s<p style='color:#777;font-size:13px'>Après validation, "
                    "l'entreprise est créée dans Shopify et le pro reçoit son e-mail de bienvenue dans l'heure.</p>"
                    % (table, bouton(VALIDATION % (p["id"], p["jeton_validation"]), "Valider ou refuser"))))


BIENVENUE = {
    "fr": ("Votre compte Qosmi Wholesale est ouvert", "Bonjour %s,",
           "Le compte professionnel de <b>%s</b> est ouvert. Connectez-vous sur qosmi.be avec cette adresse e-mail : vous "
           "recevez un code de connexion, puis vous voyez nos prix professionnels sur tout le catalogue.",
           "Minimum de commande 200 € HT. Livraison à Bruxelles 15 € HT, offerte dès 500 € HT ; ailleurs sur devis ; retrait "
           "gratuit au dépôt sur rendez-vous. Remise de 2 % dès 1 000 € HT et de 4 % dès 2 500 € HT. Votre commande nous arrive pour vérification ; vous recevez ensuite la facture, à régler par virement.",
           "Se connecter", "https://qosmi.be/account/login"),
    "nl": ("Uw Qosmi Wholesale-account is open", "Beste %s,",
           "Het professionele account van <b>%s</b> is open. Log in op qosmi.nl met dit e-mailadres: u ontvangt een "
           "inlogcode en ziet daarna onze professionele prijzen in de hele catalogus.",
           "Minimumbestelling 200 € excl. btw. Levering in Brussel 15 € excl. btw, gratis vanaf 500 €; elders op offerte; gratis afhalen in ons depot op afspraak. Korting van 2 % vanaf "
           "1 000 € en 4 % vanaf 2 500 € excl. btw. Wij controleren uw bestelling en sturen u daarna de factuur, te betalen "
           "per overschrijving.", "Inloggen", "https://qosmi.nl/account/login"),
    "en": ("Your Qosmi Wholesale account is open", "Hello %s,",
           "The business account of <b>%s</b> is open. Log in on qosmi.be with this e-mail address: you receive a login code, "
           "then you see our trade prices across the whole catalogue.",
           "Minimum order €200 excl. VAT. Delivery in Brussels €15 excl. VAT, free from €500; elsewhere on quotation; free pick-up at our warehouse by appointment. 2% discount from €1,000 and 4% from "
           "€2,500 excl. VAT. We review your order, then send you the invoice, payable by bank transfer.",
           "Log in", "https://qosmi.be/account/login"),
}


def creer_entreprise(s, p):
    prenom, _, nom = p["contact"].strip().partition(" ")
    adresse = {"address1": p["adresse"], "zip": p["code_postal"], "city": p["ville"],
               "countryCode": "GR" if p["pays"] == "EL" else p["pays"], "recipient": p["societe"]}
    if p.get("telephone"):
        adresse["phone"] = p["telephone"]
    lieu = {"name": p["societe"], "shippingAddress": adresse, "billingSameAsShipping": True,
            "locale": p.get("langue") or "fr",
            "buyerExperienceConfiguration": {"checkoutToDraft": True, "editableShippingAddress": False}}
    if (p.get("tva") or "").strip():  # 01/12/2026 : un pro peut être ouvert par Amine avant d'avoir son n° de TVA
        lieu["taxRegistrationId"] = p["tva"].strip()
    contact = {"email": p["email"], "firstName": prenom or p["contact"], "lastName": nom or "",
               "locale": p.get("langue") or "fr"}
    M = """mutation($i: CompanyCreateInput!) { companyCreate(input: $i) {
      company { id contacts(first: 5) { nodes { id } } locations(first: 5) { nodes { id } } contactRoles(first: 10) { nodes { id name } } }
      userErrors { field message } } }"""
    d = s.gql(M, {"i": {"company": {"name": p["societe"], "externalId": "QW-" + p["id"][:8]},
                        "companyContact": contact, "companyLocation": lieu}})["companyCreate"]
    if d["userErrors"] and any("email" in (e.get("field") or [""])[-1].lower() or "taken" in e["message"].lower()
                               for e in d["userErrors"]):
        # le pro est déjà client du site : entreprise sans contact, puis son compte client devient le contact
        d = s.gql(M, {"i": {"company": {"name": p["societe"], "externalId": "QW-" + p["id"][:8]},
                            "companyLocation": lieu}})["companyCreate"]
        if d["userErrors"]:
            raise RuntimeError(d["userErrors"][0]["message"])
        cid = s.gql("query($q: String!) { customers(first: 1, query: $q) { nodes { id } } }",
                    {"q": "email:%s" % p["email"]})["customers"]["nodes"]
        if not cid:
            raise RuntimeError("client existant introuvable")
        r = s.gql("""mutation($c: ID!, $u: ID!) { companyAssignCustomerAsContact(companyId: $c, customerId: $u) {
            companyContact { id } userErrors { message } } }""", {"c": d["company"]["id"], "u": cid[0]["id"]})["companyAssignCustomerAsContact"]
        if r["userErrors"]:
            raise RuntimeError(r["userErrors"][0]["message"])
        d["company"]["contacts"]["nodes"] = [r["companyContact"]]
    elif d["userErrors"]:
        raise RuntimeError(d["userErrors"][0]["message"])
    c = d["company"]
    # le contact peut commander pour l'adresse de l'entreprise (rôle « Location admin » sinon le premier rôle)
    roles = c["contactRoles"]["nodes"]
    role = next((r for r in roles if "admin" in r["name"].lower()), roles[0] if roles else None)
    if role and c["contacts"]["nodes"] and c["locations"]["nodes"]:
        s.gql("""mutation($c: ID!, $r: ID!, $l: ID!) { companyContactAssignRole(companyContactId: $c, companyContactRoleId: $r,
            companyLocationId: $l) { userErrors { message } } }""",
              {"c": c["contacts"]["nodes"][0]["id"], "r": role["id"], "l": c["locations"]["nodes"][0]["id"]})
    return c["id"]


def main():
    d = appel({"pros": True})
    nouveaux, a_creer = d["nouveaux"], d["a_creer"]
    print("WHOLESALE PROS : %d nouvelle(s) demande(s), %d compte(s) à créer" % (len(nouveaux), len(a_creer)))
    if ESSAI:
        return
    for p in nouveaux:
        try:
            signaler(p)
            appel({"pro_maj": {"id": p["id"], "notifie_le": maintenant()}})
        except Exception as e:
            print("  signalement impossible :", type(e).__name__)
    if not a_creer:
        return
    from shopify_api import Shopify
    s = Shopify()
    for p in a_creer:
        try:
            cid = creer_entreprise(s, p)
            appel({"pro_maj": {"id": p["id"], "shopify_company_id": cid, "erreur_shopify": None}})
            t = BIENVENUE.get(p.get("langue") or "fr", BIENVENUE["fr"])
            envoyer(p["email"], t[0], gabarit(t[0], "<p>%s</p><p>%s</p><p>%s</p>%s" % (
                t[1] % escape(p["contact"]), t[2] % escape(p["societe"]), t[3], bouton(t[5], t[4]))))
            appel({"pro_maj": {"id": p["id"], "bienvenue_le": maintenant()}})
            print("  entreprise créée et e-mail envoyé")
        except Exception as e:
            appel({"pro_maj": {"id": p["id"], "erreur_shopify": str(e)[:300]}})
            print("  création impossible (détail dans Supabase, colonne erreur_shopify)")


if __name__ == "__main__":
    main()
