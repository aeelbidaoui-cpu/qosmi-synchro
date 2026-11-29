#!/usr/bin/env python3
"""Marques hors sélection dont des parfums ont une bonne photo (29/11/2026, Amine : « vasy rajoute les à la sélection »).
Lecture seule. Écrit rapports/theme/marques_candidates.json : {marque: nombre de fiches avec bonne photo}.
  --ajouter : ajoute ces marques à config/selection.json (la catégorie doit déjà être dans la sélection)."""
import collections, json, os, sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)


def main():
    import site_synchro as ss
    if os.environ.get("SOLELUNA_EMAIL"):
        ss.listes_serveur()
    produits = ss.sv.preparer(exemples=False)
    marques_sel, cats = ss.selection()
    cpt = collections.Counter()
    nom = {}
    for p in produits:
        m = p["marque"].lower()
        if m in marques_sel or p["type_fr"] not in cats or not p.get("photo_ok", True):
            continue
        if any(str(v.get("ean", "")).lstrip("0") in ss.INTERDITS for v in p["variantes"]):
            continue
        cpt[m] += 1
        nom[m] = p["marque"]
    res = {nom[m]: n for m, n in cpt.most_common()}
    os.makedirs(os.path.join(RACINE, "rapports", "theme"), exist_ok=True)
    json.dump(res, open(os.path.join(RACINE, "rapports", "theme", "marques_candidates.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("MARQUES HORS SÉLECTION AVEC BONNES PHOTOS : %d marques, %d fiches" % (len(res), sum(res.values())))
    for m, n in res.items():
        print("  %-35s %d" % (m, n))


if __name__ == "__main__":
    main()
