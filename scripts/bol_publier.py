#!/usr/bin/env python3
"""Publication des offres Qosmi sur bol.com (demande d'Amine du 08/11/2026).

Part des décisions de l'analyse (base/bol_decisions.json, scripts/bol_analyse.py) et ne met en vente que la sélection
choisie par Amine (config/bol.json, « selection ») :
  - koopblok gagnable ou déjà à nous ;
  - seul vendeur quand le prix de marché est connu (étoiles / bornes) ;
  - plus cher que le koopblok d'au plus « plus_cher_ecart_max » (10 %).
Chaque prix garde au moins marge_nette_eur (7 €) net, 10 € quand on est seul vendeur (marge_nette_seul_vendeur_eur) : c'est déjà vérifié par la règle (scripts/bol_regle.py).

À chaque passage :
  1. liste les offres déjà en ligne (export bol) ;
  2. crée les offres manquantes. bol vérifie les droits de vente (verkooprechten) à la création : une offre refusée est
     notée avec la raison donnée par bol (base/bol_refus.json) et n'est retentée qu'après 7 jours ;
  3. met à jour prix et stock des offres existantes ;
  4. met à 0 le stock des offres qui ne sont plus rentables ou plus dans la sélection (rien n'est supprimé) ;
  5. liste les commandes bol ouvertes à passer chez le fournisseur (rapports/bol_commandes.txt).

Rien n'est écrit sur bol si config/bol.json « publication_active » vaut false (ou avec --essai).
Rapports internes et confidentiels : rapports/bol_publication.csv / .txt, rapports/bol_commandes.txt.
"""
import csv, io, json, os, re, sys, time, urllib.request
import datetime as dt

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
RACINE = os.path.dirname(ICI)
BASE = os.path.join(RACINE, "base")
RAPPORTS = os.path.join(RACINE, "rapports")
CFG = os.path.join(RACINE, "config", "bol.json")
DECISIONS = os.path.join(BASE, "bol_decisions.json")
REFUS = os.path.join(BASE, "bol_refus.json")
REESSAI_REFUS_JOURS = 7
PALIERS = os.path.join(BASE, "bol_paliers.json")  # 05/12/2026 : paliers déjà envoyés à bol, par EAN


def lire(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return defaut


def ecrire(chemin, d):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=0)


def selection(decisions, cfg):
    """{ean: décision} à mettre en vente selon le choix d'Amine."""
    sel = cfg.get("selection", {})
    ecart = float(sel.get("plus_cher_ecart_max", 0.10))
    out = {}
    exclues = {m.lower() for m in cfg.get("marques_exclues", [])}  # 09/12/2026 (Amine) : marques que bol nous refuse
    for e, d in decisions.items():
        if e in set(cfg.get("ean_exclus", [])) or not d.get("prix") or not d.get("stock"):
            continue
        if (d.get("marque") or "").lower() in exclues:
            continue
        dec = d.get("decision") or ""
        if not dec.startswith("oui"):
            continue
        if (dec.startswith("oui : koopblok") and sel.get("koopblok", True)) or \
           (dec.startswith("oui : seul vendeur") and ((sel.get("seul_vendeur_avec_marche", True) and d.get("marche_connu"))
                                                or sel.get("seul_vendeur_sans_marche"))) or \
           (dec.startswith("oui : plus cher") and d.get("koopblok") and d["prix"] <= d["koopblok"] * (1 + ecart)):
            out[e] = d
    return out


def offres_en_ligne(bol):
    """{ean: {offerId, prix, stock}} d'après l'export des offres bol (source de vérité)."""
    r = bol.post("/retailer/offers/export", {"format": "CSV"})
    pid = (r or {}).get("processStatusId")
    st = bol.statut(pid, tours=200) if pid else {}
    if st.get("status") != "SUCCESS":
        raise RuntimeError("Export des offres bol impossible : %s" % (st.get("errorMessage") or st.get("status")))
    rep = st.get("entityId")
    req = urllib.request.Request("https://api.bol.com/retailer/offers/export/%s" % rep,
                                 headers={"Authorization": "Bearer " + bol._jeton(),
                                          "Accept": "application/vnd.retailer.v10+csv"})
    with urllib.request.urlopen(req, timeout=60) as f:
        texte = f.read().decode("utf-8-sig", "replace")
    out = {}
    for l in csv.DictReader(io.StringIO(texte)):
        ean = (l.get("ean") or "").lstrip("0")
        if not ean:
            continue
        prix = l.get("bundlePricesPrice") or l.get("price") or ""
        stock = l.get("stockAmount") or l.get("correctedStock") or "0"
        out[ean] = {"offerId": l.get("offerId"), "prix": float(prix.replace(",", ".") or 0), "stock": int(float(stock or 0)),
                    "eo": l.get("economicOperatorId") or "", "delai": l.get("fulfilmentDeliveryCode") or l.get("deliveryCode") or ""}
    return out



EO = "application/vnd.economic-operator.v1+json"
OPERATEURS = os.path.join(RACINE, "config", "bol_operateurs.json")


def operateurs(bol, essai=False):
    """Crée sur bol les opérateurs économiques de config/bol_operateurs.json qui n'existent pas encore
    (reconnus par externalReference) et renvoie ({clé: id bol}, {marque: clé}, {clé: statut}).
    Un opérateur sans e-mail ET téléphone (obligatoires chez bol) n'est pas créé : ses marques passent sur DEWAY."""
    conf = lire(OPERATEURS, {})
    ops, par_marque = conf.get("operateurs", {}), dict(conf.get("par_marque", {}))
    existants, page = {}, 1
    while page <= 20:
        d = bol.appel("GET", "/retailer/economic-operators", {"page": page}, accept=EO) or {}
        lst = d.get("operators") or []
        for o in lst:
            existants[o.get("externalReference") or o["id"]] = o
        if len(lst) < 50:
            break
        page += 1
    ids, statuts, incomplets = {}, {}, []
    for cle, o in ops.items():
        ref = ("QOSMI-" + re.sub(r"[^A-Za-z0-9]+", "-", cle))[:100]
        if ref in existants:
            ids[cle], statuts[cle] = existants[ref]["id"], existants[ref].get("status")
            # 24/11/2026 (Amine : numéro de Deway +32 465 43 63 29) : contact mis à jour chez bol s'il a changé dans la config
            # 30/11/2026 : chemin de mise à jour au singulier (/retailer/economic-operator/{id}, spécification bol v1) ; le pluriel renvoyait 406
            ci = existants[ref].get("contactInformation") or {}
            if not essai and (ci or cle == "DEWAY") and o.get("phoneNumber") and o.get("emailAddress") and \
                    (ci.get("phoneNumber"), ci.get("emailAddress")) != (o["phoneNumber"], o["emailAddress"]):
                try:
                    bol.appel("PUT", "/retailer/economic-operator/%s" % existants[ref]["id"], corps={
                        "externalReference": ref, "name": o["name"][:100],
                        "address": {k: o[k] for k in ("street", "houseNumber", "postalCode", "city", "country")},
                        "contactInformation": {"emailAddress": o["emailAddress"], "phoneNumber": o["phoneNumber"]}}, accept=EO)
                    print("  opérateur %s : contact mis à jour chez bol" % cle)
                except Exception as e:
                    print("  opérateur %s : mise à jour du contact refusée (%s)" % (cle, str(e)[:200]))
            continue
        if not (o.get("emailAddress") and o.get("phoneNumber")):
            incomplets.append(cle)
            continue
        corps = {"externalReference": ref, "name": o["name"][:100],
                 "address": {k: o[k] for k in ("street", "houseNumber", "postalCode", "city", "country")},
                 "contactInformation": {"emailAddress": o["emailAddress"], "phoneNumber": o["phoneNumber"]}}
        if essai:
            statuts[cle] = "à créer (essai)"
            continue
        r = bol.appel("POST", "/retailer/economic-operator", corps=corps, accept=EO) or {}
        if r.get("id"):
            ids[cle], statuts[cle] = r["id"], r.get("status")
    for m, cle in list(par_marque.items()):
        if cle not in ids:
            par_marque[m] = "DEWAY"
    return ids, par_marque, statuts, incomplets

def delai_de(d, cfg):
    """20/11/2026 (Amine) : Rituals (fournisseur 3, acheté en magasin le lendemain, envoyé le jour même) en 3-5 jours ;
    tout le reste au délai le plus long."""
    if (d or {}).get("propre"):  # 09/12/2026 : stock propre au dépôt (config « stock_propre »)
        return d["propre"]
    if (d or {}).get("fournisseur") == 3:
        # 09/12/2026 (Amine) : Rituals vu en stock au magasin Westland (vérifié à la main) → « voor 12u besteld, morgen in
        # huis » jusqu'à la date donnée ; config « rituals_24h » {EAN: AAAA-MM-JJ}. Ensuite retour au délai Rituals normal.
        r24 = cfg.get("rituals_24h") or {}
        fin = r24.get(str((d or {}).get("ean") or "")) or r24.get(str((d or {}).get("ean") or "").lstrip("0"))
        if fin and time.strftime("%Y-%m-%d") <= fin:
            return cfg.get("rituals_24h_delai") or "1-2d"  # 10/12/2026 (Amine) : plus de « voor 12u, morgen in huis » → 1-2 jours
    if (d or {}).get("fournisseur") == 3 and cfg.get("rituals_delai_livraison"):
        return cfg["rituals_delai_livraison"]
    return cfg.get("delai_livraison", "1-8d")


def prix_bol(d):
    """Prix unitaire + paliers dégressifs (05/12/2026, Amine : bundelprijzen), calculés par bol_analyse."""
    return {"bundlePrices": [{"quantity": 1, "unitPrice": round(d["prix"], 2)}]
            + [{"quantity": int(n), "unitPrice": round(float(p), 2)} for n, p in (d.get("paliers") or [])]}


def corps_offre(ean, d, cfg, eo=None):
    c = {"ean": ean, "condition": {"name": "NEW"}, "reference": "QOSMI", "onHoldByRetailer": False,
            "pricing": prix_bol(d),
            "stock": {"amount": int(d["stock"]), "managedByRetailer": False},
            "fulfilment": {"method": "FBR", "deliveryCode": delai_de(d, cfg)}}
    if eo:
        c["economicOperatorId"] = eo
    return c


def commandes_ouvertes(bol):
    lignes = []
    page = 1
    while page <= 20:
        d = bol.get("/retailer/orders", {"status": "OPEN", "fulfilment-method": "FBR", "page": page}) or {}
        cmds = d.get("orders") or []
        for c in cmds:
            det = bol.get("/retailer/orders/%s" % c["orderId"]) or {}
            for it in det.get("orderItems") or c.get("orderItems") or []:
                lignes.append({"commande": c["orderId"], "date": (c.get("orderPlacedDateTime") or "")[:16],
                               "ean": (it.get("product") or {}).get("ean") or it.get("ean"),
                               "titre": (it.get("product") or {}).get("title", ""), "quantite": it.get("quantity"),
                               "pays": ((det.get("shipmentDetails") or {}).get("countryCode") or "")})
        if len(cmds) < 50:
            break
        page += 1
    return lignes


def main():
    essai = "--essai" in sys.argv
    cfg = lire(CFG, None) or sys.exit("config/bol.json absent.")
    if not cfg.get("publication_active") and not essai:
        print("Publication bol désactivée (config/bol.json « publication_active » = false) : rien n'est envoyé.")
        return
    dec = lire(DECISIONS, {}).get("decisions") or sys.exit("Pas de décisions : lancer d'abord l'analyse bol.")
    # règle d'Amine (09/11/2026) : une offre que bol juge « prix trop haut » (4000) est retirée, on ne baisse pas la marge.
    # La liste est gardée dans base/bol_refus.json (clé « _prix_trop_haut »), d'un passage à l'autre.
    trop_hauts = set((lire(REFUS, {}).get("_prix_trop_haut") or {}).get("eans", []))
    # 29/11/2026 (Amine : « fait le 2 ») : quelques offres retirées pour « prix trop haut » sont remises en vente juste sous le
    # koopblok d'un concurrent (config « prix_trop_haut_reessai » : {ean: date}). Pendant 2 jours après la date, le code 4000
    # est ignoré (bol met du temps à réévaluer le nouveau prix) ; s'il revient après, l'offre est retirée comme avant.
    reessai = {e.lstrip("0") for e, j in (cfg.get("prix_trop_haut_reessai") or {}).items()
               if time.time() - time.mktime(time.strptime(j, "%Y-%m-%d")) < 3 * 86400}
    trop_hauts = {e for e in trop_hauts if e.lstrip("0") not in reessai}
    cfg = dict(cfg, ean_exclus=sorted(set(cfg.get("ean_exclus", [])) | trop_hauts | {e.zfill(13) for e in trop_hauts}))
    voulues = selection(dec, cfg)
    from bol_api import Bol
    bol = Bol()
    en_ligne = offres_en_ligne(bol)
    paliers_envoyes = lire(PALIERS, {})
    eo_ids, eo_marque, eo_statuts, eo_incomplets = operateurs(bol, essai)
    eo_de = lambda d: eo_ids.get(eo_marque.get((d or {}).get("marque") or "", "DEWAY")) or eo_ids.get("DEWAY")
    refus = {e: r for e, r in lire(REFUS, {}).items() if e.startswith("_") or
             ("Duplicate Offer" not in r.get("raison", "") and r.get("raison") not in ("PENDING", "TIMEOUT", "pas de suivi"))}
    maintenant = time.time()
    maxi = int(cfg.get("publication_max_creations", 300))
    journal, a_suivre = [], []

    # 1. créations
    creations = [e for e in voulues if e.lstrip("0") not in en_ligne and
                 maintenant - refus.get(e, {}).get("t", 0) > REESSAI_REFUS_JOURS * 86400]
    # 09/11/2026 (Amine) : pause des NOUVELLES offres « seul vendeur sans marché » (fiches bol presque toujours non publiées,
    # offres invisibles). Les offres déjà en ligne restent et sont toujours mises à jour.
    # 19/11/2026 (Amine : « les 601 produits Rituals où on serait le seul vendeur, publie-les ») : la pause ne s'applique pas
    # à la boutique de la marque (source 3, autorisation de Rituals) quand config « rituals_creer_sans_marche » est vrai
    rit_sm = bool(cfg.get("rituals_creer_sans_marche"))
    # 09/12/2026 (Amine : « tu vas me vendre tout Trista sur bol et tu vas créer des fiches s'il faut ») : les produits du
    # 2e grossiste sont publiés même sans marché connu (fiche bol inexistante), avec une photo autorisée quand on en a une.
    g2_sm = bool(cfg.get("g2_creer_sans_marche"))
    sans_marche = lambda e: (str(voulues[e].get("decision", "")).startswith("oui : seul vendeur") and not voulues[e].get("marche_connu")
                             and not (rit_sm and voulues[e].get("fournisseur") == 3)
                             and voulues[e].get("fournisseur") != 4  # 22/11/2026 : les 41 du fournisseur 4, demandés par Amine
                             and not (g2_sm and voulues[e].get("fournisseur") == 2))  # 09/12/2026 : tout le 2e grossiste
    mode_sm = cfg.get("selection", {}).get("creer_sans_marche", True)
    photos_sm = {}
    if mode_sm == "avec_photo":
        # 09/11/2026 (Amine) : on reprend les « sans marché » (seul vendeur, sans concurrence) UNIQUEMENT s'il y a une photo
        # autorisée ; la photo est envoyée à bol juste après la création (une fiche avec photo peut être publiée).
        from bol_contenu import photos_autorisees
        ph = photos_autorisees()
        photos_sm = {e: ph[e.lstrip("0")] for e in creations if sans_marche(e) and e.lstrip("0") in ph}
        creations = [e for e in creations if not sans_marche(e) or e in photos_sm]
    elif not mode_sm:
        creations = [e for e in creations if not sans_marche(e)]
    if g2_sm:
        from bol_contenu import photos_autorisees
        ph2 = photos_autorisees()
        for e in creations:
            d = voulues[e]
            if d.get("fournisseur") == 2 and not d.get("marche_connu") and e.lstrip("0") in ph2:
                photos_sm.setdefault(e, ph2[e.lstrip("0")])
    for e in creations[:maxi]:
        d = voulues[e]
        if essai:
            journal.append(("à créer (essai)", e, d, "")); continue
        try:
            r = bol.post("/retailer/offers", corps_offre(e, d, cfg, eo_de(d)))
            a_suivre.append((e, (r or {}).get("processStatusId")))
        except RuntimeError as err:
            refus[e] = {"t": maintenant, "raison": str(err)[:300]}
            journal.append(("refusée", e, d, str(err)[:200]))
    for e, pid in a_suivre:
        st = bol.statut(pid, tours=40) if pid else {"status": "FAILURE", "errorMessage": "pas de suivi"}
        if st.get("status") == "SUCCESS":
            journal.append(("créée", e, voulues[e], st.get("entityId", "")))
            if voulues[e].get("propre"):  # 09/12/2026 : lot de stock propre envoyé (voir la mise à jour du stock plus bas)
                sp = cfg.get("stock_propre") or {}
                lot = str((sp.get(e) or sp.get(e.lstrip("0")) or {}).get("depuis", ""))
                paliers_envoyes.setdefault("_stock_propre", {})[e] = lot
            refus.pop(e, None)
        else:
            raison = st.get("errorMessage") or st.get("status") or "inconnue"
            m = re.search(r"Duplicate found: retailer offer '([0-9a-f-]+)'", raison)
            if m:  # l'offre existe déjà (l'export bol a quelques minutes de retard) : ce n'est pas un refus
                journal.append(("déjà en ligne", e, voulues[e], m.group(1)))
                refus.pop(e, None)
                continue
            if raison in ("PENDING", "TIMEOUT", "pas de suivi"):
                # 24/11/2026 : bol n'a pas fini de traiter la création (ce n'est pas un refus) : on ne bloque pas 7 jours,
                # on réessaie au prochain passage (Nishane Tero 100 ml restait hors vente pour cette raison)
                journal.append(("en attente chez bol", e, voulues[e], raison))
                continue
            refus[e] = {"t": maintenant, "raison": raison[:300]}
            journal.append(("refusée par bol", e, voulues[e], raison[:200]))

    # 1 bis. photo autorisée pour les « sans marché » qu'on vient de créer
    a_photo = {e.lstrip("0"): photos_sm[e] for action, e, d, det in journal if action in ("créée", "déjà en ligne") and e in photos_sm}
    if a_photo and not essai:
        from bol_contenu import envoyer_images
        envois = envoyer_images(a_photo, bol)
        for e, v in envois.items():
            journal.append(("photo envoyée" if v.get("processStatusId") else "photo refusée", e, voulues.get(e) or voulues.get(e.zfill(13)) or {}, v.get("erreur", "")))

    # 2. mises à jour et retraits
    par_court = {e.lstrip("0"): e for e in voulues}
    dec_court = {e.lstrip("0"): v for e, v in dec.items()}
    for ec, o in en_ligne.items():
        e = par_court.get(ec, ec)
        d = voulues.get(e)
        eo = eo_de(d or dec_court.get(ec))
        if eo and o.get("eo") != eo and o.get("offerId"):
            if not essai:
                bol.put("/retailer/offers/%s" % o["offerId"], {"onHoldByRetailer": False, "economicOperatorId": eo,
                        "fulfilment": {"method": "FBR", "deliveryCode": o.get("delai") or cfg.get("delai_livraison", "1-8d")}})
            journal.append(("opérateur lié", e, d or dec_court.get(ec, {}), eo))
        # 17/11/2026 (Amine) : toutes les offres au délai le plus long (celles créées plus tôt avec un autre délai aussi)
        delai = delai_de(d or dec_court.get(ec), cfg)
        if d and o.get("delai") and o["delai"] != delai and o.get("offerId"):
            if not essai:
                corps = {"onHoldByRetailer": False, "fulfilment": {"method": "FBR", "deliveryCode": delai}}
                if o.get("eo") or eo:
                    corps["economicOperatorId"] = o.get("eo") or eo
                bol.put("/retailer/offers/%s" % o["offerId"], corps)
            journal.append(("délai changé", e, d, "%s → %s" % (o["delai"], delai)))
        if d:
            sig = json.dumps(d.get("paliers") or [])
            if abs(o["prix"] - d["prix"]) > 0.004 or paliers_envoyes.get(e) != sig:
                if not essai:
                    bol.put("/retailer/offers/%s/price" % o["offerId"], {"pricing": prix_bol(d)})
                    paliers_envoyes[e] = sig
                journal.append(("prix mis à jour", e, d, "%.2f → %.2f%s" % (o["prix"], d["prix"],
                                (" ; paliers " + ", ".join("%d × %.2f" % (n, p) for n, p in d["paliers"])) if d.get("paliers") else "")))
            voulu = int(d["stock"])
            if d.get("propre"):
                # 09/12/2026 : stock propre. Le lot (« depuis ») est envoyé une fois ; ensuite bol retire lui-même les pièces
                # vendues et on ne remonte jamais au-dessus de ce qu'il reste chez bol (sinon on vendrait des pièces parties).
                lot = str(((cfg.get("stock_propre") or {}).get(e) or (cfg.get("stock_propre") or {}).get(ec) or {}).get("depuis", ""))
                lots = paliers_envoyes.setdefault("_stock_propre", {})
                if lots.get(e) == lot:
                    voulu = min(voulu, o["stock"])
                elif not essai:
                    lots[e] = lot
            if o["stock"] != voulu:
                if not essai:
                    bol.put("/retailer/offers/%s/stock" % o["offerId"], {"amount": voulu, "managedByRetailer": False})
                journal.append(("stock mis à jour", e, d, "%d → %d" % (o["stock"], voulu)))
        elif o["stock"] > 0:
            if not essai:
                bol.put("/retailer/offers/%s/stock" % o["offerId"], {"amount": 0, "managedByRetailer": False})
            journal.append(("retirée (stock 0)", e, dec_court.get(ec, {}), (dec_court.get(ec) or {}).get("decision", "hors sélection")))
    ecrire(REFUS, refus)
    if not essai:
        ecrire(PALIERS, paliers_envoyes)

    # 2 bis. visibilité réelle sur bol : une offre acceptée peut rester invisible (droits de vente, contenu) ;
    # bol donne alors des « notPublishableReasons » (vérifié à chaque passage, 08/11/2026)
    invisibles = {}
    if not essai:
        ids = {e: o["offerId"] for e, o in en_ligne.items()}
        ids.update({e.lstrip("0"): det for action, e, d, det in journal if action in ("créée", "déjà en ligne") and det})
        # 09/12/2026 : une question par offre (~4 900), posée sur plusieurs fils au lieu d'une à la fois (~40 min)
        from concurrent.futures import ThreadPoolExecutor

        def lire_offre(paire):
            try:
                return paire[0], bol.get("/retailer/offers/%s" % paire[1]) or {}
            except RuntimeError:
                return paire[0], {}
        with ThreadPoolExecutor(max_workers=max(1, int(cfg.get("releve_paralleles", 4)))) as pool:
            reponses = list(pool.map(lire_offre, ids.items()))
        for ec, o in reponses:
            for r in o.get("notPublishableReasons") or []:
                cle = "%s %s" % (r.get("code", ""), (r.get("description") or "")[:80])
                invisibles.setdefault(cle, []).append(ec)
                if str(r.get("code")) == "4000" and ec.lstrip("0") not in reessai:
                    trop_hauts.add(ec)
        if trop_hauts or reessai:
            refus["_prix_trop_haut"] = {"eans": sorted(trop_hauts), "raison": "prix trop haut selon bol : offre retirée (règle d'Amine)"}
            ecrire(REFUS, refus)

    # 3. rapports internes
    os.makedirs(RAPPORTS, exist_ok=True)
    with open(os.path.join(RAPPORTS, "bol_publication.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["action", "ean", "nom", "prix", "stock", "net", "decision", "detail"])
        for action, e, d, det in journal:
            w.writerow([action, e, d.get("nom", ""), d.get("prix", ""), d.get("stock", ""), d.get("net", ""), d.get("decision", ""), det])
    compte = {}
    for action, *_ in journal:
        compte[action] = compte.get(action, 0) + 1
    raisons = {}
    for action, e, d, det in journal:
        if action.startswith("refusée"):
            raisons[det[:90]] = raisons.get(det[:90], 0) + 1
    nets = [d["net"] for d in voulues.values() if d.get("net")]
    txt = ["Publication bol du %s%s" % (dt.datetime.now().strftime("%d/%m/%Y %H:%M"), " (ESSAI, rien envoyé)" if essai else ""),
           "Sélection : %d références (gain net moyen %.2f €, minimum %.2f €). Déjà en ligne avant ce passage : %d offres."
           % (len(voulues), sum(nets) / len(nets) if nets else 0, min(nets) if nets else 0, len(en_ligne)), ""]
    # 19/11/2026 : détail par source (codes neutres, dépôt public) : sélectionnées / déjà en ligne
    par_src = {}
    for e, d in voulues.items():
        k = d.get("fournisseur") or 1
        sel_n, ligne_n = par_src.get(k, (0, 0))
        par_src[k] = (sel_n + 1, ligne_n + (1 if e in en_ligne else 0))
    txt += ["Par source : " + " · ".join("source %s : %d sélectionnées, %d déjà en ligne" % (k, a_, b_) for k, (a_, b_) in sorted(par_src.items())), ""]
    txt += ["%-25s %5d" % kv for kv in sorted(compte.items(), key=lambda kv: -kv[1])]
    if raisons:
        txt += ["", "Raisons des refus bol :"] + ["  %3d × %s" % (n, r) for r, n in sorted(raisons.items(), key=lambda kv: -kv[1])]
    txt += ["", "Opérateurs économiques : %d sur bol (%s)%s" % (len(eo_ids), ", ".join("%s %s" % (k[:25], v) for k, v in eo_statuts.items() if v != "VALID") or "tous VALID",
            ("" if not eo_incomplets else " ; sans e-mail ou téléphone, remplacés par DEWAY : " + ", ".join(eo_incomplets)))]
    if invisibles:
        # 24/11/2026 (Amine : « analyse sur bol les produits en vente… ») : nombre d'offres réellement visibles (une offre peut avoir
        # plusieurs raisons ; on compte chaque offre une fois, sous sa première raison)
        inv_uniques = {ec for v in invisibles.values() for ec in v}
        total = len(en_ligne) + sum(1 for a, *_ in journal if a == "créée")
        txt += ["", "Offres en ligne : %d · visibles sur bol : %d · invisibles : %d" % (total, max(total - len(inv_uniques), 0), len(inv_uniques))]
        txt += ["", "Offres en ligne mais NON visibles sur bol (raison donnée par bol) :"] + \
               ["  %3d × %s" % (len(v), k) for k, v in sorted(invisibles.items(), key=lambda kv: -len(kv[1]))]
        ecrire(os.path.join(RAPPORTS, "bol_invisibles.json"), invisibles)
    elif not essai:
        txt += ["", "Toutes les offres en ligne sont publiables (aucune raison de blocage donnée par bol)."]
    if len(creations) > maxi:
        txt += ["", "%d créations reportées au prochain passage (limite %d par passage)." % (len(creations) - maxi, maxi)]
    # 4. commandes ouvertes à passer chez le fournisseur
    try:
        cmd = commandes_ouvertes(bol)
    except RuntimeError as err:
        cmd, txt = [], txt + ["", "Commandes bol : lecture impossible (%s)" % str(err)[:120]]
    lc = ["Commandes bol ouvertes (%s) : %d article(s) à commander chez le fournisseur" % (dt.datetime.now().strftime("%d/%m %H:%M"), len(cmd))]
    nomf = {1: "fournisseur 1 (catalogue)", 2: "fournisseur 2 (Bons plans)", 3: "boutique de la marque", 4: "fournisseur 4"}  # codes neutres : le journal du dépôt est public
    lc += ["  %s  commande %s  %s × %s  %s  (%s)  → à commander chez : %s" % (c["date"], c["commande"], c["quantite"], c["ean"], c["titre"][:60], c["pays"],
           nomf.get((dec.get(c["ean"]) or {}).get("fournisseur"), "introuvable dans les listes du jour")) for c in cmd]
    with open(os.path.join(RAPPORTS, "bol_commandes.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lc) + "\n")
    txt += [""] + lc
    with open(os.path.join(RAPPORTS, "bol_publication.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(txt) + "\n")
    print("\n".join(txt))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("```\n" + "\n".join(txt) + "\n```\n")


if __name__ == "__main__":
    main()
