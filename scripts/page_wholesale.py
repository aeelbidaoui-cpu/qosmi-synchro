#!/usr/bin/env python3
"""Page « Wholesale B2B » (26/11/2026, demande d'Amine) : Qosmi vend aussi en gros aux professionnels, avec un numéro de
TVA. 29/11/2026 : conditions de l'offre pro et formulaire de demande d'accès (fonction Supabase wholesale-inscription,
TVA vérifiée sur VIES) ; une fois validé, le pro voit les prix du catalogue B2B Shopify en se connectant.
FR + NL + EN, liée depuis le menu du bas de page (qosmi.be et qosmi.nl). Jamais de nom de fournisseur ni de prix.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

WA = "https://wa.me/32465436329"
INSCRIPTION = "https://kvmphxitsaaphkewnyxo.supabase.co/functions/v1/wholesale-inscription"
TXT = {
 "fr": dict(titre="Wholesale B2B : vente en gros aux professionnels",
  intro='<p><strong>Qosmi vend aussi en gros aux professionnels</strong> : parfumeries, boutiques, concept stores, instituts de beauté et revendeurs en ligne. Parfums de grandes marques, testeurs compris, et une sélection de niche selon le stock. Originaux et neufs, toujours avec facture.</p>',
  cond_t="Conditions",
  cond=["Réservé aux entreprises avec un <strong>numéro de TVA valide</strong>, en Belgique et dans l'Union européenne (vérifié automatiquement).", 'Une fois votre compte ouvert, vous voyez nos <strong>prix professionnels HT</strong> et le stock disponible directement sur le site, en vous connectant avec votre e-mail.', '<strong>Mélange libre</strong>, dès 1 pièce par parfum. Minimum de commande : <strong>200 € HT</strong>. Testeurs disponibles.', 'Remise de volume : <strong>−2 % dès 1 000 € HT</strong>, <strong>−4 % dès 2 500 € HT</strong>.', "Livraison à Bruxelles : 15 € HT, <strong>offerte dès 500 € HT</strong>. Ailleurs en Belgique et dans l'Union européenne : <strong>sur devis</strong>. <strong>Retrait gratuit</strong> à notre dépôt près de Bruxelles, sur rendez-vous.", 'Chaque commande est vérifiée par notre équipe ; vous recevez ensuite la facture, à régler <strong>par virement</strong>. La commande part après réception du paiement.', "Facture avec TVA belge (21 %) pour la Belgique ; <strong>autoliquidation</strong> pour les autres pays de l'Union européenne.", 'Ventes fermes : ni reprise ni échange, sauf produit défectueux ou erreur de notre part.', 'Questions : <a href="mailto:wholesale@qosmi.be">wholesale@qosmi.be</a>'],
  form_t="Demander un accès professionnel",
  champs=[("societe","Société",True),("tva","Numéro de TVA (ex. BE0123456789)",True),("adresse","Adresse",True),("code_postal","Code postal",True),("ville","Ville",True),("contact","Nom du contact",True),("email","E-mail professionnel",True),("telephone","Téléphone",False)],
  bouton="Envoyer la demande", envoi="Vérification du numéro de TVA…", erreur="Envoi impossible. Réessayez ou écrivez à wholesale@qosmi.be.",
  deja="Déjà client professionnel ?", connexion="Se connecter"),
 "nl": dict(titre="Wholesale B2B: groothandel voor professionals",
  intro='<p><strong>Qosmi verkoopt ook in het groot aan professionals</strong>: parfumerieën, winkels, conceptstores, schoonheidsinstituten en onlineverkopers. Parfums van grote merken, testers inbegrepen, en een selectie niche volgens voorraad. Origineel en nieuw, altijd met factuur.</p>',
  cond_t="Voorwaarden",
  cond=['Enkel voor bedrijven met een <strong>geldig btw-nummer</strong>, in België en in de Europese Unie (automatisch gecontroleerd).', 'Zodra uw account open is, ziet u onze <strong>professionele prijzen excl. btw</strong> en de beschikbare voorraad rechtstreeks op de site, na inloggen met uw e-mailadres.', '<strong>Vrij te combineren</strong>, vanaf 1 stuk per parfum. Minimumbestelling: <strong>200 € excl. btw</strong>. Testers beschikbaar.', 'Volumekorting: <strong>−2 % vanaf 1 000 €</strong>, <strong>−4 % vanaf 2 500 € excl. btw</strong>.', 'Levering in Brussel: 15 € excl. btw, <strong>gratis vanaf 500 € excl. btw</strong>. Elders in België en in de Europese Unie: <strong>op offerte</strong>. <strong>Gratis afhalen</strong> in ons depot bij Brussel, op afspraak.', 'Elke bestelling wordt door ons team gecontroleerd; daarna ontvangt u de factuur, te betalen <strong>per overschrijving</strong>. De bestelling vertrekt na ontvangst van de betaling.', 'Factuur met Belgische btw (21 %) voor België; <strong>verlegging van btw</strong> voor de andere landen van de Europese Unie.', 'Vaste verkoop: geen terugname of ruil, behalve bij een defect product of een fout van onze kant.', 'Vragen: <a href="mailto:wholesale@qosmi.be">wholesale@qosmi.be</a>'],
  form_t="Professionele toegang aanvragen",
  champs=[("societe","Bedrijf",True),("tva","Btw-nummer (bv. BE0123456789)",True),("adresse","Adres",True),("code_postal","Postcode",True),("ville","Gemeente",True),("contact","Naam contactpersoon",True),("email","Professioneel e-mailadres",True),("telephone","Telefoon",False)],
  bouton="Aanvraag versturen", envoi="Btw-nummer wordt gecontroleerd…", erreur="Verzenden mislukt. Probeer opnieuw of mail naar wholesale@qosmi.be.",
  deja="Al professionele klant?", connexion="Inloggen"),
 "en": dict(titre="Wholesale B2B: trade sales for professionals",
  intro='<p><strong>Qosmi also sells wholesale to professionals</strong>: perfumeries, shops, concept stores, beauty salons and online resellers. Designer fragrances, testers included, and a selection of niche depending on stock. Original and brand-new, always with an invoice.</p>',
  cond_t="Conditions",
  cond=['Reserved for businesses with a <strong>valid VAT number</strong>, in Belgium and the European Union (checked automatically).', 'Once your account is open, you see our <strong>trade prices excl. VAT</strong> and available stock directly on the site after logging in with your e-mail.', '<strong>Mix freely</strong>, from 1 piece per fragrance. Minimum order: <strong>€200 excl. VAT</strong>. Testers available.', 'Volume discount: <strong>−2% from €1,000</strong>, <strong>−4% from €2,500 excl. VAT</strong>.', 'Delivery in Brussels: €15 excl. VAT, <strong>free from €500</strong>. Elsewhere in Belgium and the European Union: <strong>on quotation</strong>. <strong>Free pick-up</strong> at our warehouse near Brussels, by appointment.', 'Each order is reviewed by our team; you then receive the invoice, payable <strong>by bank transfer</strong>. The order ships once payment is received.', 'Invoice with Belgian VAT (21%) for Belgium; <strong>reverse charge</strong> for other EU countries.', 'Firm sales: no returns or exchanges, except for a defective product or a mistake on our side.', 'Questions: <a href="mailto:wholesale@qosmi.be">wholesale@qosmi.be</a>'],
  form_t="Request trade access",
  champs=[("societe","Company",True),("tva","VAT number (e.g. BE0123456789)",True),("adresse","Address",True),("code_postal","Postcode",True),("ville","City",True),("contact","Contact name",True),("email","Business e-mail",True),("telephone","Phone",False)],
  bouton="Send request", envoi="Checking the VAT number…", erreur="Sending failed. Try again or e-mail wholesale@qosmi.be.",
  deja="Already a trade customer?", connexion="Log in"),
}


def corps(loc):
    t = TXT[loc]
    champs = "".join(
        '<p style="margin:0 0 12px"><label for="qw-%s" style="display:block;font-size:13px;letter-spacing:.06em;text-transform:uppercase;margin-bottom:4px">%s%s</label>'
        '<input id="qw-%s" name="%s" type="%s" %s autocomplete="%s" style="width:100%%;padding:12px;border:1px solid #bbb;font:inherit;box-sizing:border-box"></p>'
        % (k, l, " *" if req else "", k, k, "email" if k == "email" else ("tel" if k == "telephone" else "text"), "required" if req else "",
           {"societe": "organization", "adresse": "street-address", "code_postal": "postal-code", "ville": "address-level2",
            "contact": "name", "email": "email", "telephone": "tel"}.get(k, "off"))
        for k, l, req in t["champs"])
    script = ("<script>(function(){var f=document.getElementById('qw-form'),m=document.getElementById('qw-msg');if(!f)return;"
              "f.addEventListener('submit',function(e){e.preventDefault();var b=f.querySelector('button');b.disabled=true;m.style.color='#111';"
              "m.textContent=%s;var d={langue:%s};new FormData(f).forEach(function(v,k){d[k]=v;});"
              "fetch(%s,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)})"
              ".then(function(r){return r.json().then(function(j){return{ok:r.ok,j:j};});})"
              ".then(function(x){if(x.ok){f.reset();f.style.display='none';m.textContent=x.j.ok;}else{m.style.color='#b42318';m.textContent=x.j.erreur||%s;b.disabled=false;}})"
              ".catch(function(){m.style.color='#b42318';m.textContent=%s;b.disabled=false;});});})();</script>"
              % (json.dumps(t["envoi"]), json.dumps(loc), json.dumps(INSCRIPTION), json.dumps(t["erreur"]), json.dumps(t["erreur"])))
    return ("%s<h2>%s</h2><ul>%s</ul><h2>%s</h2>"
            '<form id="qw-form" novalidate style="max-width:520px">%s'
            '<p style="position:absolute;left:-9999px" aria-hidden="true"><input name="site" tabindex="-1" autocomplete="off"></p>'
            '<button type="submit" style="background:#111;color:#fff;border:0;padding:14px 24px;font:inherit;letter-spacing:.08em;text-transform:uppercase;cursor:pointer">%s</button></form>'
            '<p id="qw-msg" role="status" style="margin-top:14px;font-weight:500"></p>'
            '<p>%s <a href="/account/login">%s</a></p>%s'
            % (t["intro"], t["cond_t"], "".join("<li>%s</li>" % c for c in t["cond"]), t["form_t"], champs, t["bouton"],
               t["deja"], t["connexion"], script))


T = {loc: ("wholesale", TXT[loc]["titre"], corps(loc)) for loc in TXT}

SEO = {"fr": "Qosmi vend aussi en gros aux professionnels avec un numéro de TVA : parfums de marque, de niche et arabes, originaux et neufs, avec facture.",
       "nl": "Qosmi verkoopt ook in het groot aan professionals met een btw-nummer: merk-, niche- en Arabische parfums, origineel en nieuw, met factuur.",
       "en": "Qosmi also sells wholesale to professionals with a VAT number: designer, niche and Arabian fragrances, original and brand-new, with an invoice."}

INTERDITS = ["soleluna", "deloox", "qogita", "brasty", "trista", "marge", "margin", "ijsbergstraat", "dilbeek", "dupe"]  # 29/11 : montants des conditions pros permis


def main():
    for loc, (_, _, b) in T.items():
        texte = re.sub(r"<[^>]+>|<script.*?</script>", " ", b, flags=re.S).lower()  # le texte visible, pas le CSS
        bad = [w for w in INTERDITS if w in texte]
        if bad:
            sys.exit("Mot interdit (%s) : %s" % (loc, bad))
    from shopify_api import Shopify
    s = Shopify()
    h, t, body = T["fr"]
    champs = {"title": t, "handle": h, "body": body.strip(), "isPublished": True,
              "metafields": [{"namespace": "global", "key": "description_tag", "type": "single_line_text_field", "value": SEO["fr"]}]}
    d = s.gql('query($q: String!) { pages(first: 1, query: $q) { nodes { id } } }', {"q": "handle:%s" % h})["pages"]["nodes"]
    if d:
        r = s.gql("mutation($id: ID!, $p: PageUpdateInput!) { pageUpdate(id: $id, page: $p) { page { id } userErrors { field message } } }",
                  {"id": d[0]["id"], "p": champs})["pageUpdate"]
    else:
        r = s.gql("mutation($p: PageCreateInput!) { pageCreate(page: $p) { page { id } userErrors { field message } } }", {"p": champs})["pageCreate"]
    if r["userErrors"]:
        sys.exit("Refus : %s" % json.dumps(r["userErrors"], ensure_ascii=False))
    pid = r["page"]["id"]
    tr = s.gql("query($id: ID!) { translatableResource(resourceId: $id) { translatableContent { key digest } } }", {"id": pid})
    dig = {x["key"]: x["digest"] for x in (tr["translatableResource"] or {}).get("translatableContent", [])}
    print("Champs traduisibles :", sorted(dig))
    for loc in ("nl", "en"):
        hh, tt, bb = T[loc]
        vals = {"title": tt, "body_html": bb.strip(), "meta_description": SEO[loc]}  # même adresse « wholesale » dans les 3 langues
        lst = [{"locale": loc, "key": k, "value": v, "translatableContentDigest": dig[k]} for k, v in vals.items() if k in dig]
        e = s.gql("""mutation($id: ID!, $t: [TranslationInput!]!) { translationsRegister(resourceId: $id, translations: $t) { userErrors { message } } }""",
                  {"id": pid, "t": lst})["translationsRegister"]["userErrors"]
        print("%s : %d champs, %s" % (loc.upper(), len(lst), e or "ok"))
    # lien dans le menu du bas de page (en tête), titres NL/EN via la traduction du lien
    menus = s.gql("{ menus(first: 20) { nodes { id handle title items { id title type resourceId url } } } }")["menus"]["nodes"]
    pied = next((m for m in menus if m["handle"] == "footer"), None)
    if pied and not any(i.get("resourceId") == pid for i in pied["items"]):
        garder = [{"id": i["id"], "title": i["title"], "type": i["type"],
                   **({"resourceId": i["resourceId"]} if i.get("resourceId") else {}),
                   **({"url": i["url"]} if i.get("url") and not i.get("resourceId") else {})} for i in pied["items"]]
        r = s.gql("""mutation($id: ID!, $t: String!, $h: String!, $i: [MenuItemUpdateInput!]!) {
                   menuUpdate(id: $id, title: $t, handle: $h, items: $i) { menu { items { id resourceId } } userErrors { field message } } }""",
                  {"id": pied["id"], "t": pied["title"], "h": pied["handle"],
                   "i": garder + [{"title": "Wholesale B2B", "type": "PAGE", "resourceId": pid}]})["menuUpdate"]
        print("Menu du bas de page :", r["userErrors"] or "lien ajouté")
        menus = s.gql("{ menus(first: 20) { nodes { id handle title items { id title type resourceId url } } } }")["menus"]["nodes"]
        pied = next((m for m in menus if m["handle"] == "footer"), None)
    lien = next((i for i in (pied or {}).get("items", []) if i.get("resourceId") == pid), None)
    if lien:
        lid = lien["id"].replace("MenuItem", "Link")
        try:
            tr = s.gql("query($id: ID!) { translatableResource(resourceId: $id) { translatableContent { key digest } } }", {"id": lid})
            dg = {x["key"]: x["digest"] for x in (tr["translatableResource"] or {}).get("translatableContent", [])}
            for loc, titre in (("nl", "Wholesale B2B"), ("en", "Wholesale B2B")):
                if "title" in dg:
                    e = s.gql("""mutation($id: ID!, $t: [TranslationInput!]!) { translationsRegister(resourceId: $id, translations: $t) { userErrors { message } } }""",
                              {"id": lid, "t": [{"locale": loc, "key": "title", "value": titre, "translatableContentDigest": dg["title"]}]})["translationsRegister"]["userErrors"]
                    print("Lien %s : %s" % (loc.upper(), e or "ok"))
        except Exception as ex:
            print("Traduction du lien non faite :", ex)
    print("Page OK :", pid)


if __name__ == "__main__":
    main()
