#!/usr/bin/env python3
"""Toutes les marques de parfum disponibles chez les deux grossistes (G1, G2), avec la colonne « selection » (1 = dans
config/selection.json → marques) : sert à mettre à jour la page « Marques de parfum » où Amine coche sa sélection. 01/12/2026, Amine : « donne la liste où je choisis la sélection » (Byredo absent du site
parce que hors sélection). Lecture seule.
Pour chaque marque : formats en stock chez G1 et chez G2, prix d'achat médian, nombre de formats ≥ 50 € d'achat.
Sortie CHIFFRÉE (clé CLE_PUBLIQUE) : prix d'achat et grossistes ne vont jamais en clair dans le journal."""
import base64, collections, csv, gzip, json, os, re, statistics, subprocess, sys, tempfile
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import site_soleluna as sl  # noqa: E402
import site_variantes as sv  # noqa: E402
import site_synchro as ss  # noqa: E402

PARFUM = re.compile(r"\b(edp|edt|edc|parfum|toilette|cologne|extrait|perfume|fragrance)\b", re.I)
EXCLUS = re.compile(r"\b(deo|deodorant|body|lotion|gel|shower|hair|balm|cream|soap|candle|bougie)\b", re.I)


def norm(s):
    return sv._norm(s or "").strip()


def main():
    if os.environ.get("SOLELUNA_EMAIL"):
        ss.listes_serveur()
    sel = {norm(m) for m in json.load(open(os.path.join(os.path.dirname(sl.SITE), "selection.json"), encoding="utf-8"))["marques"]}
    stats = collections.defaultdict(lambda: {"nom": "", "g1": 0, "g2": 0, "prix": [], "g50": 0})
    marques_g1 = {}
    for l in sl.lire_source(sl.SOURCE):
        m = sl.nom_marque(l.get("BRAND"))
        k = norm(m)
        if not k:
            continue
        typ = (l.get("TYPE") or "") + " " + (l.get("TITLE") or "")
        if not PARFUM.search(typ) or EXCLUS.search(typ):
            continue
        st = int(sl.nombre(l.get("STOCK") or 0))
        if st <= 0:
            continue
        p = sl.nombre(l.get("PRICE"))
        d = stats[k]
        d["nom"] = d["nom"] or m
        d["g1"] += 1
        d["prix"].append(p)
        d["g50"] += p >= 50
        marques_g1[k] = m
    # G2 : la marque est le début du nom. D'abord ce que la synchro reconnaît (sv.marque_trista, alias compris : JPG, YSL…),
    # puis les marques connues de G1, puis des abréviations courantes, sinon le 1er mot.
    # « sync » = la synchro du site reconnaît déjà la marque (sinon le parfum ne peut pas venir sur le site même si coché).
    connues = sorted(set(marques_g1) | sel, key=len, reverse=True)
    sel_noms = json.load(open(os.path.join(os.path.dirname(sl.SITE), "selection.json"), encoding="utf-8"))["marques"]
    tous = sorted(set(sel_noms) | set(marques_g1.values()))
    abrev = {"hfc": "Haute Fragrance Company", "v&r": "Viktor & Rolf", "perris monte": "Perris Monte Carlo",
             "antonio banderas": "Banderas", "joop": "Joop!", "stephane humbert": "Stéphane Humbert Lucas 777",
             "shl": "Stéphane Humbert Lucas 777", "spirit of": "The Spirit of Dubai", "marc antoine": "Marc-Antoine Barrois",
             "maison margiela": "Maison Margiela Paris"}
    exemples = collections.defaultdict(list)
    chemin = sv.TRISTA
    if os.path.exists(chemin):
        for l in csv.DictReader(open(chemin, encoding="utf-8-sig", newline=""), delimiter=";"):
            nom = l.get("product") or ""
            if not PARFUM.search(nom) or EXCLUS.search(nom):
                continue
            st = int(sl.nombre(l.get("stock") or 0))
            if st <= 0:
                continue
            n = norm(nom)
            m_sync = sv.marque_trista(nom, tous)[0]
            if m_sync:
                k, nom_m = norm(m_sync), m_sync
            else:
                a = next((a for a in sorted(abrev, key=len, reverse=True) if n.startswith(a + " ")), None)
                if a:
                    k, nom_m = norm(abrev[a]), abrev[a]
                else:
                    k = next((c for c in connues if n.startswith(c + " ")), None) or n.split()[0]
                    nom_m = marques_g1.get(k) or nom.split()[0]
                if len(exemples[k]) < 3:
                    exemples[k].append(nom[:60])
            p = sl.nombre(l.get("price"))
            d = stats[k]
            d["nom"] = d["nom"] or nom_m
            d["g2"] += 1
            d["prix"].append(p)
            d["g50"] += p >= 50
            d.setdefault("g2_sync", 0)
            d["g2_sync"] += bool(m_sync)
    rows = sorted(stats.items(), key=lambda kv: -(kv[1]["g1"] + kv[1]["g2"]))
    lignes = ["marque;selection;formats_G1;formats_G2;formats_G2_reconnus;achat_median;formats_achat_50_plus;exemples_G2_non_reconnus"]
    for k, d in rows:
        lignes.append("%s;%d;%d;%d;%d;%.2f;%d;%s" % (d["nom"], k in sel, d["g1"], d["g2"], d.get("g2_sync", 0),
                      statistics.median(d["prix"]) if d["prix"] else 0, d["g50"], " | ".join(exemples.get(k, [])).replace(";", ",")))
    hors = [d for k, d in rows if k not in sel]
    print("Marques avec du stock : %d (dans la sélection : %d, hors sélection : %d, formats hors sélection : %d)"
          % (len(rows), len(rows) - len(hors), len(hors), sum(d["g1"] + d["g2"] for d in hors)))
    texte = "\n".join(lignes)
    d = tempfile.mkdtemp()
    pub, cle, data = (os.path.join(d, x) for x in ("pub.pem", "cle.bin", "data.bin"))
    open(pub, "w").write(os.environ["CLE_PUBLIQUE"].replace("\\n", "\n"))
    open(cle, "wb").write(os.urandom(32))
    open(data + ".gz", "wb").write(gzip.compress(texte.encode()))
    subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-in", data + ".gz", "-out", data, "-pass", "file:" + cle], check=True)
    ck = subprocess.run(["openssl", "pkeyutl", "-encrypt", "-pubin", "-inkey", pub, "-in", cle], check=True, capture_output=True).stdout
    print("CLE " + base64.b64encode(ck).decode())
    b64 = base64.b64encode(open(data, "rb").read()).decode()
    for i in range(0, len(b64), 20000):
        print("DATA%04d %s" % (i // 20000, b64[i:i + 20000]))


if __name__ == "__main__":
    main()
