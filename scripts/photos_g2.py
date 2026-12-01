#!/usr/bin/env python3
"""Photos du 2e grossiste (« bons plans ») par EAN, pour les marques de la sélection (01/12/2026).

Amine (01/12) : autorisation de reprendre les photos de toutes les marques vendues par ses deux grossistes
(la 2e l'avait déjà donnée le 10/11). Sur la boutique du 2e grossiste, chaque photo est un fichier nommé par l'EAN
sur 13 chiffres (même adresse que config/photos_trista.json). Pour chaque parfum en stock d'une marque de la sélection
sans photo connue, on essaie <EAN13>.jpg / .png / .webp et on garde l'image si elle fait au moins 500 px de côté
(règle d'Amine du 07/11 : pas de photo de mauvaise qualité).
Sortie : rapports/theme/photos_g2.json ({"par_ean": {EAN: URL}}), à fusionner dans config/photos_trista.json.
Le journal n'affiche que des nombres."""
import concurrent.futures as cf, csv, io, json, os, re, sys, urllib.request
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)
BASE_URL = "https://cdn.shopify.com/s/files/1/0930/5820/4028/files/"
AGENT = "Mozilla/5.0 (compatible; QosmiPhotos/1.0)"


def taille(url):
    from PIL import Image
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=20) as r:
            im = Image.open(io.BytesIO(r.read()))
            return min(im.size)
    except Exception:
        return 0


def essayer(ean):
    e13 = ean.zfill(13)
    for ext in ("jpg", "png", "webp", "jpeg"):
        u = BASE_URL + e13 + "." + ext
        t = taille(u)
        if t:
            return ean, u, t
    return ean, None, 0


def main():
    import site_synchro as ss
    import site_variantes as sv
    if os.environ.get("SOLELUNA_EMAIL") or os.environ.get("TRISTA_URL"):
        ss.listes_serveur()
    sel = json.load(open(os.path.join(RACINE, "config", "selection.json"), encoding="utf-8"))["marques"]
    connues = set()
    for f in ("photos_trista.json", "photos_g5.json", "photos_flaconi.json", "photos_fiches.json", "photos_corrections.json", "photos_sites.json"):
        c = os.path.join(RACINE, "config", f)
        if os.path.exists(c):
            connues |= {k.lstrip("0") for k in (json.load(open(c, encoding="utf-8")).get("par_ean") or {})}
    cibles = set()
    for l in csv.DictReader(open(sv.TRISTA, encoding="utf-8-sig", newline=""), delimiter=";"):
        e = re.sub(r"\D", "", l.get("ean") or "").lstrip("0")
        if len(e) < 8 or e in connues:
            continue
        if not sv.marque_trista(l.get("product") or "", sel)[0]:
            continue
        cibles.add(e)
    print("Parfums des marques de la sélection sans photo connue : %d" % len(cibles), flush=True)
    trouves, petites = {}, 0
    with cf.ThreadPoolExecutor(12) as ex:
        for e, u, t in ex.map(essayer, sorted(cibles)):
            if u and t >= 500:
                trouves[e] = u
            elif u:
                petites += 1
    os.makedirs(os.path.join(RACINE, "rapports", "theme"), exist_ok=True)
    json.dump({"par_ean": trouves}, open(os.path.join(RACINE, "rapports", "theme", "photos_g2.json"), "w", encoding="utf-8"), indent=0)
    print("Photos trouvées (≥ 500 px) : %d ; trop petites : %d ; aucune : %d" % (len(trouves), petites, len(cibles) - len(trouves) - petites))


if __name__ == "__main__":
    main()
