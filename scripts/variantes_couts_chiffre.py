#!/usr/bin/env python3
"""Toutes les variantes de la boutique (prix, coût d'achat, stock, EAN, SKU, adresse de la fiche), sortie CHIFFRÉE.
30/11/2026 : comparateur de prix Qosmi ↔ prix de référence Google (rapport Merchant Center), demandé par Amine
pour choisir les parfums à pousser en annonces Google Shopping. Le coût d'achat ne doit jamais apparaître en clair :
clé publique RSA dans CLE_PUBLIQUE (PEM), sortie gzip + AES (clé AES chiffrée RSA), en base64 sur plusieurs lignes."""
import base64, gzip, json, os, subprocess, sys, tempfile, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify

s = Shopify()
q = """{ productVariants { edges { node { id sku barcode price inventoryQuantity availableForSale
  inventoryItem { unitCost { amount } } product { id handle title status vendor } } } } }"""
op = s.gql("""mutation($q: String!) { bulkOperationRunQuery(query: $q) { bulkOperation { id } userErrors { message } } }""",
           {"q": q})["bulkOperationRunQuery"]["bulkOperation"]["id"]
while True:
    b = s.gql("query($id: ID!) { bulkOperation(id: $id) { status url } }", {"id": op})["bulkOperation"]
    if b["status"] in ("COMPLETED", "FAILED", "CANCELED", "EXPIRED"):
        break
    time.sleep(5)
out = []
for l in urllib.request.urlopen(b["url"]).read().decode().splitlines() if b.get("url") else []:
    v = json.loads(l)
    p = v.get("product") or {}
    out.append({"v": v["id"].split("/")[-1], "p": (p.get("id") or "").split("/")[-1], "h": p.get("handle"),
                "t": p.get("title"), "st": p.get("status"), "m": p.get("vendor"), "sku": v.get("sku"),
                "ean": v.get("barcode"), "prix": v.get("price"), "q": v.get("inventoryQuantity"),
                "dispo": v.get("availableForSale"),
                "c": ((v.get("inventoryItem") or {}).get("unitCost") or {}).get("amount")})
d = tempfile.mkdtemp()
pub, cle, data = (os.path.join(d, x) for x in ("pub.pem", "cle.bin", "data.bin"))
open(pub, "w").write(os.environ["CLE_PUBLIQUE"].replace("\\n", "\n"))
open(cle, "wb").write(os.urandom(32))
open(data + ".gz", "wb").write(gzip.compress(json.dumps(out).encode()))
subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", data + ".gz", "-out", data, "-pass", "file:" + cle], check=True)
ck = subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", pub, "-in", cle], check=True, capture_output=True).stdout
os.remove(data + ".gz")
print("VARIANTES %d" % len(out))
print("CLE " + base64.b64encode(ck).decode())
b64 = base64.b64encode(open(data, "rb").read()).decode()
for i in range(0, len(b64), 20000):
    print("DATA%04d %s" % (i // 20000, b64[i:i + 20000]))
