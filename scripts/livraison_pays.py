#!/usr/bin/env python3
"""Pays livrés (04/12/2026, Amine : « on arrête de livrer l'Espagne, le Portugal, l'Italie, l'Allemagne et la Pologne »).
09/12/2026 (Amine) : « Belgique seulement » — Pays-Bas, Luxembourg et France arrêtés aussi (bpost refuse le parfum hors de Belgique).
--essai : montre les zones de livraison (pays + tarifs) et les marchés Shopify, sans rien changer.
Sans --essai : retire ces pays des zones de livraison (zone supprimée si elle ne contient que ces pays)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify

ARRET = {"ES", "PT", "IT", "DE", "PL", "NL", "LU", "FR"}  # 09/12/2026 (Amine) : Belgique seulement (bpost à domicile)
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

# Les pays hors Belgique sont servis par les marchés Shopify (un marché par pays) : on désactive les 5 marchés.
NOMS = {"ES": "Espagne", "PT": "Portugal", "IT": "Italie", "DE": "Allemagne", "PL": "Pologne", "NL": "Pays-Bas", "LU": "Luxembourg", "FR": "France"}
mk = s.gql("""{ markets(first: 20) { nodes { id name status regions(first: 5) { nodes { ... on MarketRegionCountry { code } } } } } }""")["markets"]["nodes"]
for m in mk:
    codes = {r.get("code") for r in m["regions"]["nodes"]}
    if not codes or not codes <= ARRET:
        continue
    r = s.gql("""mutation($id: ID!, $i: MarketUpdateInput!) { marketUpdate(id: $id, input: $i) { market { name status } userErrors { field message } } }""",
              {"id": m["id"], "i": {"status": "DRAFT"}})["marketUpdate"]
    print("Marché %s : %s" % (m["name"], r["userErrors"] or r["market"]["status"]))
print("Pays livrables (shop) :", ",".join(s.gql("{ shop { shipsToCountries } }")["shop"]["shipsToCountries"]))
