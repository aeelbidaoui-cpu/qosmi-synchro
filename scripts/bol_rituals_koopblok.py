#!/usr/bin/env python3
"""Rituals sur bol : où on n'a pas le koopblok, peut-on baisser le prix pour le prendre ? (demande d'Amine du 29/11/2026 :
« concernant les produits rituals où on a pas le koopblok, va voir si on peut diminuer le prix pour aller chercher le koopblok »).

LECTURE SEULE : aucun prix n'est changé. Relit sur bol les produits Rituals disputés (relevé de plus de 5 h), puis classe
chaque produit où un autre vendeur a le koopblok :
  A. on est déjà au prix du koopblok ou en dessous et on ne l'a pas → ce n'est pas le prix (délai, mode d'envoi…) ;
  B. on peut encore descendre sous le koopblok en restant ≥ 3 € net (marge_nette_koopblok_eur) → baisse possible ;
  C. même à 3 € net on reste au-dessus du koopblok → bloqué par le plancher (net qu'on aurait au prix du koopblok indiqué).
Le net est calculé comme le robot (commission bol comptée telle que l'API la donne) ; « net_reel » ajoute ce que la facture
bol rend en réalité (commission facturée hors TVA : ÷ 1,21, vérifié sur la spécification du 27/11/2026).

Sortie : rapports/rituals_koopblok.csv (chiffré par le workflow) ; le journal n'affiche que des comptes."""
import collections
import csv
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bol_analyse as ba  # noqa: E402
import bol_regle as regle  # noqa: E402

RAP = os.path.join(ba.RACINE, "rapports")


def main():
    cfg = ba.lire_json(ba.CFG, {})
    moi = str(cfg.get("mon_retailer_id") or "")
    refs = {e: r for e, r in ba.references().items() if r.get("source") == 3}
    marche = ba.lire_json(ba.MARCHE, {})
    print("Rituals : %d références dans l'analyse bol" % len(refs), flush=True)
    if "--sans-releve" not in sys.argv:
        ba.releve(cfg, refs, marche, None)  # ne relit que les produits disputés vieux de plus de 5 h (et les jamais relevés)
        marche = ba.lire_json(ba.MARCHE, {})
    refus = ba.lire_json(os.path.join(ba.BASE, "bol_refus.json"), {})
    trop_hauts = {x.lstrip("0") for x in (refus.get("_prix_trop_haut") or {}).get("eans", [])}
    stats, lignes = collections.Counter(), []
    for e, ref in refs.items():
        m = marche.get(e)
        if ref.get("stock", 0) <= 0:
            stats["rupture chez Rituals"] += 1
            continue
        if not m or not m.get("existe"):
            stats["pas sur bol / pas relevé"] += 1
            continue
        offres = m.get("offres") or []
        autres = [o for o in offres if str(o.get("retailer")) != moi]
        miens = [o for o in offres if str(o.get("retailer")) == moi and o.get("prix")]
        gagnants = [o for o in offres if o.get("koopblok")]
        if not autres:
            stats["seul vendeur"] += 1
            continue
        if gagnants and all(str(o.get("retailer")) == moi for o in gagnants):
            stats["koopblok à nous"] += 1
            continue
        kb_autres = [o for o in gagnants if str(o.get("retailer")) != moi]
        if not kb_autres:
            stats["aucun koopblok attribué par bol"] += 1
            continue
        kb = min(kb_autres, key=lambda o: o["prix"])
        c = regle.cfg_pour(ref, cfg)
        fixe, pct = tuple(m["comm"]) if m.get("comm") else (0.0, 0.15)
        pl3 = regle.plancher(ref["achat"], dict(c, marge_nette_eur=float(cfg.get("marge_nette_koopblok_eur", 3))), fixe, pct)
        pl0 = regle.plancher(ref["achat"], dict(c, marge_nette_eur=0), fixe, pct)
        sous_kb = regle.down9(kb["prix"] - 0.001)
        if sous_kb >= kb["prix"]:
            sous_kb = round(sous_kb - 0.10, 2)
        net_sous_kb = regle.net(sous_kb, ref["achat"], c, fixe, pct)
        reel = lambda p, n: round(n + (fixe + pct * p) * (1 - 1 / 1.21), 2)
        d = regle.decider(ref, {"existe": True, "offres": offres, "bornes": m.get("bornes") or {},
                                "comm": (fixe, pct), "ecart": m.get("ecart", 0)}, cfg)
        notre_prix = min(o["prix"] for o in miens) if miens else None
        notre_liv = min((o.get("livraison_max") or "" for o in miens), default="") if miens else ""
        if notre_prix is not None and notre_prix <= kb["prix"] + 1e-9:
            cas = "A · déjà au prix du koopblok ou moins : pas le prix"
        elif net_sous_kb >= float(cfg.get("marge_nette_koopblok_eur", 3)) - 1e-9:
            cas = "B · baisse possible en restant ≥ 3 € net"
        else:
            cas = "C · bloqué par le plancher 3 € net"
        if notre_prix is None:
            cas += " (offre pas en ligne)"
        stats[cas] += 1
        lignes.append({
            "cas": cas, "ean": e, "nom": ref.get("nom", ""), "cout_rituals_ht": ref["achat"],
            "notre_prix": notre_prix if notre_prix is not None else "", "notre_livraison_max": notre_liv,
            "prix_vise_robot": d.get("prix") or "", "decision_robot": d.get("decision", ""),
            "koopblok_prix": kb["prix"], "koopblok_pays": kb.get("pays", ""), "koopblok_mode": kb.get("mode", ""),
            "koopblok_livraison_max": kb.get("livraison_max", ""), "vendeurs_autres": len({o.get("retailer") for o in autres}),
            "prix_sous_koopblok": sous_kb, "net_sous_koopblok": round(net_sous_kb, 2),
            "net_reel_sous_koopblok": reel(sous_kb, net_sous_kb),
            "prix_a_3_eur_net": pl3 or "", "prix_a_0_eur_net": pl0 or "",
            "baisse_necessaire_eur": round(notre_prix - sous_kb, 2) if notre_prix is not None else "",
            "refus_bol": ("prix trop haut selon bol (offre retirée)" if e.lstrip("0") in trop_hauts else
                          "%s (%s)" % ((refus.get(e) or {}).get("raison", "")[:160],
                                       time.strftime("%d/%m", time.localtime((refus.get(e) or {}).get("t", 0))))
                          if refus.get(e) else ""),
            "palier_ecart_pct": round(float(m.get("ecart") or 0) * 100, 1),
            "releve": time.strftime("%d/%m %H:%M", time.localtime(m.get("t", 0)))})
    lignes.sort(key=lambda r: (r["cas"], -(r["net_sous_koopblok"] or 0)))
    os.makedirs(RAP, exist_ok=True)
    with open(os.path.join(RAP, "rituals_koopblok.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()) if lignes else ["ean"], delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    for k, n in sorted(stats.items()):
        print("  %4d × %s" % (n, k))
    modes = collections.Counter(r["koopblok_mode"] for r in lignes)
    print("mode d'envoi du vendeur qui a le koopblok : %s" % ", ".join("%s %d" % (k or "?", n) for k, n in modes.most_common()))


if __name__ == "__main__":
    main()
