#!/usr/bin/env python3
"""Bilan complet Rituals sur bol (08/12/2026, Amine : « la Rituals marche bien sur bol, refais une analyse complète et mets
un maximum de produits Rituals sur bol que je peux me procurer, applique bien la règle »).

Pour chaque produit du catalogue Rituals belge : disponibilité (site / boutique), décision du robot (règle : 7 € net,
koopblok jusqu'à 3 €), offre bol (absente, visible, invisible et pourquoi), koopblok, net au prix du robot.
  python3 scripts/bol_rituals_bilan.py   → rapports/rituals_bilan.csv (confidentiel, chiffré par le workflow)
Le journal du dépôt (public) n'affiche que des nombres par catégorie.
"""
import csv
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bol_analyse as ba  # noqa: E402
import bol_rituals  # noqa: E402

SORTIE = os.path.join(ba.RACINE, "rapports", "rituals_bilan.csv")


def main():
    from bol_api import Bol
    from bol_publier import offres_en_ligne
    import time
    cfg = ba.lire_json(ba.CFG, {})
    moi = str(cfg.get("mon_retailer_id") or "")
    cat = (ba.lire_json(bol_rituals.SORTIE, {}) or {}).get("produits") or {}
    marche = ba.lire_json(ba.MARCHE, {})
    dec = (ba.lire_json(ba.DECISIONS, {}) or {}).get("decisions") or {}
    refus = ba.lire_json(os.path.join(ba.BASE, "bol_refus.json"), {})
    trop_hauts = {e.lstrip("0") for e in (refus.get("_prix_trop_haut") or {}).get("eans", [])}
    magasin = cfg.get("rituals_magasin") or {}
    auj = time.strftime("%Y-%m-%d")
    bol = Bol()
    en_ligne = offres_en_ligne(bol)
    lignes = []
    for code, p in cat.items():
        e = str(p.get("ean") or "")
        if not e:
            continue
        nom = p.get("nom") or ""
        if "card" in nom.lower() or "cadeaukaart" in nom.lower():
            continue
        m = marche.get(e) or marche.get(e.lstrip("0")) or {}
        offres = m.get("offres") or []
        autres = [o for o in offres if str(o.get("retailer")) != moi and o.get("prix")]
        kb = [o["prix"] for o in offres if o.get("koopblok")]
        kb_nous = any(o.get("koopblok") and str(o.get("retailer")) == moi for o in offres)
        d = dec.get(e) or {}
        o = en_ligne.get(e.lstrip("0"))
        dispo_site = p.get("dispo") == "InStock"
        dispo_mag = str(magasin.get(e, "")) >= auj
        lignes.append({
            "ean": e, "code": code, "produit": nom, "categorie": p.get("cat") or "",
            "prix_rituals_ttc": p.get("prix_ttc"), "prix_du_jour_ttc": p.get("prix_actuel_ttc"),
            "dispo_site": "oui" if dispo_site else "non", "dispo_boutique_jusqu_au": magasin.get(e, ""),
            "decision_robot": d.get("decision") or "", "prix_robot": d.get("prix") or "", "net_robot": d.get("net") or "",
            "koopblok_bol": min(kb) if kb else "", "koopblok_a_nous": "oui" if kb_nous else "",
            "autres_vendeurs": len({str(x.get("retailer")) for x in autres}), "fiche_bol_connue": "oui" if m else "non",
            "retire_prix_trop_haut": "oui" if e.lstrip("0") in trop_hauts else "",
            "refus_creation": ((refus.get(e) or refus.get(e.lstrip("0")) or {}).get("raison") or "")[:160],
            "offre_qosmi": ("oui (stock %s, %s €)" % (o.get("stock"), o.get("prix"))) if o else "aucune",
            "_offre": o, "visible": "", "raisons_bol": "", "_dispo": dispo_site or dispo_mag})
    for r in lignes:
        o = r.pop("_offre")
        if not o:
            continue
        try:
            det = bol.get("/retailer/offers/%s" % o["offerId"]) or {}
            rs = det.get("notPublishableReasons") or []
            r["visible"] = "non" if rs else "oui"
            r["raisons_bol"] = " | ".join("%s %s" % (x.get("code"), (x.get("description") or "")[:90]) for x in rs)
        except Exception as err:  # noqa: BLE001
            r["raisons_bol"] = "lecture impossible : %s" % str(err)[:80]

    def classe(r):
        if r["koopblok_a_nous"] == "oui" and r["visible"] == "oui":
            return "1 en vente, koopblok à nous"
        if r["visible"] == "oui":
            return "2 en vente, sans koopblok"
        if r["visible"] == "non":
            return "3 offre invisible (" + (r["raisons_bol"].split(" ")[0] or "?") + ")"
        if not r["_dispo"]:
            return "4 pas d'offre : en rupture (site) et pas vu en boutique"
        if r["retire_prix_trop_haut"]:
            return "5 pas d'offre : retirée « prix trop haut »"
        if r["refus_creation"]:
            return "6 pas d'offre : refusée par bol"
        if r["decision_robot"].startswith("non"):
            return "7 pas d'offre : règle (%s)" % r["decision_robot"]
        return "8 pas d'offre : autre"
    compte = {}
    for r in lignes:
        r["etat"] = classe(r)
        compte[r["etat"]] = compte.get(r["etat"], 0) + 1
    lignes.sort(key=lambda r: (r["etat"], r["produit"]))
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    champs = ["etat"] + [k for k in lignes[0] if k not in ("etat", "_dispo")] if lignes else ["ean"]
    with open(SORTIE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=champs, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(lignes)
    print("Bilan Rituals : %d produits du catalogue belge" % len(lignes))
    for k, v in sorted(compte.items()):
        print("  %-62s %4d" % (k, v))
    dec_c = {}
    for r in lignes:
        dec_c[r["decision_robot"] or "(aucune)"] = dec_c.get(r["decision_robot"] or "(aucune)", 0) + 1
    print("Décisions du robot : " + ", ".join("%s %d" % kv for kv in sorted(dec_c.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
