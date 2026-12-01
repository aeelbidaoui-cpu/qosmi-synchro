#!/usr/bin/env python3
"""Catalogue parfums du 5e grossiste (G5), relevé sur son site public (01/12/2026). Adresse du site : secret G5_SITE.
Amine (01/12) : le grossiste autorise à reprendre les infos de leur site (photos, ingrédients…) pour compléter nos fiches,
si la qualité est bonne. Photos du site : 1122 px (« large2x »), au-dessus du seuil de 600 px.

Chaque fiche produit contient la liste de ses formats (JSON dans la page) : EAN, contenance, quantité disponible, prix.
Sorties :
  rapports/theme/photos_g5.json  {"par_ean": {EAN: photo 1122 px}}  → à recopier dans config/ (source de photos)
  lignes CLE / DATA…                    catalogue complet CHIFFRÉ (prix et stocks d'un fournisseur : jamais en clair)
Lecture seule, 4 pages à la fois, pour ne pas charger leur site."""
import base64, concurrent.futures as cf, gzip, html, json, os, re, subprocess, sys, tempfile, threading, time, urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENT = "Mozilla/5.0 (compatible; QosmiCatalogue/1.0)"
PARFUM = re.compile(r"perfume|parfum|eau-de|edp|edt|cologne|fragrance|extrait|toilette", re.I)


def lire(u, essais=3):
    for i in range(essais):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": AGENT, "Accept-Language": "en"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def urls_produits():
    idx = lire(os.environ.get("G5_SITE", "").rstrip("/") + "/sitemap.xml") or ""
    sms = [u for u in re.findall(r"<loc>([^<]+)</loc>", idx) if "en_products" in u]
    out = []
    for sm in sms:
        out += re.findall(r"<loc>([^<]+)</loc>", lire(sm) or "")
    return [u for u in dict.fromkeys(out) if PARFUM.search(u)]


def photo(u):
    """Adresse 1122 px (large2x) de la photo, en jpg."""
    if not u:
        return None
    u = u.replace("\\/", "/")
    u = re.sub(r"cdnru\.4stand\.com/(large|list2x|list|medium|small|large2x)/", "cdnru.4stand.com/large2x/", u)
    return re.sub(r"\.webp$", ".jpg", u)


def formats(page):
    t = html.unescape(page)
    dec = json.JSONDecoder()
    vus, out = set(), []
    for m in re.finditer(r'\[\{"id":\d+,"name_moderated"', t):
        try:
            arr, _ = dec.raw_decode(t, m.start())
        except Exception:
            continue
        for v in arr:
            if not isinstance(v, dict) or v.get("id") in vus:
                continue
            vus.add(v.get("id"))
            ean = re.sub(r"\D", "", str(v.get("ean") or ""))
            if len(ean) < 8:
                m2 = re.match(r"(\d{8,14})", str(v.get("sku") or ""))
                ean = m2.group(1) if m2 else ""
            imgs = v.get("images") or []
            prim = v.get("primary_image")
            if isinstance(prim, dict):
                prim = prim.get("url") or prim.get("src")
            if not prim and imgs:
                prim = imgs[0].get("url") if isinstance(imgs[0], dict) else imgs[0]
            out.append({"ean": ean.lstrip("0"), "nom": v.get("name_moderated"), "marque": v.get("brand") if isinstance(v.get("brand"), str) else (v.get("brand") or {}).get("name"),
                        "format": v.get("variation"), "qte": v.get("quantity"), "prix": v.get("price"), "devise": v.get("price_currency"),
                        "poids_g": v.get("weight_grams"), "photo": photo(prim if isinstance(prim, str) else None),
                        "params": v.get("params_list") or v.get("params"), "url": v.get("variationUrl")})
    return out


def chiffrer(texte):
    d = tempfile.mkdtemp()
    pub, cle, data = (os.path.join(d, x) for x in ("pub.pem", "cle.bin", "data.bin"))
    open(pub, "w").write(os.environ["CLE_PUBLIQUE"].replace("\\n", "\n"))
    open(cle, "wb").write(os.urandom(32))
    open(data + ".gz", "wb").write(gzip.compress(texte.encode()))
    subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", data + ".gz", "-out", data, "-pass", "file:" + cle], check=True)
    ck = subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", pub, "-in", cle], check=True, capture_output=True).stdout
    print("CLE " + base64.b64encode(ck).decode())
    b64 = base64.b64encode(open(data, "rb").read()).decode()
    for i in range(0, len(b64), 20000):
        print("DATA%04d %s" % (i // 20000, b64[i:i + 20000]))


def main():
    urls = urls_produits()
    lim = int(os.environ.get("LIMITE") or 0)
    if lim:
        urls = urls[:lim]
    print("Pages parfum à lire : %d" % len(urls), flush=True)
    tout, verrou, n = [], threading.Lock(), [0]

    def un(u):
        p = lire(u)
        return formats(p) if p else []

    with cf.ThreadPoolExecutor(4) as ex:
        for f in ex.map(un, urls):
            with verrou:
                tout += f
                n[0] += 1
                if n[0] % 500 == 0:
                    print("  %d / %d pages, %d formats" % (n[0], len(urls), len(tout)), flush=True)
    par_ean = {}
    for f in tout:
        if f["ean"] and f["photo"] and f["ean"] not in par_ean:
            par_ean[f["ean"]] = f["photo"]
    os.makedirs(os.path.join(RACINE, "rapports", "theme"), exist_ok=True)
    json.dump({"source": "5e grossiste (autorisation du 01/12/2026, via Amine) : photo du produit par EAN, 1122 px",
               "maj": time.strftime("%Y-%m-%d"), "par_ean": par_ean},
              open(os.path.join(RACINE, "rapports", "theme", "photos_g5.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("Formats : %d (avec EAN %d, en stock %d) · photos par EAN : %d"
          % (len(tout), sum(1 for f in tout if f["ean"]), sum(1 for f in tout if (f["qte"] or 0) > 0), len(par_ean)))
    if os.environ.get("CLE_PUBLIQUE"):
        chiffrer(json.dumps(tout, ensure_ascii=False))


if __name__ == "__main__":
    main()
