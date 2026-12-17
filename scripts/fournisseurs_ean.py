#!/usr/bin/env python3
"""Prix et stock d'EAN chez nos grossistes branchés sur le serveur (SoleLuna, liste « bons plans », Wholesale-Fragrances).
27/11/2026 (Amine : « chez qui c'est le moins cher »). Sortie CHIFFRÉE : le dépôt est public, aucun prix d'achat ni nom
de fournisseur ne doit apparaître en clair dans les journaux. Variables : EANS, CLE_PUBLIQUE (PEM RSA)."""
import base64, json, os, re, subprocess, sys, tempfile, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_synchro as ss
import site_soleluna as sl
import site_variantes as sv

_brut = (os.environ.get("EANS") or "").strip()
if _brut == "deloox":  # 17/12/2026 : tous les EAN du relevé Deloox (config/deloox.json), trop nombreux pour le champ du workflow
    _racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _brut = " ".join(json.load(open(os.path.join(_racine, "config", "deloox.json"), encoding="utf-8"))["par_ean"])
eans = [e.strip().lstrip("0") for e in _brut.replace(",", " ").split() if e.strip()]
res, notes = {e: [] for e in eans}, []

def chercher(nom, octets):
    txt = octets.decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n")
    lignes = txt.split("\n")
    entete = lignes[0] if lignes else ""
    for l in lignes[1:]:
        for e in {m.lstrip("0") for m in re.findall(r"\d{8,14}", l)}:
            if e in res:
                res[e].append({"source": nom, "entete": entete[:400], "ligne": l[:600]})

try:
    ss.listes_serveur()
    chercher("SoleLuna", open(sl.SOURCE, "rb").read())
except Exception as ex:
    notes.append("SoleLuna : %s" % ex)
if os.path.exists(sv.TRISTA):
    chercher("Bons plans (2e grossiste)", open(sv.TRISTA, "rb").read())
else:
    notes.append("liste bons plans absente")
url = os.environ.get("WF_URL", "").strip()
if url:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ss.AGENT}), timeout=180) as r:
            chercher("Wholesale-Fragrances", r.read())
    except Exception as ex:
        notes.append("WF : %s" % ex)

# 17/12/2026 : 4e grossiste (Naypes, secret G4_URL)
url4 = os.environ.get("G4_URL", "").strip()
if url4:
    try:
        with urllib.request.urlopen(urllib.request.Request(url4, headers={"User-Agent": ss.AGENT}), timeout=180) as r:
            chercher("Naypes (4e grossiste)", r.read())
    except Exception as ex:
        notes.append("Naypes : %s" % ex)

# 29/11/2026 : 3e grossiste sans minimum (secrets G3_*), catalogue complet à chaque recherche
if os.environ.get("G3_EMAIL"):
    try:
        import grossiste_g3 as g3
        for x in g3.catalogue():
            e = x["ean"].lstrip("0")
            if e in res:
                res[e].append({"source": "3e grossiste (sans minimum)", "ligne": json.dumps(x, ensure_ascii=False)[:600]})
    except Exception as ex:
        notes.append("3e grossiste : %s" % ex)

# 27/11/2026 : catalogue Rituals en cache (prix public belge TTC, relu par bol.yml)
rc = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "base", "rituals_catalogue.json")
if os.path.exists(rc):
    for k, v in (json.load(open(rc, encoding="utf-8")).get("produits") or {}).items():
        if k.lstrip("0") in res:
            res[k.lstrip("0")].append({"source": "Rituals (prix public TTC)", "ligne": json.dumps(v, ensure_ascii=False)[:600]})
else:
    notes.append("catalogue Rituals absent du cache")

d = tempfile.mkdtemp()
pub, cle, data = (os.path.join(d, x) for x in ("pub.pem", "cle.bin", "data.bin"))
open(pub, "w").write(os.environ["CLE_PUBLIQUE"].replace("\\n", "\n"))
open(cle, "wb").write(os.urandom(32))
open(data + ".json", "w").write(json.dumps({"res": res, "notes": notes}))
subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", data + ".json", "-out", data, "-pass", "file:" + cle], check=True)
ck = subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", pub, "-in", cle], check=True, capture_output=True).stdout
os.remove(data + ".json")
print("EANS %d · trouvés %d" % (len(eans), sum(1 for v in res.values() if v)))
print("CLE " + base64.b64encode(ck).decode())
# 01/12/2026 : une très longue ligne disparaît du journal GitHub → DATA en morceaux (base64 -d accepte la concaténation)
b64 = base64.b64encode(open(data, "rb").read()).decode()
for i in range(0, len(b64), 8000):
    print("DATA " + b64[i:i + 8000])
