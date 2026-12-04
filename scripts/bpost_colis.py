#!/usr/bin/env python3
"""Étiquettes bpost pour la livraison à domicile en Belgique (demande d'Amine du 04/12/2026 : « oui je veux ça aussi comme
Mondial Relay »). bpost a autorisé Deway par écrit à envoyer des parfums (exemption ADR « quantités limitées » :
coller le losange LQ sur le carton).

Même fonctionnement que scripts/mondial_relay.py --auto : quand Amine met l'étiquette « pret » sur une commande payée,
livrée « Livraison à domicile » en Belgique, le passage horaire de la synchro :
  1. crée l'envoi dans le Shipping Manager de bpost (API, produit « bpack 24h Pro ») ;
  2. récupère l'étiquette PDF A6, la pose sur la commande (champ « Étiquette d'envoi », téléchargeable depuis Shopify)
     et l'envoie aussi à contact@deway.be ;
  3. marque la commande expédiée avec le numéro de suivi bpost (e-mail au client) et ajoute l'étiquette « etiquette-bpost ».

Identifiants : secrets GitHub BPOST_ACCOUNT_ID et BPOST_PASSPHRASE (Shipping Manager → Admin → API), saisis par Amine.
  python3 scripts/bpost_colis.py --essai      # liste ce qui serait fait, rien n'est créé
  python3 scripts/bpost_colis.py --test-api   # vérifie les identifiants (lecture des produits du contrat), rien n'est créé
  python3 scripts/bpost_colis.py --auto       # commandes marquées « pret »
Journaux : numéro de commande, nombre d'articles, poids, code postal seulement (jamais de nom ni d'adresse).
"""
import base64, json, os, re, smtplib, sys, time, urllib.error, urllib.parse, urllib.request, uuid
from email.message import EmailMessage
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify  # noqa: E402
import mondial_relay as mr  # noqa: E402  (même champ, mêmes étiquettes « pret », même boîte e-mail)

API = "https://shm-rest.bpost.cloud/services/shm"
PRODUIT = os.environ.get("BPOST_PRODUIT", "bpack 24h Pro")
SUIVI = "https://track.bpost.cloud/btr/web/#/search?itemCode={num}&lang=fr&postalCode={cp}"
FAIT = "etiquette-bpost"
NS_G = "http://schema.post.be/shm/deepintegration/v5/"
NS_C = "http://schema.post.be/shm/deepintegration/v5/common"
NS_N = "http://schema.post.be/shm/deepintegration/v5/national"
EXPEDITEUR = {"company": "QOSMI", "streetName": "Ijsbergstraat", "number": "73", "postalCode": "1701",
              "locality": "Dilbeek", "countryCode": "BE", "emailAddress": "contact@qosmi.be"}


def compte():
    return os.environ.get("BPOST_ACCOUNT_ID", "").strip(), os.environ.get("BPOST_PASSPHRASE", "").strip()


def appel(chemin, methode="GET", corps=None, entetes=None):
    cid, phrase = compte()
    h = {"Authorization": "Basic " + base64.b64encode(("%s:%s" % (cid, phrase)).encode()).decode()}
    h.update(entetes or {})
    req = urllib.request.Request("%s/%s%s" % (API, cid, chemin), data=corps, method=methode, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def rue_numero(adr):
    """« Ijsbergstraat 73 bus 2 » → (« Ijsbergstraat », « 73 », « 2 ») ; None si le numéro est introuvable."""
    ligne = " ".join(x for x in ((adr.get("address1") or "").strip(), (adr.get("address2") or "").strip()) if x)
    bus = ""
    m = re.search(r"\b(?:bus|boîte|boite|bte|bt)\.?\s*(\w+)", ligne, re.I)
    if m:
        bus, ligne = m.group(1), (ligne[:m.start()] + ligne[m.end():]).strip(" ,")
    m = re.match(r"^(.*?)[\s,]+(\d+[A-Za-z]?(?:[/-]\w+)?)$", ligne)
    if m:
        return m.group(1).strip(" ,"), m.group(2), bus
    m = re.match(r"^(\d+[A-Za-z]?)[\s,]+(.*)$", ligne)
    if m:
        return m.group(2).strip(" ,"), m.group(1), bus
    return None


def commande_xml(o, ref, grammes, rue):
    adr = o["shippingAddress"]
    ET.register_namespace("tns", NS_G)
    ET.register_namespace("common", NS_C)
    ET.register_namespace("", NS_N)
    G, C, N = "{%s}" % NS_G, "{%s}" % NS_C, "{%s}" % NS_N
    racine = ET.Element(G + "order")
    ET.SubElement(racine, G + "accountId").text = compte()[0]
    ET.SubElement(racine, G + "reference").text = ref
    box = ET.SubElement(racine, G + "box")

    def personne(parent, tag, nom, societe, a, email, tel):
        p = ET.SubElement(parent, tag)
        if nom:
            ET.SubElement(p, C + "name").text = nom
        if societe:
            ET.SubElement(p, C + "company").text = societe
        ad = ET.SubElement(p, C + "address")
        for k in ("streetName", "number", "box", "postalCode", "locality", "countryCode"):
            if a.get(k):
                ET.SubElement(ad, C + k).text = a[k]
        if email:
            ET.SubElement(p, C + "emailAddress").text = email
        if tel:
            ET.SubElement(p, C + "phoneNumber").text = tel

    personne(box, G + "sender", "", EXPEDITEUR["company"], EXPEDITEUR, EXPEDITEUR["emailAddress"],
             os.environ.get("MR_TELEPHONE") or "+32465436329")
    nat = ET.SubElement(box, G + "nationalBox")
    chez = ET.SubElement(nat, N + "atHome")
    ET.SubElement(chez, N + "product").text = PRODUIT
    ET.SubElement(chez, N + "weight").text = str(grammes)
    nom = mr.propre(" ".join(x for x in (adr.get("firstName"), adr.get("lastName")) if x), 40)
    personne(chez, N + "receiver", nom, mr.propre(adr.get("company"), 40),
             {"streetName": mr.propre(rue[0], 40), "number": rue[1][:8], "box": rue[2][:8],
              "postalCode": (adr.get("zip") or "").strip(), "locality": mr.propre(adr.get("city"), 40), "countryCode": "BE"},
             (o.get("email") or "").strip(), mr.telephone(adr.get("phone") or o.get("phone"), "BE"))
    return b'<?xml version="1.0" encoding="utf-8"?>' + ET.tostring(racine, encoding="utf-8")


def etiquette(ref):
    st, rep = appel("/orders/%s/labels/A6" % urllib.parse.quote(ref), "GET", None,
                    {"Accept": "application/vnd.bpost.shm-label-pdf-v3.4+XML",
                     "Content-Type": "application/vnd.bpost.shm-labelRequest-v3+XML"})
    if st not in (200, 201):
        return None, None, "étiquette refusée (%s) : %s" % (st, rep[:300].decode("utf-8", "replace"))
    r = ET.fromstring(rep)
    tous = lambda nom: [e for e in r.iter() if e.tag.split("}")[-1] == nom]  # noqa: E731
    code = next(((e.text or "").strip() for e in tous("barcode") if (e.text or "").strip()), None)
    octets = next(((e.text or "").strip() for e in tous("bytes") if (e.text or "").strip()), None)
    return code, base64.b64decode(octets) if octets else None, None


def pdf_sur_commande(s, o, contenu, nom_fichier):
    """Envoie le PDF dans les fichiers Shopify (téléversement préparé) et le relie à la commande."""
    t = s.gql("""mutation($i: [StagedUploadInput!]!) { stagedUploadsCreate(input: $i) {
        stagedTargets { url resourceUrl parameters { name value } } userErrors { message } } }""",
              {"i": [{"resource": "FILE", "filename": nom_fichier, "mimeType": "application/pdf",
                      "httpMethod": "POST", "fileSize": str(len(contenu))}]})["stagedUploadsCreate"]
    if t["userErrors"]:
        return t["userErrors"]
    cible = t["stagedTargets"][0]
    limite = uuid.uuid4().hex
    corps = b""
    for p in cible["parameters"]:
        corps += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (limite, p["name"], p["value"])).encode()
    corps += ("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\nContent-Type: application/pdf\r\n\r\n"
              % (limite, nom_fichier)).encode() + contenu + ("\r\n--%s--\r\n" % limite).encode()
    urllib.request.urlopen(urllib.request.Request(cible["url"], data=corps, method="POST",
                                                  headers={"Content-Type": "multipart/form-data; boundary=" + limite}), timeout=60).read()
    return _relier(s, o, cible["resourceUrl"], nom_fichier)


def _relier(s, o, source, nom_fichier):
    r = s.gql("""mutation($f: [FileCreateInput!]!) { fileCreate(files: $f) { files { id fileStatus } userErrors { message } } }""",
              {"f": [{"originalSource": source, "contentType": "FILE", "filename": nom_fichier}]})["fileCreate"]
    if r["userErrors"] or not r["files"]:
        return "fichier refusé : %s" % r["userErrors"]
    fid, st = r["files"][0]["id"], {}
    for _ in range(20):
        st = s.gql("query($id: ID!) { node(id: $id) { ... on GenericFile { fileStatus } } }", {"id": fid})["node"] or {}
        if st.get("fileStatus") in ("READY", "FAILED"):
            break
        time.sleep(3)
    if st.get("fileStatus") == "FAILED":
        return "fichier non traité par Shopify"
    e = s.gql("""mutation($m: [MetafieldsSetInput!]!) { metafieldsSet(metafields: $m) { userErrors { message } } }""",
              {"m": [{"ownerId": o["id"], "namespace": mr.MF_PDF[0], "key": mr.MF_PDF[1], "type": "file_reference", "value": fid}]})
    return e["metafieldsSet"]["userErrors"] or None


def expedier(s, o, num, cp):
    fos = [f["id"] for f in o["fulfillmentOrders"]["nodes"] if f["status"] in ("OPEN", "IN_PROGRESS")]
    r = s.gql("""mutation($f: FulfillmentInput!) { fulfillmentCreate(fulfillment: $f) { fulfillment { id } userErrors { message } } }""",
              {"f": {"lineItemsByFulfillmentOrder": [{"fulfillmentOrderId": i} for i in fos], "notifyCustomer": True,
                     "trackingInfo": {"company": "bpost", "number": num, "url": SUIVI.format(num=num, cp=urllib.parse.quote(cp))}}})
    return r["fulfillmentCreate"]["userErrors"]


def envoyer_mail(etiquettes, bilan):
    msg = EmailMessage()
    msg["From"], msg["To"] = "Qosmi <%s>" % mr.BOITE, mr.BOITE
    msg["Subject"] = "Étiquettes bpost : %s" % ", ".join(n for n, _ in etiquettes)
    msg.set_content("Étiquettes bpost (A6) pour les livraisons à domicile Qosmi. Pense au losange « quantité limitée » sur le carton.\n\n"
                    + "\n".join(bilan))
    for nom, contenu in etiquettes:
        msg.add_attachment(contenu, maintype="application", subtype="pdf", filename="bpost-%s.pdf" % nom.lstrip("#"))
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as smtp:
        smtp.starttls()
        smtp.login(mr.BOITE, re.sub(r"\s+", "", os.environ["GMAIL_APP_PASSWORD"]))
        smtp.send_message(msg)


def a_expedier(s):
    out, apres = [], None
    while True:
        d = s.gql(mr.COMMANDES, {"q": "fulfillment_status:unfulfilled status:open", "a": apres})["orders"]
        for o in d["nodes"]:
            adr = o["shippingAddress"]
            tags = {x.strip().lower() for x in o.get("tags") or []}
            if (o["cancelledAt"] or o["displayFinancialStatus"] not in ("PAID", "PARTIALLY_REFUNDED") or not adr
                    or (o["shippingLine"] or {}).get("title") != mr.DOMICILE or adr["countryCodeV2"] != "BE"):
                continue
            if "--essai" in sys.argv or (mr.PRET & tags and FAIT not in tags):
                out.append(o)
        if not d["pageInfo"]["hasNextPage"]:
            return out
        apres = d["pageInfo"]["endCursor"]


def main():
    essai = "--essai" in sys.argv
    if "--test-api" in sys.argv:
        if not all(compte()):
            sys.exit("Secrets GitHub BPOST_ACCOUNT_ID / BPOST_PASSPHRASE manquants (à ajouter par Amine).")
        st, rep = appel("/productconfig", "GET", None, {"Accept": "application/vnd.bpost.shm-productConfiguration-v3.1+XML"})
        print("bpost : réponse %s" % st)
        if st == 200:
            noms = sorted({(e.text or "").strip() for e in ET.fromstring(rep).iter() if e.tag.split("}")[-1] == "name" and (e.text or "").strip()})
            print("Produits du contrat : %s" % ", ".join(noms[:30]))
            print("→ « %s » %s" % (PRODUIT, "disponible" if PRODUIT in noms else "ABSENT : à corriger (secret BPOST_PRODUIT)"))
        else:
            print(rep[:300].decode("utf-8", "replace"))
        return
    s = Shopify()
    liste = a_expedier(s)
    print("Commandes à domicile en Belgique %s : %d" % ("(toutes, essai)" if essai else "marquées « pret »", len(liste)))
    if not liste:
        return
    if not essai and not all(compte()):
        sys.exit("Secrets GitHub BPOST_ACCOUNT_ID / BPOST_PASSPHRASE manquants : aucune étiquette bpost créée.")
    if not essai:
        mr.definition_pdf(s)
    bilan, etiquettes = [], []
    for o in liste:
        adr = o["shippingAddress"]
        n = sum(li["quantity"] for li in o["lineItems"]["nodes"] if li["requiresShipping"]) or 1
        grammes = max(100, n * mr.GRAMMES_ARTICLE)
        rue = rue_numero(adr)
        ligne = "%s · %s · %d article(s) · %d g" % (o["name"], (adr.get("zip") or "").strip(), n, grammes)
        if not rue:
            print("  %s · numéro de rue introuvable : à faire à la main" % ligne)
            bilan.append("❌ %s : numéro de rue introuvable dans l'adresse, étiquette à faire à la main" % o["name"])
            continue
        if essai:
            print("  " + ligne + " · adresse lisible")
            continue
        ref = "QOSMI-%s" % o["name"].lstrip("#")
        st, rep = appel("/orders", "POST", commande_xml(o, ref, grammes, rue),
                        {"Content-Type": "application/vnd.bpost.shm-order-v5+XML"})
        if st not in (200, 201):
            msg = rep[:300].decode("utf-8", "replace")
            print("  %s → refus bpost (%s) : %s" % (o["name"], st, msg))
            bilan.append("❌ %s : refus bpost (%s)" % (o["name"], msg[:150]))
            continue
        code, pdf, err = etiquette(ref)
        if not code:
            print("  %s → %s" % (o["name"], err))
            bilan.append("❌ %s : %s" % (o["name"], (err or "pas de numéro")[:150]))
            continue
        # le numéro est gardé tout de suite : jamais deux étiquettes pour la même commande
        s.gql("""mutation($id: ID!, $t: [String!]!) { tagsAdd(id: $id, tags: $t) { userErrors { message } } }""",
              {"id": o["id"], "t": [FAIT]})
        s.gql("""mutation($m: [MetafieldsSetInput!]!) { metafieldsSet(metafields: $m) { userErrors { message } } }""",
              {"m": [{"ownerId": o["id"], "namespace": "qosmi_prive", "key": "bpost", "type": "single_line_text_field", "value": code}]})
        err_pdf = None
        if pdf:
            etiquettes.append((o["name"], pdf))
            try:
                err_pdf = pdf_sur_commande(s, o, pdf, "etiquette-bpost-%s.pdf" % o["name"].lstrip("#"))
            except Exception as ex:
                err_pdf = str(ex)[:200]
        e = expedier(s, o, code, (adr.get("zip") or "").strip())
        print("  %s → bpost %s · PDF sur la commande : %s · Shopify : %s" % (
            ligne, code, "oui" if pdf and not err_pdf else (err_pdf or "pas de PDF"), "expédiée" if not e else e))
        bilan.append("%s %s : bpost %s%s" % ("OK" if pdf else "SANS PDF", o["name"], code, "" if not e else " (Shopify : %s)" % e[0]["message"]))
        time.sleep(1)
    if bilan and not essai:
        envoyer_mail(etiquettes, bilan)
        print("E-mail envoyé à %s : %d étiquette(s)" % (mr.BOITE, len(etiquettes)))


if __name__ == "__main__":
    main()
