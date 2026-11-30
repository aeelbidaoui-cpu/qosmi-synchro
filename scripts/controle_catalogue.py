#!/usr/bin/env python3
"""Contrôle complet du catalogue, en LECTURE SEULE : listes des grossistes ↔ fiches du site.
30/11/2026 (Amine : « va vérifier tout ça pour tout le site, tu dois vérifier à base du EAN et le nom, faire le
rapprochement et puis des contrôles comme le volume ») — après Radical Rose / Bois d'Ébène / Cologne Cédrat affichés
« épuisé » alors que le grossiste en avait (nom écrit deux fois → fiche à part restée masquée).

Contrôles :
  1. EN STOCK CHEZ LE GROSSISTE MAIS PAS EN VENTE : format absent du site, fiche masquée (brouillon/archivée) alors que la
     marque est dans la sélection, ou stock 0 sur le site.
  2. EAN : l'EAN du format sur le site ≠ l'EAN du grossiste pour le même code ; même EAN sur plusieurs fiches.
  3. NOM : même parfum (nom + type, sans le genre) sur plusieurs fiches ; nom écrit deux fois ; marque du site ≠ marque
     du grossiste pour le même EAN.
  4. VOLUME : contenance du format sur le site ≠ contenance du grossiste ; contenance du titre ≠ celle du format.
  5. STOCK CACHÉ : fiche en ligne entièrement « épuisée » alors qu'une autre fiche (même EAN ou même nom) a du stock.
Sortie : nombres en clair ; le détail (noms, EAN, stocks) est CHIFFRÉ (dépôt public), clé CLE_PUBLIQUE.
"""
import base64, collections, gzip, json, os, re, subprocess, sys, tempfile, time, urllib.request
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import site_soleluna as sl  # noqa: E402
import site_variantes as sv  # noqa: E402
import site_synchro as ss  # noqa: E402
from shopify_api import Shopify  # noqa: E402

Q = """{ products(query: "status:active OR status:draft OR status:archived") { edges { node { id handle title vendor productType
  status tags featuredMedia { status } variants { edges { node { id sku barcode inventoryQuantity selectedOptions { name value } } } } } } } }"""


def ean_n(e):
    return re.sub(r"\D", "", str(e or "")).lstrip("0")


def ml(t):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*ml\b", str(t or ""), re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def double(t):
    return bool(re.search(r"^((?:\S+ )+\S+) \1(?: — |$)", t or ""))


def boutique(s):
    op = s.gql("""mutation($q: String!) { bulkOperationRunQuery(query: $q) { bulkOperation { id } userErrors { message } } }""",
               {"q": Q})["bulkOperationRunQuery"]["bulkOperation"]["id"]
    while True:
        b = s.gql("query($id: ID!) { bulkOperation(id: $id) { status url } }", {"id": op})["bulkOperation"]
        if b["status"] in ("COMPLETED", "FAILED", "CANCELED", "EXPIRED"):
            break
        time.sleep(5)
    prods, vars_ = {}, []
    for l in urllib.request.urlopen(b["url"]).read().decode().splitlines() if b.get("url") else []:
        x = json.loads(l)
        if "__parentId" in x:
            x["pid"] = x.pop("__parentId")
            x["format"] = {o["name"]: o["value"] for o in x.get("selectedOptions") or []}.get("Format") or ""
            vars_.append(x)
        else:
            x["variantes"] = []
            prods[x["id"]] = x
    for v in vars_:
        if v["pid"] in prods:
            prods[v["pid"]]["variantes"].append(v)
    return prods


def main():
    if os.environ.get("SOLELUNA_EMAIL"):
        ss.listes_serveur()
    produits = sv.preparer(exemples=False)
    sel = ss.selection()
    lignes_brutes = sl.lire_source(sl.SOURCE)
    s = Shopify()
    prods = boutique(s)
    par_sku, par_ean = {}, collections.defaultdict(list)
    for p in prods.values():
        for v in p["variantes"]:
            # même code sur une vieille fiche archivée et sur la fiche actuelle : on garde la fiche non archivée
            if v.get("sku") and (v["sku"] not in par_sku or par_sku[v["sku"]][0]["status"] == "ARCHIVED"):
                par_sku[v["sku"]] = (p, v)
            if ean_n(v.get("barcode")):
                par_ean[ean_n(v["barcode"])].append((p, v))
    R = collections.defaultdict(list)  # rubrique -> lignes

    # 1. en stock chez le grossiste mais pas en vente / 2. EAN / 4. volume (par code du format)
    for p in produits:
        vis = ss.visible(p, sel)
        for v in p["variantes"]:
            stock = int(sl.nombre(v.get("stock") or 0))
            x = par_sku.get(v["sku"])
            nom = "%s %s — %s" % (p["marque"], p["titre_fr"], v["format_fr"])
            if x is None:
                if stock > 0 and vis:
                    autres = [q["title"] + " [" + q["status"] + "]" for q, _ in par_ean.get(ean_n(v.get("ean")), [])]
                    R["1a. en stock chez le grossiste, format absent du site"].append(
                        "%s · EAN %s · stock %d%s" % (nom, v.get("ean"), stock, (" · même EAN sur : " + "; ".join(autres)) if autres else ""))
                continue
            fp, fv = x
            if stock > 0 and vis and fp["status"] != "ACTIVE":
                R["1b. en stock chez le grossiste, fiche masquée (%s)" % fp["status"]].append(
                    "%s · fiche « %s » /%s · stock %d · photo %s" % (nom, fp["title"], fp["handle"], stock,
                                                                   (fp.get("featuredMedia") or {}).get("status") or "AUCUNE"))
            if stock > 0 and fp["status"] == "ACTIVE" and int(fv.get("inventoryQuantity") or 0) <= 0:
                R["1c. en stock chez le grossiste, stock 0 sur le site"].append("%s · stock grossiste %d" % (nom, stock))
            if ean_n(v.get("ean")) and ean_n(fv.get("barcode")) != ean_n(v.get("ean")):
                R["2a. EAN différent entre le grossiste et le site (même code)"].append(
                    "%s · grossiste %s · site %s" % (nom, v.get("ean"), fv.get("barcode") or "vide"))
            a, b = ml(v["format_fr"]), ml(fv["format"])
            if a and b and abs(a - b) > 0.01:
                R["4a. contenance différente grossiste / site"].append("%s · grossiste %g ml · site « %s »" % (nom, a, fv["format"]))

    # lignes brutes du grossiste avec stock dont l'EAN n'est nulle part sur le site (y compris celles écartées par la préparation)
    eans_prep = {ean_n(v.get("ean")) for p in produits for v in p["variantes"]}
    for l in lignes_brutes:
        e, stock = ean_n(l.get("EAN")), int(sl.nombre(l.get("STOCK") or 0))
        if stock > 0 and e and e not in par_ean and e not in eans_prep:
            R["1d. ligne du grossiste en stock écartée avant le site (info)"].append(
                "%s %s %s %s · EAN %s · stock %d" % (l.get("BRAND"), l.get("TITLE"), l.get("TYPE"), l.get("VOLUME"), e, stock))
        if double(sl.propre(l.get("TITLE"))):
            R["3b. nom écrit deux fois chez le grossiste (corrigé à la préparation depuis le 30/11)"].append(
                "%s %s %s · EAN %s · stock %d" % (l.get("BRAND"), l.get("TITLE"), l.get("VOLUME"), e, stock))

    # 2b. même EAN sur plusieurs fiches (hors archivées)
    for e, lst in par_ean.items():
        fiches = {p["id"]: p for p, _ in lst if p["status"] != "ARCHIVED"}
        if len(fiches) > 1:
            R["2b. même EAN sur plusieurs fiches"].append(
                "EAN %s : " % e + " | ".join("%s [%s] stock %s" % (p["title"], p["status"], sum(int(v.get("inventoryQuantity") or 0)
                                            for v in p["variantes"] if ean_n(v.get("barcode")) == e)) for p in fiches.values()))
    # 3a. même parfum (nom + type) sur plusieurs fiches ; 3b nom doublé sur le site ; 3c marque
    par_cle = collections.defaultdict(list)
    for p in prods.values():
        if p["status"] == "ARCHIVED":
            continue
        titre = p["title"]
        if titre.lower().startswith((p.get("vendor") or "").lower() + " "):
            titre = titre[len(p["vendor"]) + 1:]
        if double(titre):
            R["3b. nom écrit deux fois sur le site"].append("%s [%s] /%s" % (p["title"], p["status"], p["handle"]))
        titre = re.sub(r"^((?:\S+ )+\S+) \1(?= — |$)", r"\1", titre)
        k = sv.cle_fiche({"titre_fr": titre})
        if k:
            par_cle[((p.get("vendor") or "").lower(),) + k].append(p)
    for k, lst in par_cle.items():
        if len(lst) > 1:
            R["3a. même parfum sur plusieurs fiches (nom + type)"].append(
                " | ".join("%s [%s] stock %d /%s" % (p["title"], p["status"], sum(int(v.get("inventoryQuantity") or 0)
                           for v in p["variantes"]), p["handle"]) for p in lst))
            actives = [p for p in lst if p["status"] == "ACTIVE"]
            if actives and all(sum(int(v.get("inventoryQuantity") or 0) for v in p["variantes"]) <= 0 for p in actives) \
                    and any(sum(int(v.get("inventoryQuantity") or 0) for v in p["variantes"]) > 0 for p in lst if p["status"] != "ACTIVE"):
                R["5. STOCK CACHÉ : fiche en ligne épuisée, autre fiche masquée avec stock"].append(
                    " | ".join("%s [%s]" % (p["title"], p["status"]) for p in lst))
    marque_grossiste = {ean_n(l.get("EAN")): sl.nom_marque(l.get("BRAND")) for l in lignes_brutes if ean_n(l.get("EAN"))}
    for e, lst in par_ean.items():
        mg = marque_grossiste.get(e)
        for p, v in lst:
            if mg and p["status"] == "ACTIVE" and sv._cle_titre(mg) != sv._cle_titre(p.get("vendor") or ""):
                R["3c. marque du site ≠ marque du grossiste (même EAN)"].append("%s · site « %s » · grossiste « %s »" % (p["title"], p.get("vendor"), mg))
    # 4b. contenance du titre ≠ contenance du format (fiches à un seul format)
    for p in prods.values():
        if p["status"] != "ACTIVE":
            continue
        a = ml(p["title"].split(" — ")[-1]) if " — " in p["title"] else None
        for v in p["variantes"]:
            b = ml(v["format"])
            if a and b and abs(a - b) > 0.01 and len(p["variantes"]) == 1:
                R["4b. contenance du titre ≠ contenance du format"].append("%s · format « %s »" % (p["title"], v["format"]))

    print("CONTRÔLE DU CATALOGUE — %d parfums chez les grossistes, %d fiches sur le site" % (len(produits), len(prods)))
    for k in sorted(R):
        print("  %-90s %d" % (k, len(R[k])))
    texte = "\n".join("\n## %s (%d)\n" % (k, len(R[k])) + "\n".join("- " + x for x in sorted(R[k])) for k in sorted(R))
    if not os.environ.get("CLE_PUBLIQUE"):
        print("(CLE_PUBLIQUE absente : détail non affiché)")
        return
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
