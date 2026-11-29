#!/usr/bin/env python3
"""Produits du 3e grossiste (sans minimum) à ajouter sur bol (demande d'Amine du 29/11/2026 : « on ira voir quels
produits on peut rajouter sur bol.com pour vendre »).

  --opportunites [--max N] : télécharge le catalogue du 3e grossiste (scripts/grossiste_g3.py), relève sur bol les EAN
      jamais relevés (ou relevés il y a plus de 7 jours), puis applique la règle bol (bol_regle.decider) avec le coût de ce
      grossiste → rapports/g3_opportunites.csv (chiffré par le workflow) + comptes dans le journal.
      AUCUNE publication : la liste est d'abord montrée à Amine.

Coût d'une pièce = prix HT du catalogue (promo si elle existe) + part du port d'achat « g3_envoi_fournisseur_eur »
(config/bol.json, 4 € par défaut : Bpost 9,90 € par colis + 9,90 € de manutention sous 500 €, commandes groupées
de plusieurs pièces), puis les frais bol habituels de la règle (emballage, envoi client, commission, provision retours).
Bénéfice minimum : 7 € (10 € seul vendeur, 3 € pour prendre le koopblok), comme les autres sources.
Le dépôt est public : le journal n'affiche que des nombres."""
import collections
import csv
import os
import re
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bol_analyse as ba  # noqa: E402
import bol_regle as regle  # noqa: E402
import grossiste_g3 as g3  # noqa: E402

VENDABLES = (regle.OUI_SEUL, regle.OUI_GAGNABLE, regle.OUI_PLUS_CHER, regle.OUI_A_NOUS)
RAP = os.path.join(ba.RACINE, "rapports")
NOMS_SOURCES = {None: "fournisseur 1", 1: "fournisseur 1", 2: "fournisseur 2", 3: "Rituals", 4: "fournisseur 4", 5: "3e grossiste"}


def refs_g3(cfg):
    envoi = float(cfg.get("g3_envoi_fournisseur_eur", 4.0))
    sel = ba.lire_json(os.path.join(ba.RACINE, "config", "selection.json"), {})
    interdits = {e.lstrip("0") for e in sel.get("ean_interdits") or []} | {e.lstrip("0") for e in cfg.get("ean_exclus") or []}
    refs = {}
    for x in g3.catalogue():
        e = x["ean"].lstrip("0")
        if len(e) < 8 or e in interdits or not x["achat"] or x["stock"] <= 0 or ba.EXCLUS_BOL_G2.search(x["nom"]):
            continue
        e13 = e.zfill(13)
        refs[e13] = {"ean": e13, "achat": x["achat"], "stock": x["stock"], "testeur": False, "abime": False,
                     "nom": x["nom"], "marque": x.get("marque") or "", "source": 5,
                     "reglages": {"envoi_fournisseur_eur": envoi}}
    return refs


def opportunites():
    cfg = ba.lire_json(ba.CFG, {})
    actuels = ba.references()  # sources déjà sur bol (fournisseur 1, Trista, Rituals, fournisseur 4) selon config/bol.json
    nouveaux = refs_g3(cfg)
    marche = ba.lire_json(ba.MARCHE, {})
    vieux = time.time() - 7 * 86400
    a_relever = {e: r for e, r in nouveaux.items() if e not in marche or marche[e].get("t", 0) < vieux}
    maxi = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else None
    print("3e grossiste : %d références vendables (en stock, hors testeurs/échantillons) ; %d à relever sur bol"
          % (len(nouveaux), len(a_relever)), flush=True)
    if a_relever:
        ba.releve(cfg, a_relever, marche, maxi)
        marche = ba.lire_json(ba.MARCHE, {})
    stats, lignes = collections.Counter(), []
    for e, ref in nouveaux.items():
        m = marche.get(e)
        if not m:
            stats["pas encore relevé sur bol"] += 1
            continue
        mm = {"existe": m["existe"], "offres": m["offres"], "bornes": m["bornes"],
              "comm": tuple(m["comm"]) if m.get("comm") else None, "ecart": m.get("ecart", 0)}
        d = regle.decider(ref, mm, cfg)
        if d["decision"] not in VENDABLES:
            stats["non · " + d["decision"]] += 1
            continue
        actu = actuels.get(e)
        da = regle.decider(actu, mm, cfg) if actu and actu.get("stock", 0) > 0 else {"decision": "aucune source en stock", "net": None}
        if da["decision"] not in VENDABLES:
            etat = "nouveau sur bol"
        elif (d.get("net") or 0) > (da.get("net") or 0) + 1:
            etat = "mieux que la source actuelle"
        else:
            etat = "source actuelle meilleure"
        stats["%s · %s" % (etat, d["decision"])] += 1
        moi = str(cfg.get("mon_retailer_id") or "")
        kb = [o["prix"] for o in m["offres"] if o.get("koopblok")]
        autres = {o.get("retailer") for o in m["offres"] if str(o.get("retailer")) != moi}
        lignes.append({"ean": e, "etat": etat, "decision": d["decision"], "marque": ref["marque"], "nom": ref["nom"],
                       "achat_ht": ref["achat"], "stock_grossiste": ref["stock"], "prix_bol_vise": d["prix"],
                       "net_estime": d["net"], "koopblok_bol": min(kb) if kb else "", "vendeurs_concurrents": len(autres),
                       "source_actuelle": NOMS_SOURCES.get((actu or {}).get("source"), "") if actu else "",
                       "decision_source_actuelle": da["decision"], "net_source_actuelle": da.get("net")})
    ordre = {"nouveau sur bol": 0, "mieux que la source actuelle": 1, "source actuelle meilleure": 2}
    lignes.sort(key=lambda r: (ordre[r["etat"]], -(r["net_estime"] or 0)))
    os.makedirs(RAP, exist_ok=True)
    with open(os.path.join(RAP, "g3_opportunites.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()) if lignes else ["ean"], delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    for k, n in stats.most_common():
        print("  %5d × %s" % (n, k))
    for etat in ordre:
        nets = [r["net_estime"] for r in lignes if r["etat"] == etat and r["net_estime"]]
        if nets:
            print("%s : %d produits, gain net moyen %.2f €" % (etat, len(nets), sum(nets) / len(nets)))


if __name__ == "__main__":
    opportunites()
