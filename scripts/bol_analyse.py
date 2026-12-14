#!/usr/bin/env python3
"""Analyse bol.com : pour chaque référence du fournisseur, est-ce rentable de la vendre sur bol, et à quel prix ?

Lecture seule sur bol (rien n'est publié ici). Règle : scripts/bol_regle.py, paramètres : config/bol.json.

Par EAN (API officielle bol, Retailer API v10) :
  - bornes d'étoiles de prix (au-dessus de la borne 2, bol masque l'offre) ;
  - offres « neuf » aux Pays-Bas et en Belgique (qui a le koopblok, à quel prix) ;
  - commission bol au prix visé (requête groupée par 100).
Le relevé de chaque EAN est gardé (base/bol_marche.json) et refait quand il a plus de « rescan_heures » :
le premier passage complet prend plusieurs passages, chacun s'arrête après « duree_max_minutes ».

Sorties (internes, confidentielles : coûts et prix concurrents) :
  base/bol_marche.json      relevés bol par EAN
  base/bol_decisions.json   décision et prix par EAN (sert à la publication)
  rapports/bol_analyse.csv  le tableau complet ; rapports/bol_analyse.txt  le résumé

Usage : python3 scripts/bol_analyse.py [--max N] [--sans-releve]
"""
import csv, datetime as dt, json, os, re, sys, time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bol_regle as regle  # noqa: E402

RACINE = os.path.dirname(ICI)
BASE = os.path.join(RACINE, "base")
RAPPORTS = os.path.join(RACINE, "rapports")
CFG = os.path.join(RACINE, "config", "bol.json")
SOURCE = os.path.join(BASE, "soleluna_liste.csv")
MARCHE = os.path.join(BASE, "bol_marche.json")
DECISIONS = os.path.join(BASE, "bol_decisions.json")


def lire_json(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return defaut


def ecrire_json(chemin, d):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, chemin)


def nombre(v):
    try:
        return float(str(v or "").replace(",", ".").strip())
    except ValueError:
        return 0.0


def references():
    """Liste du fournisseur → {ean: ref}. Un EAN présent deux fois : on garde le moins cher en stock."""
    if not os.path.exists(SOURCE):
        import site_synchro
        site_synchro.listes_serveur()
    with open(SOURCE, encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.reader(f.read().replace("\r\n", "\n").replace("\r", "\n").splitlines(), delimiter=";"))
    tete = [h.strip().upper() for h in lignes[0]]
    refs = {}
    for l in lignes[1:]:
        r = dict(zip(tete, [c.strip() for c in l]))
        ean = re.sub(r"\D", "", r.get("EAN") or "")
        if len(ean) not in (8, 12, 13, 14):
            continue
        ean = ean.zfill(13) if len(ean) <= 13 else ean
        achat = nombre(r.get("PRICE"))
        if achat <= 0:
            continue
        ref = {"ean": ean, "achat": achat, "stock": int(nombre(r.get("STOCK"))),
               "testeur": (r.get("TESTER") or "").strip() == "1", "abime": (r.get("DAMAGED") or "").strip() == "1",
               "nom": " ".join(x for x in (r.get("BRAND"), r.get("TITLE"), r.get("TYPE"), r.get("VOLUME")) if x),
               "marque": r.get("BRAND") or ""}
        old = refs.get(ean)
        # 18/11/2026 : une version « boîte abîmée » ne remplace jamais la version normale du même EAN (sinon l'offre bol,
        # vendue « neuve », pouvait renvoyer vers une pièce abîmée). Elle n'est gardée que si c'est la seule.
        if old and ref["abime"] and not old["abime"]:
            continue
        if not old or (old["abime"] and not ref["abime"]) or \
                (ref["stock"] > 0 and (old["stock"] <= 0 or ref["achat"] < old["achat"])):
            refs[ean] = ref
    if lire_json(CFG, {}).get("grossiste_2", True):
        ajouter_grossiste_2(refs)
    if lire_json(CFG, {}).get("rituals"):
        ajouter_rituals(refs)
    if lire_json(CFG, {}).get("deloox"):
        ajouter_deloox(refs)
    if lire_json(CFG, {}).get("grossiste_3"):
        ajouter_grossiste_3(refs)
    pause_fetes(refs)
    ajouter_stock_propre(refs)
    if lire_json(CFG, {}).get("arret_total"):
        pause_fetes(refs)
    return refs


def ajouter_stock_propre(refs):
    """09/12/2026 (Amine) : pièces déjà achetées et rangées au dépôt, vendues sur bol avec un délai court (« besteld voor
    12 uur, morgen in huis »). config/bol.json → « stock_propre » {EAN: {stock, depuis, delai}}. Le coût reste celui du
    grossiste (pas de coût dans le dépôt public), sans part d'envoi d'achat (déjà payée). Non coupé par la pause des fêtes.
    Le stock restant est suivi par bol_publier (bol retire lui-même les pièces vendues)."""
    cfg = lire_json(CFG, {})
    sp = cfg.get("stock_propre") or {}
    # 09/12/2026 : un format peut disparaître de la liste du grossiste alors qu'on l'a au dépôt (Elie Saab 90 ml) →
    # la dernière référence connue est gardée dans base/bol_paliers.json (« _refs_propres », en cache, jamais dans le dépôt) ;
    # à défaut, un prix mis à la main (« prix_manuels ») suffit pour vendre la pièce.
    chemin = os.path.join(BASE, "bol_paliers.json")
    pal = lire_json(chemin, {}) or {}
    memo = pal.setdefault("_refs_propres", {})
    pm = cfg.get("prix_manuels") or {}
    for e, v in sp.items():
        if e.startswith("_"):
            continue
        e13 = e.lstrip("0").zfill(13)
        r = refs.get(e13)
        if r:
            memo[e13] = {k: r.get(k) for k in ("achat", "nom", "marque", "source", "testeur", "abime")}
        elif e13 in memo:
            r = refs[e13] = dict(memo[e13], ean=e13, stock=0)
            print("stock propre %s : plus chez les grossistes, dernière référence connue gardée" % e13, flush=True)
        elif pm.get(e13) or pm.get(e13.lstrip("0")):
            r = refs[e13] = {"ean": e13, "achat": 0.0, "stock": 0, "testeur": False, "abime": False,
                             "nom": v.get("nom") or "", "marque": v.get("marque") or "", "source": 1}
            print("stock propre %s : plus chez les grossistes, vendu au prix mis à la main" % e13, flush=True)
        else:
            print("stock propre %s : inconnu chez les grossistes (pas de coût), non mis en vente" % e13, flush=True)
            continue
        r["stock"] = int(v.get("stock", 0))
        r["propre"] = v.get("delai") or "24uurs-12"
        r["reglages"] = dict(r.get("reglages") or {}, envoi_fournisseur_eur=0.0)
    if sp:
        print("stock propre : %d référence(s)" % len([e for e in sp if not e.startswith("_")]), flush=True)
        try:
            os.makedirs(BASE, exist_ok=True)
            with open(chemin, "w", encoding="utf-8") as f:
                json.dump(pal, f, ensure_ascii=False)
        except OSError:
            pass


def pause_fetes(refs):
    """08/12/2026 (Amine) : pause des fêtes, aucune commande du 14/12/2026 au 03/01/2027 (grossistes en congé).
    config/bol.json → « pause_globale » [début, fin] (heure de Bruxelles, « AAAA-MM-JJ HH:MM ») : toutes les offres du robot
    passent à stock 0, sauf Rituals (source 3, acheté en magasin). Le passage de 19 h 41 la veille coupe déjà ; celui de
    19 h 41 le 03/01 remet en vente pour le 04/01."""
    cfg_p = lire_json(CFG, {})
    if cfg_p.get("arret_total"):  # 14/12/2026 (Amine : « met tout en pause et arrête tout ») : tout à stock 0, Rituals compris
        n = 0
        for r in refs.values():
            if r.get("stock", 0) > 0:
                r["stock"] = 0
                n += 1
        print("ARRÊT TOTAL : %d référence(s) mises à stock 0 (Rituals compris)" % n, flush=True)
        return
    p = cfg_p.get("pause_globale") or []
    if len(p) != 2:
        return
    from datetime import datetime
    from zoneinfo import ZoneInfo
    maint = datetime.now(ZoneInfo("Europe/Brussels")).strftime("%Y-%m-%d %H:%M")
    if not (p[0] <= maint < p[1]):
        return
    n = 0
    for r in refs.values():
        if r.get("source") != 3 and r.get("stock", 0) > 0:
            r["stock"] = 0
            n += 1
    print("pause des fêtes (%s → %s) : %d référence(s) mises à stock 0 (Rituals gardé)" % (p[0], p[1], n), flush=True)


def ajouter_grossiste_3(refs):
    """29/11/2026 (Amine : « on va commencer avec le 1 ») : 3e grossiste sans minimum, uniquement les EAN de config/bol.json
    « g3_eans » (les 61 produits qui restent rentables même commandés seuls). Coût = prix HT du catalogue (promo comprise)
    + « g3_envoi_fournisseur_eur » (19,80 € : manutention 9,90 € sous 500 € + envoi 9,90 €, commande d'une seule pièce).
    Règle bol habituelle (7 €, 10 € seul vendeur, 3 € pour le koopblok). Même EAN déjà chez une autre source en stock :
    on garde la moins chère, port compris."""
    cfg = lire_json(CFG, {})
    liste = {e.lstrip("0") for e in cfg.get("g3_eans") or []}
    if not liste:
        return
    envoi = float(cfg.get("g3_envoi_fournisseur_eur", 19.8))
    try:
        import grossiste_g3
        cat = grossiste_g3.catalogue()
    except Exception as e:
        print("3e grossiste : catalogue non lu (%s)" % str(e)[:120], flush=True)
        return
    ajoutes = 0
    for x in cat:
        e = x["ean"].lstrip("0")
        if e not in liste or not x.get("achat"):
            continue
        e13 = e.zfill(13)
        old = refs.get(e13)
        if old and old.get("stock", 0) > 0 and not old.get("abime") and \
                old["achat"] + float((old.get("reglages") or {}).get("envoi_fournisseur_eur", cfg.get("envoi_fournisseur_eur", 3))) <= x["achat"] + envoi:
            continue
        refs[e13] = {"ean": e13, "achat": x["achat"], "stock": x["stock"], "testeur": False, "abime": False,
                     "nom": x.get("nom") or (old or {}).get("nom") or "", "marque": x.get("marque") or (old or {}).get("marque") or "",
                     "source": 5, "reglages": {"envoi_fournisseur_eur": envoi}}
        ajoutes += 1
    print("3e grossiste : %d référence(s) ajoutée(s) à l'analyse bol (liste de %d)" % (ajoutes, len(liste)), flush=True)


def ajouter_deloox(refs):
    """22/11/2026 (Amine : « vasy met les 41 opportunités, poste-les sur bol ») : fournisseur 4, uniquement les EAN de
    config/bol.json « deloox_eans ». Coût = prix affiché TTC / 1,21 ; part d'envoi d'achat 0 dès 30 € TTC, sinon 4,95 ;
    au moins « deloox_marge_min_eur » net (5 €). Stock 3 si en stock au dernier relevé, sinon 0."""
    cfg = lire_json(CFG, {})
    tva = cfg.get("tva", 0.21)
    liste = {e.lstrip("0") for e in cfg.get("deloox_eans") or []}
    d = lire_json(os.path.join(RACINE, "config", "deloox.json"), {}).get("par_ean") or {}
    marge = cfg.get("deloox_marge_min_eur", 5)
    ajoutes = 0
    for e, v in d.items():
        if e.lstrip("0") not in liste:
            continue
        prix, dispo = (float(v[0]), v[1]) if isinstance(v, list) else (float(v), "InStock")
        e13 = e.lstrip("0").zfill(13)
        refs[e13] = {"ean": e13, "achat": round(prix / (1 + tva), 2), "stock": 3 if dispo == "InStock" else 0,
                     "testeur": False, "abime": False, "nom": (refs.get(e13) or {}).get("nom") or "",
                     "marque": (refs.get(e13) or {}).get("marque") or "", "source": 4,
                     "reglages": {"envoi_fournisseur_eur": 0.0 if prix >= 30 else 4.95,
                                  "marge_nette_koopblok_eur": min(marge, cfg.get("marge_nette_koopblok_eur", marge)),
                                  "marge_nette_eur": marge}}  # 22/11/2026 : koopblok jusqu'à 3 € (toutes sources)
        ajoutes += 1
    print("Fournisseur 4 : %d référence(s) ajoutée(s) à l'analyse bol (liste de %d)" % (ajoutes, len(liste)), flush=True)


def ajouter_rituals(refs):
    """18/11/2026 (Amine) : tous les produits Rituals de la boutique belge (autorisation de Rituals), achetés au prix
    public belge TTC ramené en HT (facture au nom de Deway). Envoi Rituals : 3,90 € TTC sous 35 € de commande, gratuit
    au-delà. Au moins 7 € net partout, koopblok compris. Même EAN chez SoleLuna : on garde le moins cher des deux."""
    import bol_rituals
    try:
        bol_rituals.main()
    except Exception as e:
        print("Rituals : catalogue non relu (%s)" % str(e)[:120], flush=True)
    d = lire_json(bol_rituals.SORTIE, {}).get("produits") or {}
    cfg = lire_json(CFG, {})
    tva = cfg.get("tva", 0.21)
    ajoutes = 0
    for code, p in d.items():
        nom, prix = p.get("nom") or "", p.get("prix_ttc")
        if cfg.get("rituals_prix_promo") and p.get("prix_actuel_ttc") and 0 < p["prix_actuel_ttc"] < (prix or 1e9):
            prix = p["prix_actuel_ttc"]  # 18/11/2026 (Amine) : on suit la promo ; à la fin de la promo, le coût remonte et nos prix aussi
        if not prix or not p.get("ean") or re.search(r"gift ?card|cadeaukaart|e-gift", nom, re.I):
            continue
        achat = round(prix / (1 + tva), 2)
        stock = 3 if p.get("dispo") == "InStock" else 0
        # 05/12/2026 (Amine) : en rupture sur le site mais vérifié en stock dans la boutique où il achète → disponible
        # jusqu'à la date notée (config/bol.json « rituals_magasin » : {EAN: "AAAA-MM-JJ"}, vérification à la main).
        if not stock and str((cfg.get("rituals_magasin") or {}).get(p["ean"], "")) >= time.strftime("%Y-%m-%d"):
            stock = 3
        # 10/12/2026 (Amine) : « on vend uniquement et seulement ce qu'il y a au Westland ». Avec
        # « rituals_westland_seulement », un Rituals n'est en vente que s'il a été vu en stock au magasin Westland
        # (rituals_24h ou rituals_magasin, date non dépassée) ; le stock du site rituals.com ne compte plus.
        if cfg.get("rituals_westland_seulement"):
            auj = time.strftime("%Y-%m-%d")
            vu = max(str((cfg.get("rituals_24h") or {}).get(p["ean"], "")),
                     str((cfg.get("rituals_magasin") or {}).get(p["ean"], "")))
            # 10/12/2026 20 h 04 (Amine) : indisponible en ligne = indisponible sur bol, même s'il est à Westland.
            stock = 3 if (vu >= auj and p.get("dispo") == "InStock") else 0
        old = refs.get(p["ean"])
        if old and old["stock"] > 0 and not old.get("abime") and old["achat"] <= achat:
            continue
        envoi_f = 0.0 if prix >= cfg.get("rituals_franco_ttc", 35) else round(cfg.get("rituals_envoi_ttc", 3.90) / (1 + tva), 2)
        refs[p["ean"]] = {"ean": p["ean"], "achat": achat, "stock": stock, "testeur": False, "abime": False,
                          "nom": "Rituals " + nom if not nom.lower().startswith("rituals") else nom, "marque": "Rituals",
                          "nature": nom + " | " + (p.get("cat") or ""), "source": 3,
                          "reglages": {"envoi_fournisseur_eur": envoi_f,
                                       # 22/11/2026 (Amine) : koopblok jusqu'à 3 € toutes sources, Rituals compris
                                       "marge_nette_koopblok_eur": min(cfg.get("rituals_marge_min_eur", 7),
                                                                       cfg.get("marge_nette_koopblok_eur", 7))}}
        ajoutes += 1
    print("Rituals : %d référence(s) ajoutée(s) à l'analyse bol" % ajoutes, flush=True)


EXCLUS_BOL_G2 = re.compile(r"\b(tester|testeur|gwp|sample|samples|vial|vials|echantillon|échantillon|not for sale|nfs)\b", re.I)


def ajouter_grossiste_2(refs):
    """17/11/2026 (Amine) : les parfums de la liste « Bons plans » vont aussi sur bol, au délai le plus long.
    18/11/2026 23 h 06 : TOUS les produits Trista, même si SoleLuna a le produit (une offre par EAN : le moins cher des deux). Coût = prix HT + 2 % (comme les Bons plans) ;
    l'envoi fournisseur par pièce est celui de la règle bol (envoi_fournisseur_eur). Testeurs, coffrets, minis exclus."""
    import site_variantes as sv
    if not os.path.exists(sv.TRISTA):
        try:
            import site_synchro
            site_synchro.liste_bons_plans()
        except Exception:
            return
    if not os.path.exists(sv.TRISTA):
        return
    with open(sv.TRISTA, encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    if len(lignes) < 200:
        return
    maj = sv.reglages_bons_plans()["majoration_pct"]
    import time as _t
    p = (lire_json(CFG, {}) or {}).get("grossiste2_pause") or []
    pause_g2 = len(p) == 2 and p[0] <= _t.strftime("%Y-%m-%d") <= p[1]
    if pause_g2:
        print("grossiste 2 : en pause du %s au %s (fermeture du fournisseur)" % tuple(p), flush=True)
    sel = lire_json(os.path.join(RACINE, "config", "selection.json"), {})
    # 09/12/2026 : un EAN de stock propre (déjà au dépôt) garde sa référence même à stock 0 ou sous 100 € : le prix
    # d'achat sert au calcul, le stock vient de config « stock_propre » (ajouter_stock_propre)
    propres = {e.lstrip("0").zfill(13) for e in (lire_json(CFG, {}).get("stock_propre") or {}) if not e.startswith("_")}
    ajoutes = 0
    for l in lignes:
        ean = re.sub(r"\D", "", l.get("ean") or "")
        if len(ean) not in (8, 12, 13, 14):
            continue
        ean = ean.zfill(13) if len(ean) <= 13 else ean
        nom = " ".join((l.get("product") or "").split())
        achat, stock = nombre(l.get("price")), int(nombre(l.get("stock")))
        # 18/11/2026 (Amine) : « tous les produits Trista aussi sur bol » → plus d'exclusion coffrets / soins / bougies / minis ;
        # seuls restent exclus ce que bol interdit ou qui n'est pas vendable neuf (testeurs, échantillons, cadeaux promo).
        if sv.trista_trop_bas(l.get("price")):  # 08/12/2026 (Amine) : Trista seulement à 100 € HT ou plus
            stock = 0
        if pause_g2:  # fermeture de fin d'année du grossiste 2 : rien ne peut partir à temps pour le délai bol
            stock = 0
        if achat <= 0 or (stock <= 0 and ean not in propres) or EXCLUS_BOL_G2.search(nom):
            continue
        old = refs.get(ean)
        achat_g2 = round(achat * (1 + maj), 2)
        # même EAN chez les deux : une seule offre bol possible → on garde le moins cher des deux (en stock, boîte normale)
        if old and old["stock"] > 0 and not old.get("abime") and old["achat"] <= achat_g2:
            continue
        marque = sv.marque_trista(nom, sel.get("marques", []))[0] or ""
        refs[ean] = {"ean": ean, "achat": achat_g2, "stock": stock, "testeur": False, "abime": False,
                     "nom": nom, "marque": marque, "source": 2}
        ajoutes += 1
    print("grossiste 2 : %d référence(s) ajoutée(s) à l'analyse bol" % ajoutes, flush=True)


def priorite(refs):
    """Ordre de relevé : marques vedettes du site d'abord, puis le reste par prix décroissant."""
    sel = lire_json(os.path.join(RACINE, "config", "selection.json"), {})
    vedettes = {m.lower() for m in sel.get("vedettes", [])}
    return sorted(refs, key=lambda e: (refs[e]["marque"].lower() not in vedettes, -refs[e]["achat"]))


def releve_ean(bol, ean, pays):
    bornes = bol.get("/retailer/products/%s/price-star-boundaries" % ean)
    offres, vu = [], bornes is not None
    for p in pays:
        d = bol.get("/retailer/products/%s/offers" % ean, {"condition": "NEW", "country-code": p})
        if d is None:
            continue
        vu = True
        for o in d.get("offers", []):
            offres.append({"pays": o.get("countryCode") or p, "prix": float(o.get("price") or 0),
                           "koopblok": bool(o.get("bestOffer")), "retailer": str(o.get("retailerId") or ""),
                           "mode": o.get("fulfilmentMethod", ""), "livraison_max": (o.get("maxDeliveryDate") or "")[:10]})
        if not vu:
            break  # inconnu dans le premier pays et sans bornes : inutile de demander l'autre
    return {"t": time.time(), "existe": vu, "offres": offres,
            "bornes": {str(b["level"]): b["boundaryPrice"] for b in (bornes or {}).get("priceStarBoundaryLevels", [])}}


def commissions(bol, demandes):
    """demandes = [(ean, prix)] → {ean: (fixe, pct, prix)} ; requêtes groupées par 100, sinon une par une."""
    res = {}
    for i in range(0, len(demandes), 100):
        lot = demandes[i:i + 100]
        try:
            d = bol.post("/retailer/commission", {"commissionQueries": [
                {"ean": e, "condition": "NEW", "unitPrice": round(p, 2)} for e, p in lot]}) or {}
            for c in d.get("commissions", []):
                res[c["ean"]] = (float(c.get("fixedAmount") or 0), float(c.get("percentage") or 0) / 100,
                                 float(c.get("unitPrice") or 0))
        except RuntimeError:
            pass
        for e, p in lot:
            if e not in res:
                c = bol.get("/retailer/commission/%s" % e, {"condition": "NEW", "unit-price": "%.2f" % p})
                if c:
                    res[e] = (float(c.get("fixedAmount") or 0), float(c.get("percentage") or 0) / 100, p)
    return res


def releve(cfg, refs, marche, maxi=None):
    from bol_api import Bol
    bol = Bol()
    debut = time.time()
    limite = debut + 60 * float(cfg.get("duree_max_minutes", 300))
    vieux = time.time() - 3600 * float(cfg.get("rescan_heures", 24))
    # 20/11/2026 (Amine) : les produits disputés (d'autres vendeurs, dont certains avec un robot de prix) sont relus
    # plus souvent, pour réagir quand on perd le koopblok.
    vieux_dispute = time.time() - 3600 * float(cfg.get("rescan_dispute_heures", 5))
    moi = str(cfg.get("mon_retailer_id") or "")
    def dispute(e):
        return any(str(o.get("retailer")) != moi for o in (marche.get(e) or {}).get("offres") or [])
    a_faire = [e for e in priorite(refs) if refs[e]["stock"] > 0
               and (e not in marche or marche[e]["t"] < vieux or (dispute(e) and marche[e]["t"] < vieux_dispute))
               and not (refs[e]["testeur"] and not cfg.get("testeurs")) and not refs[e]["abime"]]
    a_faire.sort(key=lambda e: e in marche)  # jamais relevés d'abord
    if maxi:
        a_faire = a_faire[:maxi]
    print("Relevé bol : %d EAN à relever (sur %d)." % (len(a_faire), len(refs)), flush=True)
    fait, lot = 0, []

    def fin_lot():
        demandes = []
        for e in lot:
            m = marche[e]
            if m["existe"]:
                prix = m.get("prix_vise") or regle.plancher(refs[e]["achat"], cfg, 1.0, 0.15) or 50
                demandes.append((e, prix))
        for e, (fixe, pct, p) in commissions(bol, demandes).items():
            marche[e]["comm"] = [fixe, pct]
            marche[e]["comm_prix"] = p
        ecrire_json(MARCHE, marche)
        lot.clear()

    # 09/12/2026 : le relevé attendait chaque réponse de bol avant la question suivante (3 appels par EAN, ~0,5 à 0,8 s
    # chacun, jamais une pause 429) : 2 h pour 4 800 EAN le soir. Plusieurs EAN sont maintenant relevés en même temps
    # (« releve_paralleles », 4 par défaut) ; les pauses imposées par bol (429) restent respectées par bol_api.
    from concurrent.futures import ThreadPoolExecutor
    paralleles = max(1, int(cfg.get("releve_paralleles", 4)))

    def un(e):
        try:
            return e, releve_ean(bol, e, cfg["pays"]), None
        except RuntimeError as err:
            return e, None, err

    with ThreadPoolExecutor(max_workers=paralleles) as pool:
        for i in range(0, len(a_faire), 100):
            if time.time() > limite:
                print("Durée maximale atteinte : la suite au prochain passage.", flush=True)
                break
            for e, r, err in pool.map(un, a_faire[i:i + 100]):
                if err is not None:
                    print("  %s : %s" % (e, str(err)[:160]), flush=True)
                    continue
                ancien = marche.get(e, {})
                marche[e] = r
                if ancien.get("comm"):
                    marche[e]["comm"], marche[e]["comm_prix"] = ancien["comm"], ancien.get("comm_prix")
                if ancien.get("prix_vise"):
                    marche[e]["prix_vise"] = ancien["prix_vise"]
                lot.append(e)
                fait += 1
                if fait % 250 == 0:
                    print("  %d relevés · %d appels · %d pauses bol · %.0f min" % (fait, bol.appels, bol.pauses,
                                                                                 (time.time() - debut) / 60), flush=True)
            fin_lot()
    if lot:
        fin_lot()
    reste = len(a_faire) - fait
    print("Relevé : %d EAN relevés, %d restent · %d appels, %d pauses imposées par bol." % (fait, reste, bol.appels, bol.pauses))
    return bol, fait, reste


def decider_tout(cfg, refs, marche, bol=None):
    decisions, lignes = {}, []
    for e, ref in refs.items():
        m = marche.get(e)
        if m:
            # 20/11/2026 (Amine, koopblok perdu face à un robot de prix) : bol ignore les écarts de quelques centimes et
            # pèse aussi le délai ; quand un autre vendeur garde le koopblok, on descend par paliers (3 %, puis +2 % à
            # chaque nouveau relevé où on ne l'a toujours pas), jamais sous 5 € net. Quand on l'a, on ne touche à rien.
            moi = str(cfg.get("mon_retailer_id") or "")
            gagnants = [o for o in m.get("offres") or [] if o.get("koopblok")]
            autres = [o for o in m.get("offres") or [] if str(o.get("retailer")) != moi]
            if gagnants and all(str(o.get("retailer")) == moi for o in gagnants):
                m["ecart_t"] = m["t"]
            elif autres and gagnants:
                if m.get("ecart_t") != m["t"]:
                    m["ecart"] = round(min(float(cfg.get("ecart_max", 0.25)), (m["ecart"] + float(cfg.get("ecart_pas", 0.02)))
                                           if m.get("ecart") else float(cfg.get("ecart_depart", 0.03))), 3)
                    m["ecart_t"] = m["t"]
        d = regle.decider(ref, m and {"existe": m["existe"], "offres": m["offres"], "bornes": m["bornes"],
                                      "comm": tuple(m["comm"]) if m.get("comm") else None, "ecart": m.get("ecart", 0)}, cfg) if m else \
            dict(regle.decider(ref, {"existe": True, "offres": [], "bornes": {}}, cfg), decision="pas encore relevé", prix=None)
        # 20/11/2026 : prix fixé à la main (config/bol.json « prix_manuels » : {ean: prix TTC}) : le robot ne l'écrase plus,
        # tant que le produit reste vendable (jamais sous le plancher calculé par la règle)
        pm = (cfg.get("prix_manuels") or {}).get(e) or (cfg.get("prix_manuels") or {}).get(e.lstrip("0"))
        if pm and d.get("prix"):
            d["prix"] = max(float(pm), float(d.get("plancher_5") or 0))
        if m and d.get("prix"):
            m["prix_vise"] = d["prix"]
        nl = [o for o in (m or {}).get("offres", []) if o["pays"] == "NL"]
        be = [o for o in (m or {}).get("offres", []) if o["pays"] == "BE"]
        kb = lambda l: min([o["prix"] for o in l if o["koopblok"]] or [None]) if any(o["koopblok"] for o in l) else ""
        decisions[e] = {k: d.get(k) for k in ("prix", "stock", "decision", "net", "etoiles")}
        # 05/12/2026 (Amine : « 1 pièce ce prix, 2 pièces ce prix, 3 pièces ce prix ») : prix dégressifs bol (bundelprijzen).
        # Plusieurs pièces partent dans un seul colis : l'économie d'envoi et d'emballage est rendue au client, le bénéfice
        # net par pièce reste celui d'une pièce seule (donc toujours ≥ la marge exigée).
        if d.get("prix") and cfg.get("paliers_quantites"):
            c_ref = regle.cfg_pour(ref, cfg)
            pct = (m or {}).get("comm", [0, 0.15])[1] if (m or {}).get("comm") else 0.15
            k = 1 / (1 + cfg["tva"]) - pct
            envoi = max(c_ref["envoi_client_ht"].values()) + c_ref["emballage_eur"]
            paliers = []
            for n in cfg["paliers_quantites"]:
                p_n = regle.up9(d["prix"] - envoi * (1 - 1 / n) / k) if k > 0 else d["prix"]
                if p_n <= d["prix"] - 0.5 and (not paliers or p_n < paliers[-1][1]):
                    paliers.append([int(n), p_n])
            if paliers:
                decisions[e]["paliers"] = paliers
        # pour la publication (08/11/2026) : prix du koopblok le plus bas (NL/BE) et prix de marché connu ou non
        kbs = [x for x in (kb(nl), kb(be)) if x]
        decisions[e]["koopblok"] = min(kbs) if kbs else None
        decisions[e]["marche_connu"] = bool(kbs or (m or {}).get("bornes") or d.get("etoiles"))
        decisions[e]["nom"] = ref["nom"]
        decisions[e]["marque"] = ref.get("marque", "")
        decisions[e]["ean"] = e  # 09/12/2026 : pour le délai 24 h des Rituals vus en magasin (bol_publier.delai_de)
        if ref.get("propre"):
            decisions[e]["propre"] = ref["propre"]
        decisions[e]["fournisseur"] = ref.get("source") or 1  # 18/11/2026 : où commander (1 = catalogue, 2 = Bons plans, 3 = boutique de la marque, 4 = fournisseur 4, 5 = 3e grossiste)
        b = (m or {}).get("bornes", {})
        lignes.append({"source": {2: "Trista", 3: "Rituals", 4: "source 4", 5: "source 5"}.get(ref.get("source"), "SoleLuna"),
                       "decision": d["decision"], "ean": e, "nom": ref["nom"], "stock_fournisseur": ref["stock"],
                       "achat": ref["achat"], "cout_total_ht": round(regle.cout_ht(ref["achat"], regle.cfg_pour(ref, cfg)), 2),
                       "comm_fixe": (m or {}).get("comm", ["", ""])[0] if (m or {}).get("comm") else "",
                       "comm_pct": round(m["comm"][1] * 100, 1) if (m or {}).get("comm") else "",
                       "plancher": d.get("plancher") or "", "prix_bol": d.get("prix") or "", "net": d.get("net") or "",
                       "etoiles": d.get("etoiles") or "", "offres_NL": len(nl), "koopblok_NL": kb(nl),
                       "offres_BE": len(be), "koopblok_BE": kb(be), "borne_3": b.get("3", ""), "borne_2": b.get("2", ""),
                       "releve": dt.datetime.fromtimestamp(m["t"]).strftime("%d/%m %H:%M") if m else ""})
    return decisions, lignes


def rapports(lignes, cfg):
    os.makedirs(RAPPORTS, exist_ok=True)
    lignes.sort(key=lambda l: (not l["decision"].startswith("oui"), l["decision"], -(l["net"] or 0)))
    with open(os.path.join(RAPPORTS, "bol_analyse.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(lignes)
    compte = {}
    for l in lignes:
        compte[l["decision"]] = compte.get(l["decision"], 0) + 1
    oui = [l for l in lignes if l["decision"].startswith("oui")]
    txt = ["Analyse bol du %s" % dt.datetime.now().strftime("%d/%m/%Y %H:%M"),
           "Règle : %.0f € net minimum (%.0f € quand on est seul vendeur) ; envoi client compté %.2f € HT ; part colis fournisseur %.2f € ; emballage %.2f € ; "
           "retours %.2f € ; délai %s." % (cfg["marge_nette_eur"], max(cfg["marge_nette_eur"], cfg.get("marge_nette_seul_vendeur_eur", 0)), max(cfg["envoi_client_ht"].values()),
                                          cfg["envoi_fournisseur_eur"], cfg["emballage_eur"],
                                          cfg.get("provision_retours_eur", 0), cfg["delai_livraison"]), ""]
    txt += ["%-45s %6d" % (k, v) for k, v in sorted(compte.items(), key=lambda kv: -kv[1])]
    if oui:
        txt += ["", "À mettre en vente : %d références, gain net moyen %.2f € par vente." %
                (len(oui), sum(l["net"] for l in oui) / len(oui))]
    # 18/11/2026 : détail par source (nombres seulement, codes neutres : le journal du dépôt est public)
    code = {"SoleLuna": "source 1", "Trista": "source 2", "Rituals": "source 3", "source 4": "source 4", "source 5": "source 5"}
    for src in ("SoleLuna", "Trista", "Rituals", "source 4", "source 5"):
        ls = [l for l in lignes if l.get("source") == src]
        if not ls:
            continue
        o = [l for l in ls if l["decision"].startswith("oui")]
        par = {}
        for l in ls:
            par[l["decision"].split(" (")[0]] = par.get(l["decision"].split(" (")[0], 0) + 1
        txt += ["", "%s : %d références, %d vendables (gain net moyen %.2f €) · %s" % (
            code[src], len(ls), len(o), (sum(l["net"] for l in o) / len(o)) if o else 0,
            " · ".join("%s %d" % (k, v) for k, v in sorted(par.items(), key=lambda kv: -kv[1])))]
    with open(os.path.join(RAPPORTS, "bol_analyse.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(txt) + "\n")
    print("\n".join(txt))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("```\n" + "\n".join(txt) + "\n```\n")


def main():
    cfg = lire_json(CFG, None)
    if not cfg:
        raise SystemExit("config/bol.json absent ou illisible.")
    maxi = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else None
    refs = references()
    marche = lire_json(MARCHE, {})
    if "--sans-releve" not in sys.argv:
        releve(cfg, refs, marche, maxi)
    decisions, lignes = decider_tout(cfg, refs, marche)
    ecrire_json(MARCHE, marche)
    ecrire_json(DECISIONS, {"date": time.time(), "decisions": decisions})
    rapports(lignes, cfg)


if __name__ == "__main__":
    main()
