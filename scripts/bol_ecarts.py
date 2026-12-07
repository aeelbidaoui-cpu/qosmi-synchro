#!/usr/bin/env python3
"""Écarts d'achat (07/12/2026, demande d'Amine : « vérifie pour tous les parfums dans le même cas, marques arabes et
mainstream aussi ») : tous les produits de nos fournisseurs dont le prix d'achat est très en dessous du prix qui gagne
le koopblok sur bol, et ce que devient notre offre (absente, retirée « prix trop haut », invisible et pourquoi).

  python3 scripts/bol_ecarts.py   → rapports/bol_ecarts.csv (confidentiel, chiffré par le workflow)

Net « réel » = ce que bol nous verse vraiment : commission ÷ 1,21 (autoliquidation), étiquette bol NL 6,90 €, carton
0,60 €, part de port fournisseur 1 € par pièce. Le journal du dépôt (public) n'affiche que des nombres.
"""
import csv
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bol_analyse as ba  # noqa: E402

SORTIE = os.path.join(ba.RACINE, "rapports", "bol_ecarts.csv")
NET_MIN = float(os.environ.get("NET_MIN") or 10)
MAX_DETAILS = int(os.environ.get("MAX_DETAILS") or 600)
SOURCES = {1: "SoleLuna", 2: "Trista", 3: "Rituals", 4: "source 4", 5: "source 5"}


def net_reel(prix, achat, fixe, pct):
    return prix / 1.21 - (pct * prix + fixe) / 1.21 - achat - 1.0 - 6.90 - 0.60


def main():
    from bol_api import Bol
    from bol_publier import offres_en_ligne
    cfg = ba.lire_json(ba.CFG, {})
    moi = str(cfg.get("mon_retailer_id") or "")
    refs = ba.references()
    marche = ba.lire_json(ba.MARCHE, {})
    dec = (ba.lire_json(ba.DECISIONS, {}) or {}).get("decisions") or {}
    refus = ba.lire_json(os.path.join(ba.BASE, "bol_refus.json"), {})
    trop_hauts = {e.lstrip("0") for e in (refus.get("_prix_trop_haut") or {}).get("eans", [])}
    lignes = []
    for e, ref in refs.items():
        if ref.get("stock", 0) <= 0 or ref.get("testeur") or ref.get("abime"):
            continue
        m = marche.get(e) or {}
        autres = [o for o in m.get("offres") or [] if str(o.get("retailer")) != moi and o.get("prix")]
        kb_autres = [o["prix"] for o in autres if o.get("koopblok")]
        kb_nous = any(o.get("koopblok") and str(o.get("retailer")) == moi for o in m.get("offres") or [])
        if not kb_autres and not kb_nous:
            continue
        prix_kb = min(kb_autres) if kb_autres else min(o["prix"] for o in m["offres"] if o.get("koopblok"))
        fixe, pct = m.get("comm") or (1.15, 0.13)
        vente = round(prix_kb - 0.01, 2)
        net = net_reel(vente, ref["achat"], fixe, pct)
        if net < NET_MIN:
            continue
        d = dec.get(e) or {}
        lignes.append({"ean": e, "produit": ref["nom"], "marque": ref.get("marque", ""),
                       "fournisseur": SOURCES.get(ref.get("source") or 1, "?"), "achat_ht": ref["achat"],
                       "stock_fournisseur": ref["stock"], "koopblok_bol": prix_kb, "koopblok_a_nous": "oui" if kb_nous else "non",
                       "vendeurs_autres": len({str(o.get("retailer")) for o in autres}),
                       "net_reel_au_koopblok": round(net, 2), "ecart_pct": round(100 * (prix_kb / (ref["achat"] * 1.21) - 1)),
                       "decision_robot": d.get("decision") or "", "prix_robot": d.get("prix") or "",
                       "retire_prix_trop_haut": "oui" if e.lstrip("0") in trop_hauts else "",
                       "refus_creation": ((refus.get(e) or refus.get(e.lstrip("0")) or {}).get("raison") or "")[:160],
                       "offre_qosmi": "", "visible": "", "raisons_bol": ""})
    lignes.sort(key=lambda r: -r["net_reel_au_koopblok"])
    bol = Bol()
    en_ligne = offres_en_ligne(bol)
    vus = 0
    for r in lignes:
        o = en_ligne.get(r["ean"].lstrip("0"))
        if not o:
            r["offre_qosmi"] = "aucune"
            continue
        r["offre_qosmi"] = "oui (stock %s)" % o.get("stock")
        if vus >= MAX_DETAILS:
            continue
        vus += 1
        try:
            det = bol.get("/retailer/offers/%s" % o["offerId"]) or {}
            rs = det.get("notPublishableReasons") or []
            r["visible"] = "non" if rs else "oui"
            r["raisons_bol"] = " | ".join("%s %s" % (x.get("code"), (x.get("description") or "")[:90]) for x in rs)
        except Exception as err:  # noqa: BLE001
            r["raisons_bol"] = "lecture impossible : %s" % str(err)[:80]
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()) if lignes else ["ean"], delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    compte = {}
    for r in lignes:
        k = ("koopblok à nous" if r["koopblok_a_nous"] == "oui" else
             "retiré prix trop haut" if r["retire_prix_trop_haut"] else
             "pas d'offre" if r["offre_qosmi"] == "aucune" else
             "offre visible" if r["visible"] == "oui" else "offre invisible" if r["visible"] == "non" else "offre (non détaillée)")
        compte[k] = compte.get(k, 0) + 1
    print("Écarts bol (%s) : %d produits à %.0f € net ou plus au prix du koopblok" % (
        time.strftime("%d/%m/%Y %H:%M"), len(lignes), NET_MIN))
    for k, v in sorted(compte.items(), key=lambda kv: -kv[1]):
        print("  %-28s %5d" % (k, v))


if __name__ == "__main__":
    main()
