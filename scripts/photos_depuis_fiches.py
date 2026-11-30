#!/usr/bin/env python3
"""Photos reprises d'une AUTRE fiche du site, par EAN (01/12/2026). Amine (30/11) : « les fiches sans photos tu vas commencer
à chercher les photos ». Beaucoup de parfums en stock chez le grossiste restaient masqués faute de photo autorisée alors
qu'une autre fiche du site (souvent l'ancienne fiche du 03/11, archivée, ou l'ancien format) a déjà la vraie photo du flacon.

Pour chaque format en stock d'une fiche masquée faute de photo (marque dans la sélection), cherche une fiche (active,
brouillon ou archivée) qui a le MÊME EAN et une vraie photo (pas la pyramide des notes), et écrit
rapports/theme/photos_fiches.json ({"par_ean": {EAN: URL}}), à recopier dans config/photos_fiches.json.
Ajouts à la main possibles dans config/photos_fiches.json → "par_ean_main" (même flacon, autre contenance, vérifié à l'œil).
Lecture seule sur Shopify."""
import json, os, sys, time
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)

Q_V = """query($q: String!) { productVariants(first: 20, query: $q) { nodes { barcode product { handle title status
  media(first: 10) { nodes { ... on MediaImage { image { url width height } } } } } } } }"""


def main():
    import site_synchro as ss
    from shopify_api import Shopify
    if os.environ.get("SOLELUNA_EMAIL"):
        ss.listes_serveur()
    produits = ss.sv.preparer(exemples=False)
    sel = ss.selection()
    cibles = {}
    for p in produits:
        if p.get("photo_ok", True):
            continue
        p2 = dict(p, photo_ok=True)  # « serait-elle affichée avec une photo ? »
        if not ss.visible(p2, sel):
            continue
        for v in p["variantes"]:
            if v.get("ean") and int(ss.sv.sl.nombre(v.get("stock") or 0)) > 0:
                cibles[v["ean"].lstrip("0")] = "%s %s" % (p["titre_fr"], v["format_fr"])
    print("Formats en stock masqués faute de photo : %d EAN" % len(cibles), flush=True)
    s = Shopify()
    trouves = {}
    for i, (e, nom) in enumerate(sorted(cibles.items())):
        try:
            r = s.gql(Q_V, {"q": "barcode:%s OR barcode:0%s" % (e, e)})["productVariants"]["nodes"]
        except Exception as ex:
            print("  %s : erreur %s" % (e, str(ex)[:80]))
            time.sleep(2)
            continue
        for n in sorted(r, key=lambda n: {"ACTIVE": 0, "DRAFT": 1}.get(n["product"]["status"], 2)):
            if (n.get("barcode") or "").lstrip("0") != e:
                continue
            # règle d'Amine du 07/11 : pas de photo de mauvaise qualité → seulement les vraies photos d'au moins 600 px
            # (les photos du grossiste, 220-350 px, sont justement la raison du masquage)
            urls = [m["image"]["url"] for m in n["product"]["media"]["nodes"] if m.get("image") and "/pyramide-" not in m["image"]["url"]
                    and min(m["image"].get("width") or 0, m["image"].get("height") or 0) >= 600]
            if urls:
                trouves[e] = urls[0]
                print("TROUVE %s|%s|%s [%s]" % (e, nom, n["product"]["title"], n["product"]["status"]))
                break
        else:
            print("RIEN   %s|%s" % (e, nom))
    os.makedirs(os.path.join(RACINE, "rapports", "theme"), exist_ok=True)
    json.dump({"source": "photos d'autres fiches Qosmi, même EAN (01/12/2026)", "maj": time.strftime("%Y-%m-%d"), "par_ean": trouves},
              open(os.path.join(RACINE, "rapports", "theme", "photos_fiches.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("Photos reprises d'autres fiches : %d sur %d" % (len(trouves), len(cibles)))


if __name__ == "__main__":
    main()
