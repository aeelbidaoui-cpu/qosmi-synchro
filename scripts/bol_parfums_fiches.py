#!/usr/bin/env python3
"""Fiches bol des parfums que personne ne vend encore chez bol (09/12/2026, demande d'Amine : créer les fiches qui manquent).

Cibles : nos offres invisibles « 4004 You are the first to sell this item on bol.com. Please add a product category »
(rapports/bol_invisibles.json, écrit par bol_publier.py), hors Rituals (scripts/bol_rituals_fiches.py s'en occupe).

Pour chaque EAN, on envoie à bol (POST /retailer/content/products) une fiche complète :
- catégorie : Eau de parfum / Eau de toilette d'après le nom, sinon recommandation de bol ;
- nom, marque, contenance, genre ((L) femme, (M) homme, (U) mixte dans le nom du grossiste) ;
- description en néerlandais, factuelle (pas de « dupe », pas de « testé », pas d'allégation santé) ;
- fabricant (personne responsable UE) : config/bol_fabricants.json par marque — jamais un grossiste ;
- ingrédients : seulement s'ils sont connus (config/bol_contenu.json), sinon rien ;
- photo : photo autorisée recadrée (bol_contenu.photos_autorisees).
Rien n'est inventé : un champ sans valeur sûre est laissé vide. --essai : affiche sans rien envoyer.
Aucun prix d'achat n'est écrit dans le journal."""
import collections, json, os, re, sys, time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)
RAPPORTS = os.path.join(RACINE, "rapports")
BASE = os.path.join(RACINE, "base")
MODELE = "https://productdatamodel.s-bol.com/v10/datamodel_v10_nl.json"
PREFIXE_RITUALS = "8719134"
TYPES = [  # (motif dans le nom, libellé NL, catégorie bol)
    (r"\bextrait\b|\bextrait de parfum\b", "Extrait de Parfum", "30003826"),
    (r"\bedp\b|eau de parfum", "Eau de Parfum", "30003826"),
    (r"\bparfum\b|\bperfume\b|\bpure perfume\b", "Parfum", "30003826"),
    (r"\bedt\b|eau de toilette", "Eau de Toilette", "30003827"),
    (r"\bedc\b|eau de cologne|\bcologne\b", "Eau de Cologne", "30003827"),
]
GENRES = {"L": ("Vrouwen", "dames"), "W": ("Vrouwen", "dames"), "M": ("Mannen", "heren"), "U": ("Unisex", "iedereen")}


def v(x):
    return [{"value": x}]


def contenance(nom):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*ml\b", nom or "", re.I)
    return {"value": m.group(1).replace(",", "."), "unitId": "unece.unit.MLT"} if m else None


def analyser(nom, marque):
    """Nom du grossiste (« Marque Nom (U) EDP 100ml ») → éléments de la fiche bol."""
    n = " ".join((nom or "").split())
    g = re.search(r"\((L|M|U|W)\)", n)
    genre = GENRES.get(g.group(1)) if g else None
    typ = next(((lib, cat) for motif, lib, cat in TYPES if re.search(motif, n, re.I)), (None, None))
    cap = contenance(n)
    if re.search(r"\b(tester|testeur|sample|vial|set|coffret|gift|miniature|mini)\b", n, re.I):
        return None  # testeurs, échantillons et coffrets : pas de création automatique (contenu non sûr)
    propre = re.sub(r"\((L|M|U|W)\)", " ", n)
    propre = re.sub(r"\b(edp|edt|edc|eau de parfum|eau de toilette|eau de cologne|extrait de parfum|extrait|parfum)\b", " ", propre, flags=re.I)
    propre = re.sub(r"\d+(?:[.,]\d+)?\s*ml\b", " ", propre, flags=re.I)
    propre = " ".join(propre.split()).strip(" -")
    if marque and not propre.lower().startswith(marque.lower()):
        propre = "%s %s" % (marque, propre)
    titre = " ".join(x for x in (propre, typ[0], ("%s ml" % cap["value"]) if cap else "") if x)
    return {"titre": titre[:250], "type": typ[0], "cat": typ[1], "genre": genre, "cap": cap, "parfum": propre}


def description(a, marque):
    morceaux = ["%s is een %s" % (a["parfum"], (a["type"] or "geur").lower() if a["type"] != "Eau de Parfum" else "eau de parfum")]
    if a["genre"]:
        morceaux[0] += " voor %s" % a["genre"][1]
    if a["cap"]:
        morceaux[0] += ", in een flacon van %s ml" % a["cap"]["value"]
    morceaux[0] += "."
    if marque:
        morceaux.append("Een origineel product van %s, nieuw en in de originele verpakking." % marque)
    return " ".join(morceaux)


def main():
    essai = "--essai" in sys.argv
    inv = json.load(open(os.path.join(RAPPORTS, "bol_invisibles.json"), encoding="utf-8"))
    cibles = sorted({str(e).zfill(13) for cle, eans in inv.items() if cle.startswith("4004") and "first to sell" in cle
                     for e in eans if not str(e).zfill(13).startswith(PREFIXE_RITUALS)})
    dec = json.load(open(os.path.join(BASE, "bol_decisions.json"), encoding="utf-8")).get("decisions") or {}
    dec = {k.lstrip("0"): x for k, x in dec.items()}
    from bol_contenu import photos_autorisees, fabricant_pour, attributs
    photos = photos_autorisees()
    fab = (json.load(open(os.path.join(RACINE, "config", "bol_fabricants.json"), encoding="utf-8")).get("marques") or {})
    inci = {str(f.get("ean") or "").lstrip("0"): f for f in (json.load(open(os.path.join(RACINE, "config", "bol_contenu.json"),
                                                                              encoding="utf-8")).get("fiches") or [])}
    print("Parfums « first to sell » hors Rituals : %d" % len(cibles), flush=True)
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(MODELE, headers={"User-Agent": "Qosmi-catalogue/1.0"}), timeout=300) as r:
        modele = json.loads(r.read().decode("utf-8"))
    chunks = {c["id"]: c for c in modele.get("chunks", [])}
    lovs = {l["id"]: l.get("values") or [] for l in modele.get("lovs", [])}
    from bol_api import Bol
    bol = None if essai else Bol()
    stats, refus, envois = collections.Counter(), collections.Counter(), {}
    exemples = collections.defaultdict(list)
    for e in cibles:
        d = dec.get(e.lstrip("0")) or {}
        nom, marque = d.get("nom") or "", d.get("marque") or ""
        a = analyser(nom, marque) if nom else None
        if not a:
            stats["nom inconnu, testeur, coffret ou échantillon"] += 1
            exemples["sautés"].append(nom or "(sans nom) " + e)
            continue
        if not a["cat"]:
            stats["type de parfum non reconnu"] += 1
            exemples["type"].append(nom)
            continue
        f = fabricant_pour(marque, nom, fab)
        fa = [x for x in attributs(dict(f, inci=None)) if x["id"].startswith("Manufacturer")] if f else []
        if len(fa) < 3:
            stats["fabricant inconnu (obligatoire chez bol)"] += 1
            continue
        ch = chunks.get(a["cat"]) or {}
        ids = {x["id"] for x in ch.get("attributes", [])}
        attrs = [{"id": "EAN", "values": v(e)}, {"id": "GPC Code", "values": v(a["cat"])},
                 {"id": "Product Classification", "values": v(ch.get("name") or a["cat"])},
                 {"id": "Name", "values": v(a["titre"])}, {"id": "Internal Reference", "values": v("QOSMI")}] + fa
        if "Brand" in ids and marque:
            attrs.append({"id": "Brand", "values": v(marque)})
        if "Capacity" in ids and a["cap"]:
            attrs.append({"id": "Capacity", "values": [a["cap"]]})
        if "Description" in ids:
            attrs.append({"id": "Description", "values": v(description(a, marque))})
        if "Gender" in ids and a["genre"] and a["genre"][0] in lovs.get("Gender@%s" % a["cat"], []):
            attrs.append({"id": "Gender", "values": v(a["genre"][0])})
        if "Language Packaging" in ids:
            attrs.append({"id": "Language Packaging", "values": v("Universeel")})
        fi = inci.get(e.lstrip("0"))
        ing = [x for x in attributs(dict(fi, fabricant_nom=None)) if x["id"] == "Ingredients"] if fi else []
        if ing and "Ingredients" in ids:
            attrs += ing
            stats["avec ingrédients"] += 1
        corps = {"language": "nl", "attributes": attrs}
        if photos.get(e.lstrip("0")):
            corps["assets"] = [{"url": photos[e.lstrip("0")], "labels": ["FRONT"]}]
            stats["avec photo"] += 1
        stats["catégorie %s" % (ch.get("name") or a["cat"])] += 1
        if essai:
            stats["à envoyer"] += 1
            if stats["à envoyer"] <= 10:
                print("  essai %s · %s · %s" % (e, a["titre"], ", ".join(x["id"] for x in attrs)), flush=True)
            continue
        try:
            r = bol.appel("POST", "/retailer/content/products", corps=corps)
            envois[e] = {"processStatusId": (r or {}).get("processStatusId"), "attributs": [x["id"] for x in attrs]}
            stats["envoyées"] += 1
        except RuntimeError as ex:
            refus[str(ex)[:160]] += 1
            stats["refusées"] += 1
        time.sleep(1)
    if envois:
        ech = [x for x in envois.values() if x.get("processStatusId")][:15]
        st = collections.Counter((bol.statut(x["processStatusId"], tours=20) or {}).get("status") for x in ech)
        print("Traitement bol (échantillon de %d) : %s" % (len(ech), dict(st)), flush=True)
        os.makedirs(RAPPORTS, exist_ok=True)
        json.dump(envois, open(os.path.join(RAPPORTS, "bol_parfums_fiches.json"), "w", encoding="utf-8"), ensure_ascii=False)
    for k, n in sorted(stats.items(), key=lambda kv: -kv[1]):
        print("  %-45s %5d" % (k, n))
    for k, l in exemples.items():
        print("Exemples %s : %s" % (k, " | ".join(l[:25])), flush=True)
    for k, n in refus.most_common(8):
        print("  refus × %d : %s" % (n, k))


if __name__ == "__main__":
    main()
