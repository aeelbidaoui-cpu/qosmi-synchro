#!/usr/bin/env python3
"""Favoris de l'accueil qui changent chaque jour (Amine, 11/12/2026 : « les parfums sous Favoris, change-les chaque 24 h,
comme ça il n'y a pas toujours les mêmes parfums qui s'affichent »).

Chaque nuit (quotidien.yml), pour chaque onglet de la section « Favoris » (qk_favoris de templates/index.json) :
  - on prend les parfums de la collection de l'onglet (en vente, avec une photo d'au moins 600 px, 800 px pour les coffrets),
    des maisons mises en avant (réglage « vedettes » de la section, tiré de config/selection.json) sauf pour les onglets Arabes et Coffrets ;
  - on les mélange avec le jour comme graine (même jour = même choix, rejouable sans changer le résultat) ;
  - les 12 premiers d'hier passent à la fin, pour que les 10 affichés changent bien d'un jour à l'autre ;
  - les 24 premiers (limite du réglage « produits ») sont écrits dans l'onglet. La page montre les 10 premiers disponibles.
Seul templates/index.json du thème publié est réécrit. Un passage de theme-rk remet les listes fixes jusqu'à la nuit suivante.

  python3 scripts/favoris_jour.py           → écrit le choix du jour
  python3 scripts/favoris_jour.py --essai   → affiche le choix du jour sans rien écrire
"""
import datetime, hashlib, os, re, sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from shopify_api import Shopify  # noqa: E402
from site_theme import Q_THEMES, fichiers_theme  # noqa: E402
from theme_rk import lire, ecrire  # noqa: E402

SECTION = "qk_favoris"
PAR_ONGLET = 24        # limite du réglage « produits » (product_list)
AFFICHES = 12          # ce qui est poussé à la fin le lendemain (10 affichés + 2 de marge)
SANS_FILTRE_MAISON = {"parfums-arabes", "coffrets"}
COFFRETS = ("Coffrets", "Geschenksets")
# onglet Coffrets : parfums seulement, pas les coffrets de soins (ex. Juvena masque yeux vu à l'essai du 11/12)
SOINS = re.compile(r"mask|masque|cream|creme|serum|lifting|wrinkle|rides|skin|peau|moistur|cleans|lotion-visage|juvenance|epigen|shampoo|shampoing|make-up|maquillage|mascara|lipstick-set|nail")

Q_COLL = """query($h: String!, $apres: String) { collectionByHandle(handle: $h) { products(first: 250, after: $apres) {
  nodes { handle vendor productType status featuredImage { width height } variants(first: 10) { nodes { availableForSale } } }
  pageInfo { hasNextPage endCursor } } } }"""


def candidats(s, handle, vedettes):
    out, apres = [], None
    while True:
        c = s.gql(Q_COLL, {"h": handle, "apres": apres})["collectionByHandle"]
        if not c:
            return []
        d = c["products"]
        for p in d["nodes"]:
            img = p.get("featuredImage") or {}
            mini = 800 if handle == "coffrets" else 600
            if p["status"] != "ACTIVE" or not any(v["availableForSale"] for v in p["variants"]["nodes"]):
                continue
            if min(img.get("width") or 0, img.get("height") or 0) < mini:
                continue
            if handle != "coffrets" and p.get("productType") in COFFRETS:
                continue
            if handle == "coffrets" and SOINS.search(p["handle"]):
                continue
            if handle not in SANS_FILTRE_MAISON and vedettes and p["vendor"].strip().lower() not in vedettes:
                continue
            out.append(p["handle"])
        if not d["pageInfo"]["hasNextPage"]:
            return out
        apres = d["pageInfo"]["endCursor"]


def ordre(jour, handle_coll, pool):
    return sorted(pool, key=lambda h: hashlib.sha1(("%s|%s|%s" % (jour, handle_coll, h)).encode()).hexdigest())


def choix(jour, hier, handle_coll, pool):
    vu_hier = set(ordre(hier, handle_coll, pool)[:AFFICHES])
    o = ordre(jour, handle_coll, pool)
    return ([h for h in o if h not in vu_hier] + [h for h in o if h in vu_hier])[:PAR_ONGLET]


def main():
    essai = "--essai" in sys.argv
    s = Shopify()
    themes = s.gql(Q_THEMES)["themes"]["nodes"]
    pub = next(t for t in themes if t["role"] == "MAIN")
    brut = fichiers_theme(s, pub["id"], ["templates/index.json"])["templates/index.json"]
    entete, d = lire(brut)
    sec = d["sections"].get(SECTION)
    if not sec:
        raise SystemExit("Section %s absente de l'accueil" % SECTION)
    # mêmes maisons que la section elle-même (réglage « vedettes », tiré de config/selection.json par theme-rk)
    vedettes = {m.strip().lower() for m in (sec["settings"].get("vedettes") or "").splitlines() if m.strip()}
    auj = datetime.date.today()
    jour, hier = auj.isoformat(), (auj - datetime.timedelta(days=1)).isoformat()
    for bid in sec.get("block_order", list(sec["blocks"])):
        b = sec["blocks"][bid]
        coll = b["settings"].get("collection")
        if not coll:
            continue
        pool = candidats(s, coll, vedettes)
        if len(pool) < 10:
            print("  %-16s %4d parfums possibles : trop peu, liste actuelle gardée" % (coll, len(pool)))
            continue
        liste = choix(jour, hier, coll, pool)
        b["settings"]["produits"] = liste
        print("  %-16s %4d parfums possibles → %s …" % (coll, len(pool), ", ".join(liste[:4])))
    if essai:
        print("Essai : rien n'est écrit.")
        return
    r = s.gql("""mutation($id: ID!, $f: [OnlineStoreThemeFilesUpsertFileInput!]!) { themeFilesUpsert(themeId: $id, files: $f) {
                 upsertedThemeFiles { filename } userErrors { field message } } }""",
              {"id": pub["id"], "f": [{"filename": "templates/index.json", "body": {"type": "TEXT", "value": ecrire(entete, d)}}]})
    err = r["themeFilesUpsert"]["userErrors"]
    if err:
        raise SystemExit("Shopify refuse : %s" % err)
    print("Favoris du %s écrits sur l'accueil (%s)." % (jour, pub["name"]))


if __name__ == "__main__":
    main()
