#!/usr/bin/env python3
"""Ventes à des particuliers par pays depuis le 01/09/2026 (07/12/2026, Amine : seuil OSS de 10 000 €).

bol (commandes envoyées par nous, FBR) + site Qosmi (Shopify). Le seuil OSS compte les ventes à distance de biens
vers d'autres pays de l'UE (HT). Sortie : rapports/ventes_pays.csv (chiffré par le workflow : dépôt public).

  python3 scripts/ventes_pays.py
"""
import csv
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)
SORTIE = os.path.join(RACINE, "rapports", "ventes_pays.csv")
DEPUIS = os.environ.get("DEPUIS") or "2026-09-01"
TVA = {"BE": 0.21, "NL": 0.21, "FR": 0.20, "LU": 0.17, "DE": 0.19, "ES": 0.21, "IT": 0.22, "PT": 0.23, "PL": 0.23}


def bol_lignes():
    from bol_api import Bol
    bol = Bol()
    out, plus_ancienne, vus = [], None, set()
    for statut in ("OPEN", "SHIPPED"):
        for page in range(1, 61):
            d = bol.get("/retailer/orders", {"status": statut, "fulfilment-method": "FBR", "page": page}) or {}
            if not d.get("orders"):
                break
            for c in d["orders"]:
                date = (c.get("orderPlacedDateTime") or "")[:10]
                if date < DEPUIS or c["orderId"] in vus:
                    continue
                vus.add(c["orderId"])
                plus_ancienne = min(plus_ancienne or date, date)
                det = bol.get("/retailer/orders/%s" % c["orderId"]) or {}
                pays = ((det.get("shipmentDetails") or {}).get("countryCode") or "?").upper()
                for it in det.get("orderItems") or []:
                    q = int(it.get("quantity") or 1) - int(it.get("quantityCancelled") or 0)
                    if q <= 0:
                        continue
                    out.append({"canal": "bol", "commande": c["orderId"], "date": date, "pays": pays,
                                "ttc": round(float(it.get("unitPrice") or 0) * q, 2), "pro": ""})
    return out, plus_ancienne


Q = """query($q: String!, $apres: String) { orders(first: 100, after: $apres, query: $q) {
  pageInfo { hasNextPage endCursor }
  nodes { name createdAt cancelledAt test displayFinancialStatus
    totalPriceSet { shopMoney { amount } } totalRefundedSet { shopMoney { amount } }
    shippingAddress { countryCodeV2 company } billingAddress { countryCodeV2 company }
    purchasingEntity { __typename } } } }"""


def shopify_lignes():
    from shopify_api import Shopify
    s = Shopify()
    out, apres = [], None
    while True:
        d = s.gql(Q, {"q": "created_at:>=%s" % DEPUIS, "apres": apres})["orders"]
        for o in d["nodes"]:
            if o.get("cancelledAt") or o.get("test") or o.get("displayFinancialStatus") in ("PENDING", "VOIDED", "EXPIRED"):
                continue
            adr = o.get("shippingAddress") or o.get("billingAddress") or {}
            ttc = float(o["totalPriceSet"]["shopMoney"]["amount"]) - float(o["totalRefundedSet"]["shopMoney"]["amount"])
            pro = "oui" if (o.get("purchasingEntity") or {}).get("__typename") == "PurchasingCompany" else ""
            out.append({"canal": "site", "commande": o["name"], "date": o["createdAt"][:10],
                        "pays": (adr.get("countryCodeV2") or "?").upper(), "ttc": round(ttc, 2), "pro": pro})
        if not d["pageInfo"]["hasNextPage"]:
            return out
        apres = d["pageInfo"]["endCursor"]


def main():
    lignes, plus_ancienne = bol_lignes()
    try:
        lignes += shopify_lignes()
    except Exception as e:  # noqa: BLE001
        print("Shopify illisible : %s" % str(e)[:120])
    for l in lignes:
        l["ht_tva_belge"] = round(l["ttc"] / 1.21, 2)
    tot = {}
    for l in lignes:
        k = (l["canal"], l["pays"], "pro" if l["pro"] else "particulier")
        t = tot.setdefault(k, [0, 0.0, 0.0])
        t[0] += 1
        t[1] += l["ttc"]
        t[2] += l["ht_tva_belge"]
    os.makedirs(os.path.dirname(SORTIE), exist_ok=True)
    with open(SORTIE, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["RESUME", "canal", "pays", "client", "lignes", "total_ttc", "total_ht_si_tva_belge"])
        for (c, p, cl), (n, ttc, ht) in sorted(tot.items()):
            w.writerow(["", c, p, cl, n, round(ttc, 2), round(ht, 2)])
        hors_be = sum(v[2] for (c, p, cl), v in tot.items() if p not in ("BE", "?") and cl == "particulier")
        w.writerow(["", "TOTAL hors Belgique (particuliers, HT)", "", "", "", "", round(hors_be, 2)])
        w.writerow(["", "plus ancienne commande bol lue", plus_ancienne or "", "", "", "", ""])
        w.writerow([])
        champs = ["canal", "commande", "date", "pays", "pro", "ttc", "ht_tva_belge"]
        w.writerow(champs)
        for l in sorted(lignes, key=lambda x: x["date"]):
            w.writerow([l[c] for c in champs])
    print("Ventes par pays depuis le %s : %d lignes (détail chiffré)." % (DEPUIS, len(lignes)))


if __name__ == "__main__":
    main()
