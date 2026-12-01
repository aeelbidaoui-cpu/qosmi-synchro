#!/usr/bin/env python3
"""Produits du 4e grossiste à mettre sur bol (demande d'Amine du 01/12/2026 : « va voir les produits que je peux mettre
sur bol ou même ceux où il n'y a pas de fiche, avec les mêmes règles que les deux autres grossistes »).

  --opportunites [--max N] : lit le flux du 4e grossiste (secret G4_URL), relève sur bol les EAN jamais relevés
      (ou relevés il y a plus de 7 jours), puis applique la règle bol habituelle (bol_regle.decider) avec le coût de ce
      grossiste, pour deux hypothèses de port d'achat :
        - « groupé » : g4_envoi_fournisseur_eur (config/bol.json, défaut 6,65 € = colis UPS 5 kg à 19,90 € pour 3 pièces) ;
        - « seul »   : g4_envoi_seul_eur (défaut 19,90 € = la pièce commandée seule).
      Les produits sans fiche bol sont chiffrés comme « seul vendeur » (10 € net) : il faudrait créer la fiche (contenu + photo).
      → rapports/g4_opportunites.csv (chiffré par le workflow) + comptes dans le journal. AUCUNE publication.

Tous les produits en stock, comme pour le 2e grossiste (coffrets et soins compris), sauf testeurs, échantillons,
cadeaux promo, EAN exclus ou interdits, et les parfums « équivalents » (marque exclue). Le journal n'affiche que des nombres."""
import collections
import csv
import os
import re
import sys
import time
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bol_analyse as ba  # noqa: E402
import bol_regle as regle  # noqa: E402

VENDABLES = (regle.OUI_SEUL, regle.OUI_GAGNABLE, regle.OUI_PLUS_CHER, regle.OUI_A_NOUS)
RAP = os.path.join(ba.RACINE, "rapports")
NOMS_SOURCES = {None: "fournisseur 1", 1: "fournisseur 1", 2: "fournisseur 2", 3: "Rituals", 4: "fournisseur 4",
                5: "3e grossiste", 6: "4e grossiste"}
MARQUES_EXCLUES = {"saphir"}


def flux():
    url = os.environ.get("G4_URL", "").strip()
    if not url:
        raise SystemExit("secret G4_URL absent")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=180) as r:
        texte = r.read().decode("utf-8-sig", "replace")
    return list(csv.DictReader(texte.splitlines(), delimiter=";"))


def refs_g4(cfg, lignes, envoi):
    sel = ba.lire_json(os.path.join(ba.RACINE, "config", "selection.json"), {})
    interdits = {e.lstrip("0") for e in sel.get("ean_interdits") or []} | {e.lstrip("0") for e in cfg.get("ean_exclus") or []}
    refs = {}
    for l in lignes:
        e = re.sub(r"\D", "", l.get("Código EAN") or "").lstrip("0")
        nom = re.sub(r"\s+", " ", l.get("Descripción") or "").strip()
        marque = (l.get("Marca") or "").strip()
        achat, stock = ba.nombre(l.get("Precio")), int(ba.nombre(l.get("Stock")))
        if len(e) < 8 or e in interdits or achat <= 0 or stock <= 0 or marque.lower() in MARQUES_EXCLUES \
                or ba.EXCLUS_BOL_G2.search(nom) or re.search(r"\btester\b|\bout\.", nom, re.I):
            continue
        e13 = e.zfill(13)
        if e13 in refs and refs[e13]["achat"] <= achat:
            continue
        refs[e13] = {"ean": e13, "achat": achat, "stock": stock, "testeur": False, "abime": False, "nom": nom,
                     "marque": marque, "categorie": (l.get("Categoría") or "").strip(), "source": 6,
                     "reglages": {"envoi_fournisseur_eur": envoi}}
    return refs


def opportunites():
    cfg = ba.lire_json(ba.CFG, {})
    groupe = float(cfg.get("g4_envoi_fournisseur_eur", 6.65))
    seul = float(cfg.get("g4_envoi_seul_eur", 19.90))
    actuels = ba.references()  # sources déjà sur bol (fournisseur 1, 2e grossiste, Rituals, fournisseur 4, 3e grossiste)
    nouveaux = refs_g4(cfg, flux(), groupe)
    marche = ba.lire_json(ba.MARCHE, {})
    vieux = time.time() - 7 * 86400
    a_relever = {e: r for e, r in nouveaux.items() if e not in marche or marche[e].get("t", 0) < vieux}
    maxi = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else None
    print("4e grossiste : %d références vendables (en stock, hors testeurs/échantillons) ; %d à relever sur bol"
          % (len(nouveaux), len(a_relever)), flush=True)
    if a_relever:
        ba.releve(cfg, a_relever, marche, maxi)
        marche = ba.lire_json(ba.MARCHE, {})
    stats, lignes = collections.Counter(), []
    moi = str(cfg.get("mon_retailer_id") or "")
    for e, ref in nouveaux.items():
        m = marche.get(e)
        if not m:
            stats["pas encore relevé sur bol"] += 1
            continue
        mm = {"existe": m["existe"], "offres": m["offres"], "bornes": m["bornes"],
              "comm": tuple(m["comm"]) if m.get("comm") else None, "ecart": m.get("ecart", 0)}
        sans_fiche = not m["existe"]
        if sans_fiche:  # pas de fiche bol : chiffré comme seul vendeur (commission parfum habituelle), fiche à créer
            mm = {"existe": True, "offres": [], "bornes": {}, "comm": (1.15, 0.13)}
        d = regle.decider(ref, mm, cfg)
        d1 = regle.decider(dict(ref, reglages={"envoi_fournisseur_eur": seul}), mm, cfg)
        if d["decision"] not in VENDABLES:
            stats["non · " + d["decision"]] += 1
            continue
        actu = actuels.get(e)
        da = regle.decider(actu, {"existe": m["existe"], "offres": m["offres"], "bornes": m["bornes"],
                                  "comm": tuple(m["comm"]) if m.get("comm") else None, "ecart": m.get("ecart", 0)}, cfg) \
            if actu and actu.get("stock", 0) > 0 else {"decision": "aucune source en stock", "net": None}
        if sans_fiche:
            etat = "pas de fiche bol (à créer)"
        elif da["decision"] not in VENDABLES:
            etat = "nouveau sur bol"
        elif (d.get("net") or 0) > (da.get("net") or 0) + 1:
            etat = "mieux que la source actuelle"
        else:
            etat = "source actuelle meilleure"
        stats["%s · %s" % (etat, d["decision"])] += 1
        kb = [o["prix"] for o in m["offres"] if o.get("koopblok") and str(o.get("retailer")) != moi]
        autres = {o.get("retailer") for o in m["offres"] if str(o.get("retailer")) != moi}
        lignes.append({"ean": e, "etat": etat, "decision": d["decision"], "categorie": ref["categorie"],
                       "marque": ref["marque"], "nom": ref["nom"], "achat_ht": ref["achat"], "stock_grossiste": ref["stock"],
                       "prix_bol_vise": d["prix"], "plancher": d["plancher"], "net_groupe": d["net"],
                       "net_si_commande_seule": d1["net"] if d1["decision"] in VENDABLES else "",
                       "decision_si_commande_seule": d1["decision"],
                       "koopblok_bol": min(kb) if kb else "", "vendeurs_concurrents": len(autres),
                       "etoiles": d.get("etoiles") or "",
                       "source_actuelle": NOMS_SOURCES.get((actu or {}).get("source"), "") if actu else "",
                       "decision_source_actuelle": da["decision"], "net_source_actuelle": da.get("net")})
    ordre = {"nouveau sur bol": 0, "mieux que la source actuelle": 1, "pas de fiche bol (à créer)": 2, "source actuelle meilleure": 3}
    lignes.sort(key=lambda r: (ordre[r["etat"]], -(r["net_groupe"] or 0)))
    os.makedirs(RAP, exist_ok=True)
    with open(os.path.join(RAP, "g4_opportunites.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()) if lignes else ["ean"], delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    for k, n in stats.most_common():
        print("  %5d × %s" % (n, k))
    for etat in ordre:
        nets = [r["net_groupe"] for r in lignes if r["etat"] == etat and r["net_groupe"]]
        if nets:
            seuls = sum(1 for r in lignes if r["etat"] == etat and r["net_si_commande_seule"] != "")
            print("%s : %d produits, gain net moyen %.2f € (dont %d encore vendables si la pièce est commandée seule)"
                  % (etat, len(nets), sum(nets) / len(nets), seuls))


if __name__ == "__main__":
    opportunites()
