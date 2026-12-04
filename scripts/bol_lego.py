#!/usr/bin/env python3
"""Relevé LEGO sur bol (04/12/2026, demande d'Amine).

Lit le catalogue bol (recherche « lego »), puis pour chaque EAN : meilleur prix BE et NL, nombre de vendeurs, commission
bol exacte au meilleur prix. Calcule le prix d'achat TTC maximal qui laisse encore le bénéfice demandé (BENEFICE, passé
au lancement) :  net = prix/1,21 − commission(prix) − achat/1,21 − envoi − emballage.
→ rapports/lego_bol.csv (chiffré par le workflow). Le journal n'affiche que des nombres. AUCUNE publication."""
import csv
import os
import re
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bol_analyse as ba  # noqa: E402
from bol_api import Bol  # noqa: E402

BENEFICE = float(os.environ.get("BENEFICE") or 0)
ENVOI, EMBALLAGE = 6.80, 0.60


def catalogue(bol, maxi_pages=80):
    vus, out = set(), []
    for page in range(1, maxi_pages + 1):
        d = None
        for v in ("v11", "v10", "v9"):
            try:
                d = bol.appel("POST", "/retailer/products/list",
                              corps={"countryCode": "BE", "searchTerm": "lego", "sort": "RELEVANCE", "page": page},
                              accept="application/vnd.retailer.%s+json" % v) or {}
                break
            except RuntimeError as e:
                print("liste page %d (%s) : %s" % (page, v, str(e)[:400]), flush=True)
        if d is None:
            break
        prods = d.get("products") or []
        if not prods:
            break
        for p in prods:
            titre = p.get("title") or ""
            for x in p.get("eans") or []:
                e = str(x.get("ean") or "")
                if e and e not in vus and re.search(r"\blego\b", titre, re.I):
                    vus.add(e)
                    out.append((e, titre))
        print("page %d : %d produits LEGO au total" % (page, len(out)), flush=True)
    return out


def main():
    bol = Bol()
    debut = time.time()
    prods = catalogue(bol)
    lignes = []
    for i, (e, titre) in enumerate(prods):
        if time.time() - debut > 60 * 300:
            print("arrêt : durée maximale", flush=True)
            break
        m = ba.releve_ean(bol, e, ["BE", "NL"])
        offres = m["offres"]
        be = [o["prix"] for o in offres if o["pays"] == "BE" and o["prix"] > 0]
        nl = [o["prix"] for o in offres if o["pays"] == "NL" and o["prix"] > 0]
        prix = min(be) if be else (min(nl) if nl else 0)
        ligne = {"ean": e, "titre": titre, "set": (re.search(r"\b(\d{4,6})\b", titre) or [None, ""])[1],
                 "meilleur_be": min(be) if be else "", "meilleur_nl": min(nl) if nl else "",
                 "vendeurs": len({o["retailer"] for o in offres}), "commission_fixe": "", "commission_pct": "", "achat_max_ttc": ""}
        if prix:
            c = ba.commissions(bol, [(e, prix)]).get(e)
            if c:
                fixe, pct, _ = c
                maxi_ht = prix / 1.21 - (pct * prix + fixe) - ENVOI - EMBALLAGE - BENEFICE
                ligne.update(commission_fixe=fixe, commission_pct=round(pct * 100, 2), achat_max_ttc=round(maxi_ht * 1.21, 2))
        lignes.append(ligne)
        if (i + 1) % 100 == 0:
            print("%d EAN relevés" % (i + 1), flush=True)
    os.makedirs(os.path.join(ba.RACINE, "rapports"), exist_ok=True)
    with open(os.path.join(ba.RACINE, "rapports", "lego_bol.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()) if lignes else ["ean"], delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    print("LEGO sur bol : %d EAN, %d chiffrés ; appels API %d" % (
        len(lignes), sum(1 for l in lignes if l["achat_max_ttc"] != ""), bol.appels), flush=True)


if __name__ == "__main__":
    main()
