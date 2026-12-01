#!/usr/bin/env python3
"""Photos prises sur le site officiel de chaque marque, par EAN (01/12/2026).

Amine (01/12) : « si le grossiste vend du Carner Barcelona, j'ai l'autorisation de Carner Barcelona de reprendre les
images depuis le site de la marque ». Beaucoup de sites de marques tournent sur Shopify : la page /products/<fiche>.js
donne l'EAN de chaque format (barcode) et les photos avec leur taille. On ne garde que les correspondances EAN exactes
(règle du 30/11 : jamais par le nom seul) et les photos d'au moins 500 px.

Entrée : config/sites_marques.json {"sites": {"Marque": "domaine"}}.
Sortie : rapports/theme/photos_sites.json {"par_ean": {EAN: URL}} (à recopier dans config/photos_sites.json),
journal : par marque, Shopify oui/non, nombre de fiches, d'EAN et de photos retenues."""
import concurrent.futures as cf, json, os, sys, time, urllib.request
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
AGENT = "Mozilla/5.0 (compatible; QosmiPhotos/1.0)"


def lire(url, essais=3):
    for i in range(essais):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(3 * (i + 1))
                continue
            return None
        except Exception:
            time.sleep(1)
    return None


def fiches(base):
    out, page = [], 1
    while page <= 40:
        d = lire("%s/products.json?limit=250&page=%d" % (base, page))
        if not d or not d.get("products"):
            break
        out += [p["handle"] for p in d["products"]]
        if len(d["products"]) < 250:
            break
        page += 1
    return out


def photos_fiche(base, h):
    d = lire("%s/products/%s.js" % (base, h))
    res = {}
    if not d:
        return res
    medias = {m.get("id"): m for m in d.get("media") or []}
    premiere = next((m for m in d.get("media") or [] if m.get("media_type") == "image"), None)
    for v in d.get("variants") or []:
        e = "".join(c for c in str(v.get("barcode") or "") if c.isdigit()).lstrip("0")
        if len(e) < 8:
            continue
        m = (v.get("featured_media") and medias.get(v["featured_media"].get("id"))) or v.get("featured_media") or premiere
        if not m:
            continue
        w, hh = m.get("width") or 0, m.get("height") or 0
        src = m.get("src") or (m.get("preview_image") or {}).get("src")
        if not src:
            continue
        if src.startswith("//"):
            src = "https:" + src
        res[e] = (src.split("?")[0], min(w, hh))
    return res


def main():
    sites = json.load(open(os.path.join(RACINE, "config", "sites_marques.json"), encoding="utf-8"))["sites"]
    trouves = {}
    for marque, dom in sites.items():
        base = None
        for b in ("https://" + dom, "https://www." + dom):
            if lire(b + "/products.json?limit=1"):
                base = b
                break
        if not base:
            print("%-28s pas de catalogue Shopify lisible" % marque, flush=True)
            continue
        hs = fiches(base)
        par = {}
        with cf.ThreadPoolExecutor(4) as ex:
            for r in ex.map(lambda h: photos_fiche(base, h), hs):
                par.update(r)
        bons = {e: u for e, (u, t) in par.items() if t >= 500}
        trouves.update(bons)
        print("%-28s %4d fiches, %4d EAN, %4d photos ≥ 500 px" % (marque, len(hs), len(par), len(bons)), flush=True)
    os.makedirs(os.path.join(RACINE, "rapports", "theme"), exist_ok=True)
    json.dump({"par_ean": trouves}, open(os.path.join(RACINE, "rapports", "theme", "photos_sites.json"), "w", encoding="utf-8"), indent=0)
    print("Total : %d EAN avec photo" % len(trouves))


if __name__ == "__main__":
    main()
