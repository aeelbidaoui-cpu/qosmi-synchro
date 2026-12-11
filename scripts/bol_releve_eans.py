#!/usr/bin/env python3
"""Relevé bol en direct d'une liste d'EAN quelconques (11/12/2026, Amine : « analyser des produits et regarder ceux qu'on
peut vendre sur bol »). Lecture seule : rien n'est publié. Pour chaque EAN : la fiche existe-t-elle sur bol, les offres NL/BE
(prix, koopblok, vendeur, mode d'envoi), les bornes d'étoiles. Les prix d'achat ne passent jamais par ici : le calcul du net
se fait hors du dépôt. Entrée : config/eans_bol_releve.txt (un EAN par ligne). Sortie : rapports/releve_eans.json
(chiffrée par le workflow)."""
import json, os, sys, time
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bol_analyse as ba  # noqa: E402
from bol_api import Bol  # noqa: E402

RACINE = os.path.dirname(ICI)
LIMITE_S = float(os.environ.get("LIMITE_S", "9000"))  # on s'arrête proprement avant la fin du job


def main():
    chemin = os.path.join(RACINE, "config", "eans_bol_releve.txt")
    eans = []
    for l in open(chemin, encoding="utf-8"):
        e = l.strip()
        if e.isdigit() and 8 <= len(e) <= 14 and e.zfill(13) not in eans:
            eans.append(e.zfill(13))
    cfg = ba.lire_json(ba.CFG, {})
    bol, t0, res = Bol(), time.time(), {}
    for i, e in enumerate(eans):
        if time.time() - t0 > LIMITE_S:
            print("Arrêt au temps limite : %d EAN relevés sur %d" % (i, len(eans)))
            break
        try:
            res[e] = ba.releve_ean(bol, e, cfg.get("pays", ["NL", "BE"]))
        except Exception as x:  # noqa: BLE001
            res[e] = {"erreur": str(x)[:120]}
        if i % 100 == 0:
            print("%d / %d" % (i, len(eans)), flush=True)
    os.makedirs(os.path.join(RACINE, "rapports"), exist_ok=True)
    json.dump({"moi": str(cfg.get("mon_retailer_id") or ""), "res": res},
              open(os.path.join(RACINE, "rapports", "releve_eans.json"), "w"))
    print("Relevé : %d EAN, %d présents sur bol" % (len(res), sum(1 for r in res.values() if r.get("existe"))))


if __name__ == "__main__":
    main()
