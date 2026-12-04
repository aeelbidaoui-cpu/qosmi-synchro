#!/usr/bin/env python3
"""Pays livrés (04/12/2026, Amine : « on arrête de livrer l'Espagne, le Portugal, l'Italie, l'Allemagne et la Pologne »).
--essai : montre les zones de livraison (pays + tarifs) et les marchés Shopify, sans rien changer.
Sans --essai : retire ces pays des zones de livraison (zone supprimée si elle ne contient que ces pays)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify

ARRET = {"ES", "PT", "IT", "DE", "PL"}
ESSAI = "--essai" in sys.argv or os.environ.get("ESSAI") in ("true", "oui", "1")
s = Shopify()
LIRE = """{ deliveryProfiles(first: 10) { nodes { id name
  profileLocationGroups { locationGroup { id } locationGroupZones(first: 50) { nodes {
    zone { id name countries { code { countryCode restOfWorld } } }
    methodDefinitions(first: 50) { nodes { name active rateProvider { ... on DeliveryRateDefinition { price { amount } } } } } } } } } } }"""
profils = s.gql(LIRE)["deliveryProfiles"]["nodes"]
for p in profils:
    print("== Profil :", p["name"])
    for g in p["profileLocationGroups"]:
        for z in g["locationGroupZones"]["nodes"]:
            pays = [c["code"]["countryCode"] or "RESTE" for c in z["zone"]["countries"]]
            tarifs = ", ".join("%s %s€%s" % (m["name"], (m.get("rateProvider") or {}).get("price", {}).get("amount", "?"), "" if m["active"] else " (inactif)")
                               for m in z["methodDefinitions"]["nodes"])
            print("   zone %s : %s | %s" % (z["zone"]["name"], ",".join(pays), tarifs))
try:
    mk = s.gql("""{ markets(first: 20) { nodes { name enabled regions(first: 60) { nodes { name ... on MarketRegionCountry { code } } } } } }""")["markets"]["nodes"]
    for m in mk:
        print("== Marché %s (%s) : %s" % (m["name"], "actif" if m["enabled"] else "inactif", ",".join(r.get("code") or r["name"] for r in m["regions"]["nodes"])))
except Exception as e:
    print("Marchés illisibles :", str(e)[:200])
try:
    print("Pays livrables (shop) :", ",".join(s.gql("{ shop { shipsToCountries } }")["shop"]["shipsToCountries"]))
    raw = s.gql("""{ deliveryProfiles(first: 20) { nodes { name default profileItems(first: 1) { nodes { id } }
      profileLocationGroups { locationGroup { id locations(first: 5) { nodes { name } } } countriesInAnyZone { country { code { countryCode } } zone } } } } }""")
    print(json.dumps(raw, ensure_ascii=False)[:3000])
except Exception as e:
    print("lecture brute :", str(e)[:300])
if ESSAI:
    sys.exit(0)

ECRIRE = """mutation($id: ID!, $profile: DeliveryProfileInput!) {
  deliveryProfileUpdate(id: $id, profile: $profile) { profile { id } userErrors { field message } } }"""
for p in profils:
    a_suppr, a_maj = [], []
    for g in p["profileLocationGroups"]:
        for z in g["locationGroupZones"]["nodes"]:
            pays = [c["code"]["countryCode"] for c in z["zone"]["countries"]]
            if not pays or not (set(pays) & ARRET):
                continue
            garde = [c for c in pays if c and c not in ARRET]
            if not garde:
                a_suppr.append(z["zone"]["id"]); print("   zone supprimée :", z["zone"]["name"], pays)
            else:
                a_maj.append((g["locationGroup"]["id"], z["zone"]["id"], z["zone"]["name"], garde, sorted(set(pays) & ARRET)))
    if a_suppr:
        r = s.gql(ECRIRE, {"id": p["id"], "profile": {"zonesToDelete": a_suppr}})["deliveryProfileUpdate"]
        if r["userErrors"]: sys.exit("REFUS : " + json.dumps(r["userErrors"], ensure_ascii=False))
    for gid, zid, nom, garde, retires in a_maj:
        # une zone mixte : on la vide des pays arrêtés en la recréant avec les pays gardés
        sys.exit("Zone mixte %s (%s + %s) : à traiter à part" % (nom, garde, retires))
etat = s.gql(LIRE)["deliveryProfiles"]["nodes"]
reste = sorted({c["code"]["countryCode"] for p in etat for g in p["profileLocationGroups"] for z in g["locationGroupZones"]["nodes"] for c in z["zone"]["countries"]} - {None})
print("Pays encore livrés :", ",".join(reste))
