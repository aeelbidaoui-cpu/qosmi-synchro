#!/usr/bin/env python3
"""TikTok Qosmi (@qosmi.be), demande d'Amine du 30/11/2026 : « on peut automatiser les posts aussi sur TikTok ? »,
avec pour but d'attirer des clients belges, français et néerlandais (mettre en avant les 3 pays).

Chaque jour, UN carrousel photo TikTok, publié via Zernio (compte TikTok relié par Amine le 30/11/2026) :
  - contenu : la publication Instagram/Facebook du soir du même jour (créneau 18:30 de social/publie.json, sinon 12:30),
    mêmes visuels (déjà dans les Fichiers Shopify) ;
  - légende bilingue : texte français, puis texte néerlandais, puis les 3 sites (🇧🇪 qosmi.be · 🇫🇷 qosmi.fr · 🇳🇱 qosmi.nl),
    puis quelques hashtags FR + NL ;
  - heure : « tiktok.heure » de config/social.json (19:00, heure de Bruxelles), programmée d'avance chez Zernio ;
  - mention « Ta marque » (contenu commercial de Qosmi), exigée par TikTok pour une marque qui parle de ses produits.
Rien n'est publié tant que « tiktok.actif » n'est pas true (Amine valide d'abord les premiers posts).

  python3 scripts/social_tiktok.py            → programme chez Zernio les jours libres (aujourd'hui + « jours_avance »)
  python3 scripts/social_tiktok.py --essai    → affiche les prochains posts (légende, visuels), sans rien envoyer
  python3 scripts/social_tiktok.py --brouillon → envoie le prochain post en BROUILLON dans la boîte TikTok d'Amine
                                                 (non public : pour voir le rendu dans l'appli)
  python3 scripts/social_tiktok.py --infos    → droits du compte TikTok (niveaux de confidentialité permis…)
Historique : social/tiktok.json (sauvegardé par le workflow social.yml)."""
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import social_publier as sp  # noqa: E402

CFG = sp.CFG.get("tiktok") or {}
ETAT = os.path.join(sp.RACINE, "social", "tiktok.json")
SITES = "🇧🇪 qosmi.be · 🇫🇷 qosmi.fr · 🇳🇱 qosmi.nl"
TAGS_FIXES = ["#parfum", "#parfumtok", "#perfumetok", "#belgique", "#france", "#nederland", "#qosmi"]


def lire_etat():
    try:
        return json.load(open(ETAT, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ecrire_etat(e):
    with open(ETAT, "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1, sort_keys=True)


def compte_tiktok(cle):
    d = sp.zernio("GET", "/accounts", cle)
    for a in (d if isinstance(d, list) else (d.get("accounts") or d.get("data") or [])):
        if (a.get("platform") or "").lower() == "tiktok" and a.get("isActive", True) is not False:
            prof = a.get("profileId")
            return a.get("_id") or a.get("id"), (prof.get("_id") if isinstance(prof, dict) else prof)
    raise SystemExit("Aucun compte TikTok relié dans Zernio.")


def publication_du_jour(jour, insta, lot):
    """La publication Instagram du soir de ce jour (sinon celle de midi) ; à défaut, celle prévue au calendrier."""
    par_id = {p["id"]: p for p in lot}
    for creneau in ("18:30", "12:30"):
        for pid, v in insta.items():
            if v.get("date") == jour and v.get("creneau") == creneau and not v.get("test") and pid in par_id:
                return par_id[pid]
    prevues = sorted((p for p in lot if p.get("iso") == jour), key=lambda p: sp.creneau(p), reverse=True)
    return prevues[0] if prevues else None


def nettoyer(t):
    t = re.sub(r"(?i)\s*(glisse|swipe|swipe naar links)\s*👉", "", t or "")
    t = re.sub(r"(?im)^.*(lien en bio|link in bio).*$", "", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def tags_du_texte(t):
    """Lignes faites uniquement de hashtags (lot 1 : les hashtags sont dans le texte)."""
    return " ".join(l.strip() for l in (t or "").splitlines() if l.strip() and all(w.startswith("#") for w in l.split()))


def sans_tags(t):
    return "\n".join(l for l in (t or "").splitlines()
                     if not (l.strip() and all(w.startswith("#") for w in l.split()))).strip()


def hashtags(p):
    tags = []
    for src in (p.get("tags"), p.get("tags_nl"), tags_du_texte(p.get("txt")), tags_du_texte(p.get("txt_nl"))):
        for t in (src or "").split():
            if t.startswith("#") and t.lower() not in [x.lower() for x in tags] and t.lower() != "#parfumtiktok":
                tags.append(t)
    tags = [t for t in tags if t.lower() not in [x.lower() for x in TAGS_FIXES]][:4]
    return " ".join(tags + TAGS_FIXES)


def legende(p):
    fr, nl = nettoyer(sans_tags(p.get("txt"))), nettoyer(sans_tags(p.get("txt_nl")))
    morceaux = [fr, "🇳🇱 " + nl if nl else "🇳🇱 Echte parfums, levering in Nederland en België: qosmi.nl"]
    morceaux += [SITES, hashtags(p)]
    return "\n\n".join(m for m in morceaux if m)


def titre(p):
    t = p.get("titre") or p.get("titre_nl") or "Qosmi"
    return t[:90]


def corps_post(p, urls, compte, prof, cible, maintenant, brouillon=False):
    reglages = {"privacy_level": "PUBLIC_TO_EVERYONE", "allow_comment": True, "media_type": "photo",
                "photo_cover_index": 0, "description": legende(p), "auto_add_music": True,
                "content_preview_confirmed": True, "express_consent_given": True,
                "commercialContentType": "brand_organic", "isBrandOrganicPost": True}
    if brouillon:
        reglages["draft"] = True
    corps = {"content": titre(p), "platforms": [{"platform": "tiktok", "accountId": compte}],
             "mediaItems": [{"type": "image", "url": u} for u in urls[:35]], "tiktokSettings": reglages}
    if prof:
        corps["profileId"] = prof
    if not brouillon and cible > maintenant + dt.timedelta(minutes=2):
        corps["scheduledFor"] = cible.isoformat(timespec="seconds")
        corps["timezone"] = sp.CFG.get("fuseau", "Europe/Brussels")
    else:
        corps["publishNow"] = True
    return corps


def prochains(etat, insta, lot, tz, maintenant, nb):
    hm = CFG.get("heure", "19:00")
    h, m = map(int, hm.split(":"))
    deja = {v.get("source") for v in etat.values()}
    out = []
    for d in range(0, 30):
        jour = (maintenant + dt.timedelta(days=d)).date()
        cible = dt.datetime.combine(jour, dt.time(h, m), tzinfo=tz)
        if cible < maintenant + dt.timedelta(minutes=10) or jour.isoformat() in etat:
            continue
        p = publication_du_jour(jour.isoformat(), insta, lot)
        if not p or p["id"] in deja:
            continue
        out.append((jour.isoformat(), cible, p))
        deja.add(p["id"])
        if len(out) >= nb:
            break
    return out


def main():
    tz = ZoneInfo(sp.CFG.get("fuseau", "Europe/Brussels"))
    maintenant = dt.datetime.now(tz)
    cle = os.environ.get("ZERNIO_API_KEY", "").strip()
    etat, insta, lot = lire_etat(), sp.lire_etat(), sp.charger_lots()
    if "--infos" in sys.argv:
        compte, _ = compte_tiktok(cle)
        print(json.dumps(sp.zernio("GET", "/accounts/%s/tiktok/creator-info?mediaType=photo" % compte, cle),
                         ensure_ascii=False, indent=1)[:3000])
        return
    if "--essai" in sys.argv:
        for jour, cible, p in prochains(etat, insta, lot, tz, maintenant, int(CFG.get("essai_nb", 4))):
            print("=" * 70)
            print("%s %s — %s (%d visuel(s) : %s)" % (jour, cible.strftime("%H:%M"), p["id"], len(p["img"]), ", ".join(p["img"])))
            print("TITRE : " + titre(p))
            print(legende(p))
        return
    if not cle:
        raise SystemExit("ZERNIO_API_KEY absent : rien sur TikTok.")
    compte, prof = compte_tiktok(cle)
    if "--brouillon" in sys.argv:
        jour, cible, p = prochains(etat, insta, lot, tz, maintenant, 1)[0]
        r = sp.zernio("POST", "/posts", cle, corps_post(p, sp.urls_publiques(p), compte, prof, cible, maintenant, brouillon=True))
        post = r.get("post", r) if isinstance(r, dict) else {}
        print("Brouillon envoyé dans la boîte TikTok : %s (%s) — Zernio %s, statut %s"
              % (p["id"], p["titre"], post.get("_id") or post.get("id"), post.get("status")))
        return
    if not CFG.get("actif"):
        print("TikTok : robot pas encore activé (config/social.json → tiktok.actif).")
        return
    for jour, cible, p in prochains(etat, insta, lot, tz, maintenant, int(CFG.get("jours_avance", 2)) + 1):
        if cible > maintenant + dt.timedelta(days=int(CFG.get("jours_avance", 2)) + 1):
            break
        corps = corps_post(p, sp.urls_publiques(p), compte, prof, cible, maintenant)
        try:
            r = sp.zernio("POST", "/posts", cle, corps)
        except RuntimeError as ex:
            if " 409 " not in str(ex):
                print("TikTok %s : ÉCHEC %s" % (jour, ex), flush=True)
                continue
            # 30/11/2026 : Zernio refuse un contenu identique dans les 24 h (ex. : le brouillon de test) → légende à peine différente
            corps["tiktokSettings"]["description"] += " #parfumtiktok"
            corps["content"] = (corps["content"][:88] + " ✨")
            try:
                r = sp.zernio("POST", "/posts", cle, corps)
            except RuntimeError as ex2:
                print("TikTok %s : ÉCHEC %s" % (jour, ex2), flush=True)
                continue
        post = r.get("post", r) if isinstance(r, dict) else {}
        etat[jour] = {"source": p["id"], "zernio": post.get("_id") or post.get("id"),
                      "programme": cible.isoformat(timespec="seconds"), "statut": post.get("status")}
        ecrire_etat(etat)
        print("TikTok %s %s : %s — %s (%s)" % (jour, cible.strftime("%H:%M"), p["id"], p["titre"], post.get("status")), flush=True)


if __name__ == "__main__":
    main()
