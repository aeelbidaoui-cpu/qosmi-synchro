#!/usr/bin/env python3
"""Factures bol et leurs spécifications depuis le début (11/12/2026, Amine : « calcule depuis le début toutes mes ventes bol,
combien ça m'a rapporté net »). Lecture seule. Sortie : rapports/bol_factures.json (CONFIDENTIEL, chiffré par le workflow) :
liste des factures + spécification brute de chacune (ventes, commissions, étiquettes, corrections)."""
import datetime as dt, json, os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from bol_api import Bol  # noqa: E402

RACINE = os.path.dirname(ICI)


def main():
    bol = Bol()
    debut = dt.date(2026, 10, 1)
    fin = dt.date.today()
    factures, vus = [], set()
    d = debut
    while d <= fin:
        f = min(d + dt.timedelta(days=30), fin)
        try:
            r = bol.get("/retailer/invoices", {"period-start-date": d.isoformat(), "period-end-date": f.isoformat()}) or {}
        except RuntimeError as e:
            print("  liste %s → %s : %s" % (d, f, str(e)[:200])); r = {}
        for it in r.get("invoiceListItems") or []:
            if it.get("invoiceId") not in vus:
                vus.add(it.get("invoiceId")); factures.append(it)
        d = f + dt.timedelta(days=1)
    print("Factures bol : %d" % len(factures))
    sortie = {"factures": factures, "specs": {}}
    for it in factures:
        i = it.get("invoiceId")
        try:
            s = bol.get("/retailer/invoices/%s/specification" % i)
        except RuntimeError as e:
            print("  spécification %s : %s" % (i, str(e)[:200])); s = None
        sortie["specs"][i] = s
        print("  facture %s : spécification %s" % (i, "ok" if s else "vide"))
    os.makedirs(os.path.join(RACINE, "rapports"), exist_ok=True)
    json.dump(sortie, open(os.path.join(RACINE, "rapports", "bol_factures.json"), "w"))


if __name__ == "__main__":
    main()
