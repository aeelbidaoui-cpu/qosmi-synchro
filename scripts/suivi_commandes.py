#!/usr/bin/env python3
"""Messages de suivi de commande (26/11/2026, demande d'Amine).

Le client est prévenu à chaque étape :
  1. commande reçue      → e-mail Shopify « Confirmation de commande » (déjà en place) ;
  2. prise en compte     → 04/12/2026 (Amine) : automatique, le jour ouvrable qui suit la commande (dès 9 h, heure belge,
                           lundi-vendredi hors jours fériés) : « ta commande est prise en compte, on la prépare, tu recevras
                           un e-mail avec ton numéro de suivi dès que le colis part », puis étiquette « msg-preparation ».
                           L'étiquette « preparation » posée par Amine l'envoie tout de suite. Commandes passées depuis le
                           04/12/2026 seulement. Rien n'est envoyé si l'app ne peut pas poser d'étiquette (évite les doublons) ;
  3. expédiée            → e-mail Shopify « Confirmation d'expédition » (envoyé quand l'étiquette Mondial Relay est créée,
                           scripts/mondial_relay.py, avec le lien de suivi) ;
  2 bis. avance          → 07/12/2026 (Amine) : « Ta commande avance » si rien n'est parti 4 jours ouvrables après la
                           commande (étiquette « msg-avance-1 »), « Des nouvelles de ta commande » à 8 (« msg-avance-2 ») ;
  4. livrée              → e-mail Shopify « Livrée » (suivi du transporteur) ; ce script relève les commandes livrées
                           (étiquette « msg-livree ») et signale celles en route depuis longtemps ;
  5. après               → 07/12/2026 (Amine) : « Ton parfum est bien arrivé ? » 3 jours après la livraison (conseils,
                           lien d'avis, aide ; étiquette « msg-apres ») ;
  6. avis                → invitation Trustpilot (app Trustpilot, réglée le 25/11/2026).

Lancé à chaque passage de la synchro horaire. E-mails envoyés au nom de Qosmi <contact@qosmi.be> (Gmail de Deway).

  python3 scripts/suivi_commandes.py           # envoie
  python3 scripts/suivi_commandes.py --essai   # montre ce qui serait envoyé, n'envoie rien
"""
import html, os, re, smtplib, sys
from email.message import EmailMessage
from email.utils import formataddr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# 26/11/2026 : expéditeur confirmé (qosmi.be alias de domaine du Workspace Deway, DKIM google._domainkey.qosmi.be actif).
ACTIF = True
ESSAI = "--essai" in sys.argv or not ACTIF
BOITE = "contact@deway.be"
EXPEDITEUR = formataddr(("Qosmi", "contact@qosmi.be"))
LOGO = "https://qosmi.be/cdn/shop/files/qosmi-logo.png?height=90"

TEXTES = {
    "fr": ("Ta commande %s est bien prise en compte",
           "Bonjour %s,",
           "Nous avons bien pris en compte ta commande <strong>%s</strong> et nous la préparons : chaque parfum est vérifié et emballé avec soin.",
           "Pas d'inquiétude : dès que ton colis part, tu reçois un e-mail avec ton numéro de suivi pour suivre ta livraison.",
           "Voir ma commande",
           "Une question ? Réponds simplement à cet e-mail ou écris-nous sur WhatsApp au +32 465 43 63 29."),
    "nl": ("Je bestelling %s is goed ontvangen",
           "Hallo %s,",
           "We hebben je bestelling <strong>%s</strong> goed ontvangen en maken ze klaar: elk parfum wordt gecontroleerd en zorgvuldig verpakt.",
           "Geen zorgen: zodra je pakket vertrekt, krijg je een e-mail met je trackingnummer om je levering te volgen.",
           "Bekijk mijn bestelling",
           "Een vraag? Antwoord gewoon op deze e-mail of stuur ons een WhatsApp op +32 465 43 63 29."),
    "en": ("Your order %s has been received",
           "Hello %s,",
           "We have received your order <strong>%s</strong> and are preparing it: every fragrance is checked and packed with care.",
           "No worries: as soon as your parcel leaves, you will receive an email with your tracking number to follow your delivery.",
           "View my order",
           "A question? Just reply to this email or message us on WhatsApp at +32 465 43 63 29."),
}

# 07/12/2026 (Amine) : « Ta commande avance » si rien n'est parti après 4 jours ouvrables (et une 2e fois après 8),
# « Tout s'est bien passé ? » 3 jours après la livraison. Jamais de délai dans les e-mails (règle d'Amine).
AVANCE_1 = {
    "fr": ("Ta commande %s avance", "Bonjour %s,",
           "Petite nouvelle de ta commande <strong>%s</strong> : elle suit son cours. Ton parfum arrive à notre atelier, où nous le vérifions et l'emballons avec soin avant de l'envoyer.",
           "Dès que ton colis part, tu reçois un e-mail avec ton numéro de suivi.",
           "Voir ma commande", TEXTES["fr"][5]),
    "nl": ("Je bestelling %s is onderweg naar ons atelier", "Hallo %s,",
           "Even een update over je bestelling <strong>%s</strong>: alles loopt volgens plan. Je parfum komt aan in ons atelier, waar we het controleren en zorgvuldig verpakken voor we het versturen.",
           "Zodra je pakket vertrekt, krijg je een e-mail met je trackingnummer.",
           "Bekijk mijn bestelling", TEXTES["nl"][5]),
    "en": ("Your order %s is on its way to us", "Hello %s,",
           "A quick update on your order <strong>%s</strong>: everything is on track. Your fragrance is arriving at our workshop, where we check it and pack it with care before sending it.",
           "As soon as your parcel leaves, you will receive an email with your tracking number.",
           "View my order", TEXTES["en"][5]),
}
AVANCE_2 = {
    "fr": ("Des nouvelles de ta commande %s", "Bonjour %s,",
           "Ta commande <strong>%s</strong> est toujours en préparation chez nous. Merci pour ta patience : nous ne l'oublions pas.",
           "Tu reçois ton numéro de suivi dès que le colis part.",
           "Voir ma commande", TEXTES["fr"][5]),
    "nl": ("Nieuws over je bestelling %s", "Hallo %s,",
           "Je bestelling <strong>%s</strong> wordt nog steeds bij ons klaargemaakt. Bedankt voor je geduld: we vergeten je niet.",
           "Je krijgt je trackingnummer zodra het pakket vertrekt.",
           "Bekijk mijn bestelling", TEXTES["nl"][5]),
    "en": ("News about your order %s", "Hello %s,",
           "Your order <strong>%s</strong> is still being prepared at our place. Thank you for your patience: we haven't forgotten you.",
           "You will receive your tracking number as soon as the parcel leaves.",
           "View my order", TEXTES["en"][5]),
}
APRES = {
    "fr": ("Ton parfum est bien arrivé ? (%s)", "Bonjour %s,",
           "Ta commande <strong>%s</strong> a été livrée : nous espérons que ton parfum te plaît.",
           "Pour qu'il tienne plus longtemps, vaporise-le sur une peau propre et hydratée (poignets, cou), sans frotter, et garde le flacon à l'abri de la lumière et de la chaleur.",
           "Donner mon avis",
           "Ton avis aide d'autres clients à nous découvrir : merci !",
           "Un souci avec ton colis ou ton parfum ? Réponds simplement à cet e-mail : nous trouvons une solution avec toi."),
    "nl": ("Is je parfum goed aangekomen? (%s)", "Hallo %s,",
           "Je bestelling <strong>%s</strong> is geleverd: we hopen dat je parfum je bevalt.",
           "Zo blijft het langer hangen: spray het op een propere, gehydrateerde huid (polsen, hals), zonder te wrijven, en bewaar de fles uit het licht en weg van warmte.",
           "Geef je mening",
           "Je review helpt andere klanten om ons te leren kennen: bedankt!",
           "Een probleem met je pakket of je parfum? Antwoord gewoon op deze e-mail: we zoeken samen een oplossing."),
    "en": ("Did your fragrance arrive safely? (%s)", "Hello %s,",
           "Your order <strong>%s</strong> has been delivered: we hope you love your fragrance.",
           "To make it last longer, spray it on clean, moisturised skin (wrists, neck) without rubbing, and keep the bottle away from light and heat.",
           "Leave a review",
           "Your review helps other customers discover us: thank you!",
           "A problem with your parcel or your fragrance? Just reply to this email: we'll find a solution together."),
}
AVIS = "https://fr-be.trustpilot.com/evaluate/qosmi.be"


Q = """query($q: String!) { orders(first: 50, query: $q) { nodes { id name email customerLocale statusPageUrl tags createdAt
       displayFulfillmentStatus displayFinancialStatus cancelledAt customer { firstName }
       fulfillments(first: 5) { displayStatus createdAt deliveredAt trackingInfo { company number } } } } }"""
TAG = """mutation($id: ID!, $t: [String!]!) { tagsAdd(id: $id, tags: $t) { userErrors { message } } }"""


def corps(lg, o, textes=None, lien=None):
    sujet, bonjour, l1, l2, bouton, aide = (textes or TEXTES)[lg][:6]
    extra = (textes or TEXTES)[lg][6] if len((textes or TEXTES)[lg]) > 6 else ""
    prenom = html.escape(((o.get("customer") or {}).get("firstName") or "").strip()) or {"fr": "", "nl": "", "en": ""}[lg]
    bonjour = bonjour % prenom if prenom else bonjour.replace(" %s,", ",")
    url = lien or o.get("statusPageUrl") or "https://qosmi.be"
    nom = html.escape(o["name"])
    l2 = l2 + ("</p>\n<p style=\"margin:0 0 22px;\">" + extra if extra else "")
    return sujet % o["name"], f"""<!doctype html><html><body style="margin:0;background:#f4f4f4;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f4f4;"><tr><td align="center" style="padding:28px 12px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;">
<tr><td align="center" style="padding:30px 24px 8px;"><img src="{LOGO}" alt="Qosmi" height="30" style="display:block;height:30px;border:0;"></td></tr>
<tr><td style="padding:18px 32px 6px;font-family:Helvetica,Arial,sans-serif;font-size:15px;line-height:1.6;color:#111;">
<p style="margin:0 0 14px;">{bonjour}</p>
<p style="margin:0 0 14px;">{l1 % nom}</p>
<p style="margin:0 0 22px;">{l2}</p>
<p style="margin:0 0 26px;text-align:center;"><a href="{url}" style="display:inline-block;background:#111;color:#fff;text-decoration:none;padding:13px 26px;font-size:13px;letter-spacing:1px;text-transform:uppercase;">{bouton}</a></p>
<p style="margin:0 0 26px;font-size:13px;color:#666;">{aide}</p>
</td></tr></table></td></tr></table></body></html>"""


def envoyer(dest, sujet, html_corps):
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Reply-To"], msg["Subject"] = EXPEDITEUR, dest, "contact@qosmi.be", sujet
    msg.set_content(re.sub(r"<[^>]+>", " ", html_corps))
    msg.add_alternative(html_corps, subtype="html")
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as smtp:
        smtp.starttls()
        smtp.login(BOITE, re.sub(r"\s+", "", os.environ["GMAIL_APP_PASSWORD"]))
        smtp.send_message(msg)


DEPUIS = "2026-12-04"
FERIES = {"2026-12-25", "2027-01-01", "2027-03-29", "2027-05-01", "2027-05-06", "2027-05-17", "2027-07-21",
          "2027-08-15", "2027-11-01", "2027-11-11", "2027-12-25"}  # jours fériés belges


def jour_ouvrable_suivant(dt):
    """9 h (heure belge) le jour ouvrable qui suit la date de la commande."""
    from datetime import timedelta
    j = dt.date()
    while True:
        j += timedelta(days=1)
        if j.weekday() < 5 and j.isoformat() not in FERIES:
            return dt.replace(year=j.year, month=j.month, day=j.day, hour=9, minute=0, second=0, microsecond=0)


def a_prevenir(s):
    """Commandes à prévenir : étiquette « preparation » (tout de suite) ou jour ouvrable suivant atteint."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    bxl = ZoneInfo("Europe/Brussels")
    maint = datetime.now(bxl)
    vus = {}
    for o in s.gql(Q, {"q": "tag:preparation -tag:msg-preparation"})["orders"]["nodes"]:
        vus[o["id"]] = o
    q = "created_at:>=%s fulfillment_status:unfulfilled status:open -tag:msg-preparation" % DEPUIS
    for o in s.gql(Q, {"q": q})["orders"]["nodes"]:
        if o.get("cancelledAt") or o.get("displayFinancialStatus") not in ("PAID", "PARTIALLY_REFUNDED"):
            continue
        cree = datetime.fromisoformat(o["createdAt"].replace("Z", "+00:00")).astimezone(bxl)
        if maint >= jour_ouvrable_suivant(cree):
            vus[o["id"]] = o
    return list(vus.values())


def ouvrables_depuis(dt, maint):
    """Jours ouvrables (lundi-vendredi hors fériés) écoulés entre la commande et maintenant ; un jour compte à partir de 9 h."""
    from datetime import timedelta
    n, j = 0, dt.date()
    while True:
        j += timedelta(days=1)
        if j > maint.date() or (j == maint.date() and maint.hour < 9):
            return n
        if j.weekday() < 5 and j.isoformat() not in FERIES:
            n += 1


def etapes_avance(s):
    """« Ta commande avance » : 1re à 4 jours ouvrables sans expédition, 2e à 8."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    bxl = ZoneInfo("Europe/Brussels")
    maint = datetime.now(bxl)
    q = "created_at:>=%s fulfillment_status:unfulfilled status:open tag:msg-preparation -tag:msg-avance-2" % DEPUIS
    out = []
    for o in s.gql(Q, {"q": q})["orders"]["nodes"]:
        if o.get("cancelledAt") or o.get("displayFinancialStatus") not in ("PAID", "PARTIALLY_REFUNDED"):
            continue
        if "pret" in [t.lower() for t in o.get("tags") or []]:  # l'étiquette est en cours : l'e-mail « expédiée » arrive
            continue
        n = ouvrables_depuis(datetime.fromisoformat(o["createdAt"].replace("Z", "+00:00")).astimezone(bxl), maint)
        deja = "msg-avance-1" in (o.get("tags") or [])
        if n >= 8 and deja:
            out.append((o, AVANCE_2, "msg-avance-2"))
        elif n >= 4 and not deja:
            out.append((o, AVANCE_1, "msg-avance-1"))
    return out


def etapes_apres(s):
    """« Tout s'est bien passé ? » 3 jours après la livraison, ou 10 jours après l'expédition (commandes depuis le 01/12/2026)."""
    from datetime import datetime, timezone, timedelta
    maint = datetime.now(timezone.utc)
    out = []
    # Le suivi Mondial Relay ne passe pas toujours à « livré » dans Shopify : à défaut, 10 jours après l'expédition.
    for o in s.gql(Q, {"q": "created_at:>=2026-12-01 fulfillment_status:shipped -tag:msg-apres"})["orders"]["nodes"]:
        fs = o.get("fulfillments") or []
        if not fs or any(f.get("displayStatus") in ("FAILURE", "ATTEMPTED_DELIVERY", "CANCELED") for f in fs):
            continue
        livre = [f.get("deliveredAt") for f in fs if f.get("deliveredAt")]
        envoye = [f.get("createdAt") for f in fs if f.get("createdAt")]
        d = lambda x: datetime.fromisoformat(x.replace("Z", "+00:00"))
        if (livre and maint - max(map(d, livre)) >= timedelta(days=3)) or (
                envoye and maint - max(map(d, envoye)) >= timedelta(days=10)):
            out.append((o, APRES, "msg-apres"))
    return out


def main():
    from shopify_api import Shopify
    s = Shopify()
    # 2. prise en compte / en préparation
    n = 0
    droits = {x["handle"] for x in s.gql("{ currentAppInstallation { accessScopes { handle } } }")["currentAppInstallation"]["accessScopes"]}
    if "write_orders" not in droits:  # sans étiquette « msg-preparation », le même e-mail repartirait à chaque passage
        print("Prise en compte : rien envoyé (l'app n'a pas encore le droit write_orders)")
        liste = []
    else:
        liste = a_prevenir(s)
    for o in liste:
        if not o.get("email"):
            print("  %s : pas d'e-mail client" % o["name"]); continue
        lg = (o.get("customerLocale") or "fr")[:2]
        lg = lg if lg in TEXTES else "fr"
        sujet, h = corps(lg, o)
        if ESSAI:
            print("  [essai] %s → e-mail « %s » (%s)" % (o["name"], sujet, lg)); continue
        envoyer(o["email"], sujet, h)
        e = s.gql(TAG, {"id": o["id"], "t": ["msg-preparation"]})["tagsAdd"]["userErrors"]
        print("  %s : e-mail « prise en compte » envoyé (%s)%s" % (o["name"], lg, " ; étiquette : %s" % e if e else ""))
        n += 1
    print("Prise en compte : %d e-mail(s)" % n)
    # 2 bis. commande qui avance (pas de silence de plusieurs jours) ; 5. après la livraison
    if "write_orders" in droits:
        for o, textes, tag in etapes_avance(s) + etapes_apres(s):
            if not o.get("email"):
                continue
            lg = (o.get("customerLocale") or "fr")[:2]
            lg = lg if lg in textes else "fr"
            sujet, h = corps(lg, o, textes, AVIS if textes is APRES else None)
            if ESSAI:
                print("  [essai] %s → e-mail « %s » (%s)" % (o["name"], sujet, lg)); continue
            envoyer(o["email"], sujet, h)
            e = s.gql(TAG, {"id": o["id"], "t": [tag]})["tagsAdd"]["userErrors"]
            print("  %s : e-mail « %s » envoyé (%s)%s" % (o["name"], tag, lg, " ; étiquette : %s" % e if e else ""))
    # 4. livrée (l'e-mail part de Shopify ; ici on relève et on signale les colis lents)
    for o in s.gql(Q, {"q": "fulfillment_status:shipped -tag:msg-livree"})["orders"]["nodes"]:
        st = [f.get("displayStatus") for f in o.get("fulfillments") or []]
        if st and all(x == "DELIVERED" for x in st):
            if not ESSAI:
                s.gql(TAG, {"id": o["id"], "t": ["msg-livree"]})
            print("  %s : livrée (e-mail « Livrée » de Shopify)" % o["name"])
        else:
            print("  %s : en route (%s)" % (o["name"], ", ".join(x or "?" for x in st)))


if __name__ == "__main__":
    main()
