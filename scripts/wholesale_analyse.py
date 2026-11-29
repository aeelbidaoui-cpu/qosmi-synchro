#!/usr/bin/env python3
"""Analyse pour l'offre Wholesale B2B (29/11/2026, demande d'Amine) : catalogue complet du grossiste principal + stock
propre + prix et ventes du site, pour bâtir la règle de prix pro (marge, minimum de pièces, paliers de volume).

Le dépôt est PUBLIC : les coûts d'achat ne sortent que CHIFFRÉS (clé AES chiffrée par la clé publique RSA passée dans
CLE_PUBLIQUE), dans rapports/wholesale.enc (artefact du workflow). Le journal n'affiche que des nombres."""
import base64, csv, gzip, json, os, re, subprocess, sys, tempfile, datetime as dt
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)


def nombre(v):
    try:
        return float(str(v).replace(",", ".").strip() or 0)
    except ValueError:
        return 0.0


def grossiste():
    import site_synchro
    site_synchro.listes_serveur()
    src = os.path.join(RACINE, "base", "soleluna_liste.csv")
    with open(src, encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.reader(f.read().replace("\r\n", "\n").replace("\r", "\n").splitlines(), delimiter=";"))
    tete = [h.strip().upper() for h in lignes[0]]
    out = []
    for l in lignes[1:]:
        r = dict(zip(tete, [c.strip() for c in l]))
        out.append({"id": r.get("ID"), "ean": re.sub(r"\D", "", r.get("EAN") or ""), "marque": r.get("BRAND"),
                    "titre": r.get("TITLE"), "type": r.get("TYPE"), "vol": r.get("VOLUME"), "sexe": r.get("SEX"),
                    "coffret": r.get("SET"), "testeur": (r.get("TESTER") or "").strip() == "1",
                    "abime": bool((r.get("DAMAGED") or "").strip()), "achat": nombre(r.get("PRICE")),
                    "stock": int(nombre(r.get("STOCK")))})
    print("grossiste : %d lignes, colonnes %s" % (len(out), ",".join(tete)), flush=True)
    return out


def trista():
    import site_synchro, site_variantes as sv
    site_synchro.liste_bons_plans()
    if not os.path.exists(sv.TRISTA):
        print("trista : liste absente", flush=True)
        return []
    with open(sv.TRISTA, encoding="utf-8-sig", newline="") as f:
        out = [{"ean": re.sub(r"\D", "", l.get("ean") or ""), "nom": l.get("product"), "stock": int(nombre(l.get("stock"))),
                "achat": nombre(l.get("price"))} for l in csv.DictReader(f, delimiter=";")]
    print("trista : %d lignes" % len(out), flush=True)
    return out


def site():
    from shopify_api import Shopify
    s = Shopify()
    Q = """query($c: String) { productVariants(first: 250, after: $c) { pageInfo { hasNextPage endCursor }
      nodes { sku barcode price inventoryQuantity title product { title vendor status }
      inventoryItem { unitCost { amount } } } } }"""
    out, c = [], None
    while True:
        d = s.gql(Q, {"c": c})["productVariants"]
        for v in d["nodes"]:
            out.append({"sku": v["sku"], "ean": re.sub(r"\D", "", v["barcode"] or ""), "prix": nombre(v["price"]),
                        "q": v["inventoryQuantity"], "v": v["title"], "t": v["product"]["title"],
                        "m": v["product"]["vendor"], "st": v["product"]["status"],
                        "c": nombre(((v["inventoryItem"] or {}).get("unitCost") or {}).get("amount"))})
        if not d["pageInfo"]["hasNextPage"]:
            break
        c = d["pageInfo"]["endCursor"]
    # ventes des 90 derniers jours, par EAN
    depuis = (dt.date.today() - dt.timedelta(days=90)).isoformat()
    QO = """query($c: String, $q: String) { orders(first: 100, after: $c, query: $q) { pageInfo { hasNextPage endCursor }
      nodes { lineItems(first: 50) { nodes { quantity variant { barcode } } } } } }"""
    ventes, c = {}, None
    while True:
        d = s.gql(QO, {"c": c, "q": "created_at:>=%s" % depuis})["orders"]
        for o in d["nodes"]:
            for li in o["lineItems"]["nodes"]:
                e = re.sub(r"\D", "", ((li.get("variant") or {}).get("barcode")) or "")
                if e:
                    ventes[e] = ventes.get(e, 0) + li["quantity"]
        if not d["pageInfo"]["hasNextPage"]:
            break
        c = d["pageInfo"]["endCursor"]
    print("site : %d variantes, %d EAN vendus en 90 jours" % (len(out), len(ventes)), flush=True)
    return out, ventes


def chiffrer(donnees, chemin):
    d = tempfile.mkdtemp()
    pub, cle, brut = (os.path.join(d, x) for x in ("pub.pem", "cle.bin", "brut.gz"))
    open(pub, "w").write(os.environ["CLE_PUBLIQUE"].replace("\\n", "\n"))
    open(cle, "wb").write(os.urandom(32))
    with gzip.open(brut, "wt", encoding="utf-8") as f:
        json.dump(donnees, f)
    subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", brut, "-out", chemin + ".data",
                    "-pass", "file:" + cle], check=True)
    ck = subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", pub, "-in", cle], check=True,
                        capture_output=True).stdout
    os.remove(brut)
    with open(chemin, "w") as f:
        json.dump({"cle": base64.b64encode(ck).decode(),
                   "data": base64.b64encode(open(chemin + ".data", "rb").read()).decode()}, f)
    os.remove(chemin + ".data")


def main():
    g = grossiste()
    t = trista()
    variantes, ventes = site()
    os.makedirs(os.path.join(RACINE, "rapports", "theme"), exist_ok=True)
    chiffrer({"grossiste": g, "trista": t, "site": variantes, "ventes90": ventes, "date": dt.date.today().isoformat()},
             os.path.join(RACINE, "rapports", "theme", "wholesale.enc"))
    print("OK wholesale-analyse : %d lignes grossiste, %d variantes site (sortie chiffrée)" % (len(g), len(variantes)))


if __name__ == "__main__":
    main()
