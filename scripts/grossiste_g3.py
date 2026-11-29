#!/usr/bin/env python3
"""3e grossiste « sans minimum » (29/11/2026, Amine : « un robot qui se connecte et télécharge le fichier chaque jour,
comme pour SoleLuna »). Connexion au portail du grossiste avec les secrets G3_SITE (adresse du site), G3_EMAIL et
G3_PASSWORD, saisis par Amine dans les « Secrets » du dépôt, puis téléchargement du catalogue complet (fichier Excel :
EAN, marque, nom, stock, prix HT, prix promo, prix remisés par niveau de commande).

Dépôt public jusqu'au 01/12/2026 : le nom du grossiste n'apparaît pas ici, et le journal n'affiche que des nombres
(jamais un prix, un nom de produit ni un identifiant).

29/11/2026 (soir) : le grossiste a activé le « lien de données » (CSV du stock, sans connexion). S'il est enregistré dans le
secret G3_FLUX, il est utilisé en priorité ; la connexion par mot de passe ne sert plus qu'en secours.

Usage : python scripts/grossiste_g3.py --essai   (lien de données ou connexion + lecture, affiche seulement des comptes)
Module : telecharger() -> octets du fichier ; lire(octets) -> liste de dicts ; catalogue() -> les deux enchaînés.
Bibliothèque standard uniquement (même code sur le Mac et sur le serveur)."""
import http.cookiejar, io, os, re, ssl, sys, urllib.parse, urllib.request, uuid, zipfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

AGENT = "Mozilla/5.0 (compatible; QosmiSynchro/1.0)"
SOURCE_FLUX = False
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
COLONNES = {"EAN": "ean", "SKU": "sku", "Brand": "marque", "Product Name": "nom", "New Item": "nouveau", "Stock": "stock",
            "Net Price": "prix", "Promo Price": "promo"}


class _Formulaire(HTMLParser):
    """Champs cachés du formulaire de connexion (formulaire « data-auth-form » de la page /en/login)."""

    def __init__(self):
        super().__init__()
        self.dedans, self.champs = False, {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form" and "data-auth-form" in a:
            self.dedans = True
        elif tag == "input" and self.dedans and a.get("type") == "hidden" and a.get("name"):
            self.champs[a["name"]] = a.get("value") or ""

    def handle_endtag(self, tag):
        if tag == "form":
            self.dedans = False


def _multipart(champs):
    b = uuid.uuid4().hex
    corps = b"".join(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n' % (b, k)).encode() + v.encode() + b"\r\n"
                     for k, v in champs.items())
    return corps + ("--%s--\r\n" % b).encode(), "multipart/form-data; boundary=" + b


def _secret(nom):
    v = os.environ.get(nom, "")
    if not v or v != v.strip():
        raise RuntimeError("secret %s vide ou avec un espace / retour à la ligne en trop" % nom)
    return v


def telecharger():
    site = _secret("G3_SITE").rstrip("/")
    if not site.startswith("https://"):
        raise RuntimeError("secret G3_SITE : adresse attendue en https://…")
    email, mdp = _secret("G3_EMAIL"), _secret("G3_PASSWORD")
    if "@" not in email:
        raise RuntimeError("secret G3_EMAIL sans @")
    ouvreur = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                                          urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    ouvreur.addheaders = [("User-Agent", AGENT)]
    page = ouvreur.open(site + "/en/login", timeout=60).read().decode("utf-8", "replace")
    f = _Formulaire()
    f.feed(page)
    if not f.champs:
        bas = page.lower()
        if "captcha" in bas or "challenge-platform" in bas or "turnstile" in bas:
            raise RuntimeError("le portail demande une vérification anti-robot depuis le serveur")
        raise RuntimeError("formulaire de connexion introuvable (le portail a changé ?)")
    champs = dict(f.champs, email=email, password=mdp)
    corps, type_ = _multipart(champs)
    rep = ouvreur.open(urllib.request.Request(site + "/en/login", data=corps, headers={"Content-Type": type_}), timeout=60)
    texte = rep.read().decode("utf-8", "replace")
    etat = re.findall(r'"status":"(\w+)","message":("[^"]*"|null)', texte)
    if etat and etat[0][0] == "error":
        raise RuntimeError("connexion refusée par le portail (%s) : vérifier les secrets G3_EMAIL et G3_PASSWORD"
                           % etat[0][1].strip('"'))
    with ouvreur.open(site + "/en/catalogue", timeout=180) as r:
        type_r = r.headers.get("Content-Type", "")
        donnees = r.read()
    if "spreadsheetml" not in type_r or not donnees.startswith(b"PK"):
        raise RuntimeError("le portail n'a pas renvoyé le catalogue (session non ouverte ? type reçu : %s)" % type_r[:60])
    return donnees


def _colonne(ref):
    lettres = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for c in lettres:
        n = n * 26 + ord(c) - 64
    return n - 1


def lire(octets):
    """Lit la 1re feuille du fichier Excel ; repère la ligne d'en-têtes (« EAN », « Stock »…) puis renvoie une ligne par EAN."""
    z = zipfile.ZipFile(io.BytesIO(octets))
    partages = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            partages.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    feuille = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    entetes, lignes = None, []
    for row in feuille.iter("{%s}row" % NS["m"]):
        valeurs = {}
        for c in row.findall("m:c", NS):
            if c.find("m:f", NS) is not None:
                continue  # colonnes de calcul du bon de commande
            t, v = c.get("t"), c.find("m:v", NS)
            if t == "s" and v is not None:
                val = partages[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
            else:
                val = v.text if v is not None else None
            valeurs[_colonne(c.get("r"))] = val
        if entetes is None:
            noms = {i: (x or "").split("\n")[0].strip() for i, x in valeurs.items()}
            if "EAN" in noms.values() and "Stock" in noms.values():
                entetes = noms
            continue
        d = {}
        for i, nom in entetes.items():
            cle = COLONNES.get(nom) or {"Discount Level A": "prix_a", "Discount Level B": "prix_b",
                                        "Discount Level C": "prix_c"}.get(nom)
            if cle:
                d[cle] = valeurs.get(i)
        ean = re.sub(r"\D", "", str(d.get("ean") or ""))
        if not ean:
            continue
        for k in ("prix", "promo", "prix_a", "prix_b", "prix_c"):
            try:
                d[k] = round(float(d[k]), 2) if d.get(k) not in (None, "") else None
            except ValueError:
                d[k] = None
        try:
            d["stock"] = int(float(d.get("stock") or 0))
        except ValueError:
            d["stock"] = 0
        d["ean"], d["nouveau"] = ean, bool(d.get("nouveau"))
        d["nom"] = (d.get("nom") or "").replace("\xa0", " ").strip()
        d["achat"] = d["promo"] or d["prix"]  # prix HT payé pour une pièce (promo si elle existe)
        lignes.append(d)
    if entetes is None:
        raise RuntimeError("en-têtes du catalogue introuvables (format changé ?)")
    return lignes


def _prix(v):
    v = (v or "").strip().replace("\u20ac", "").replace(" ", "")
    if not v:
        return None
    if "," in v:
        v = v.replace(".", "").replace(",", ".")
    try:
        return round(float(v), 2)
    except ValueError:
        return None


def lire_flux(octets):
    """CSV du lien de données (séparateur « ; », décimales à virgule) : mêmes colonnes que le fichier Excel."""
    import csv
    texte = octets.decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n")
    lecteur = csv.reader(texte.split("\n"), delimiter=";")
    tete = next(lecteur, None)
    if not tete or "EAN" not in tete or "Stock" not in tete:
        raise RuntimeError("lien de données : en-têtes inattendus (format changé ?)")
    noms = [h.split("(")[0].strip() for h in tete]
    lignes = []
    for l in lecteur:
        if not l or len(l) < len(noms):
            continue
        r = dict(zip(noms, l))
        ean = re.sub(r"\D", "", r.get("EAN") or "")
        if not ean:
            continue
        try:
            stock = int(float((r.get("Stock") or "0").replace(",", ".")))
        except ValueError:
            stock = 0
        d = {"ean": ean, "sku": r.get("SKU"), "marque": r.get("Brand"), "nom": (r.get("Product Name") or "").replace("\xa0", " ").strip(),
             "nouveau": bool((r.get("New Item") or "").strip()), "stock": stock, "prix": _prix(r.get("Net Price")),
             "promo": _prix(r.get("Promo Price")), "prix_a": _prix(r.get("Discount Level A")),
             "prix_b": _prix(r.get("Discount Level B")), "prix_c": _prix(r.get("Discount Level C"))}
        d["achat"] = d["promo"] or d["prix"]
        lignes.append(d)
    return lignes


def telecharger_flux():
    url = _secret("G3_FLUX")
    if not url.startswith("https://"):
        raise RuntimeError("secret G3_FLUX : lien attendu en https://…")
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=180) as r:
        donnees = r.read()
    if donnees.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
        raise RuntimeError("le lien de données a renvoyé une page web (lien remplacé ?)")
    return donnees


def catalogue():
    if os.environ.get("G3_FLUX"):
        try:
            lignes = lire_flux(telecharger_flux())
            if len(lignes) >= 500:
                global SOURCE_FLUX
                SOURCE_FLUX = True
                return lignes
            print("lien de données anormalement court (%d lignes) : connexion de secours" % len(lignes), flush=True)
        except Exception as e:
            print("lien de données illisible (%s) : connexion de secours" % str(e)[:120], flush=True)
    lignes = lire(telecharger())
    if len(lignes) < 500:
        raise RuntimeError("catalogue anormalement court (%d lignes)" % len(lignes))
    return lignes


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--fichier":  # essai local sur un fichier déjà téléchargé
        l = lire(open(sys.argv[2], "rb").read())
    else:
        l = catalogue()
        print("source : %s" % ("lien de données" if os.environ.get("G3_FLUX") and SOURCE_FLUX else "connexion au portail"))
    print("CATALOGUE G3 : %d références · %d en stock · %d marques · %d promos · %d nouveautés · %d sans prix"
          % (len(l), sum(1 for x in l if x["stock"] > 0), len({x.get("marque") for x in l}),
             sum(1 for x in l if x["promo"]), sum(1 for x in l if x["nouveau"]), sum(1 for x in l if not x["achat"])))
