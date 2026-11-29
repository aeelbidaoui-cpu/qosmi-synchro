#!/usr/bin/env python3
"""D'où viennent les clients d'une commande (lecture seule). 29/11/2026 (Amine, commande #1006 : « d'où elle a trouvé le site
la cliente ? »). Variable COMMANDES : « #1006 ; #1005 » ; vide = les 15 dernières commandes.
Le dépôt est public : on n'affiche ni nom, ni e-mail, ni adresse, seulement la provenance (source, site d'origine, page
d'arrivée sans paramètres, UTM, code promo) — ce que Shopify appelle le « parcours client »."""
import os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify
s = Shopify()
V = "source sourceType sourceDescription referrerUrl landingPage occurredAt utmParameters { source medium campaign content term }"
Q = """query($q: String, $n: Int!) { orders(first: $n, reverse: true, sortKey: CREATED_AT, query: $q) { nodes {
  name createdAt sourceName discountCodes app { name } shippingAddress { countryCodeV2 city }
  customerJourneySummary { ready daysToConversion momentsCount { count } customerOrderIndex
    firstVisit { %s } lastVisit { %s } } } } }""" % (V, V)


def court(u):
    if not u:
        return "-"
    p = urllib.parse.urlparse(u)
    return (p.netloc + p.path)[:90] + (" (+ paramètres : %s)" % ",".join(sorted(urllib.parse.parse_qs(p.query))[:6]) if p.query else "")


def visite(nom, v):
    if not v:
        return "  %s : aucune donnée" % nom
    u = v.get("utmParameters") or {}
    utm = " · ".join("%s=%s" % (k, u[k]) for k in ("source", "medium", "campaign", "content") if u.get(k))
    return ("  %s (%s) : source %s [%s]%s\n      venant de : %s\n      page d'arrivée : %s%s"
            % (nom, (v.get("occurredAt") or "")[:16].replace("T", " "), v.get("source") or "?", v.get("sourceType") or "?",
               (" — " + v["sourceDescription"]) if v.get("sourceDescription") else "", court(v.get("referrerUrl")),
               court(v.get("landingPage")), ("\n      UTM : " + utm) if utm else ""))


noms = [x.strip().lstrip("#") for x in (os.environ.get("COMMANDES") or "").replace(",", ";").split(";") if x.strip()]
q = " OR ".join("name:%s" % n for n in noms) if noms else None
for o in s.gql(Q, {"q": q, "n": max(len(noms), 15) if noms else 15})["orders"]["nodes"]:
    j = o.get("customerJourneySummary") or {}
    print("%s du %s · canal %s%s · codes : %s · pays %s · %s-e commande du client"
          % (o["name"], o["createdAt"][:16].replace("T", " "), o.get("sourceName"), (" / " + o["app"]["name"]) if o.get("app") else "",
             ", ".join(o.get("discountCodes") or []) or "aucun", (o.get("shippingAddress") or {}).get("countryCodeV2", "?"),
             j.get("customerOrderIndex") or "?"))
    if not j or not j.get("ready"):
        print("  parcours pas encore calculé par Shopify (réessayer plus tard)")
    else:
        print("  %s visite(s) avant d'acheter, %s jour(s) entre la 1re visite et l'achat" % ((j.get("momentsCount") or {}).get("count"), j.get("daysToConversion")))
    print(visite("1re visite", j.get("firstVisit")))
    print(visite("dernière visite", j.get("lastVisit")))
