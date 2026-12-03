#!/usr/bin/env python3
"""Photos en double sur les fiches (03/12/2026, Amine : « pourquoi ya ce bug, règle-moi ça et vérifie tout le reste »).
157 fiches avaient la même photo deux fois (3 images ou plus → diaporama avec flèches sur les cartes). On compare le contenu
(petite version 120 px, empreinte SHA-1) des images de chaque fiche active ; à contenu identique on garde la première
(ou celle liée à un format) et on retire les autres. La pyramide n'est jamais touchée.
  python3 scripts/photos_doublons.py --essai   → compte seulement
  python3 scripts/photos_doublons.py           → retire les doublons
Le journal n'affiche que des comptes et des adresses de fiches."""
import hashlib, os, sys, urllib.request, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shopify_api import Shopify

ESSAI = "--essai" in sys.argv
Q = """query($a: String) { products(first: 100, after: $a, query: "status:active") { pageInfo { hasNextPage endCursor }
  nodes { id handle media(first: 20) { nodes { id ... on MediaImage { image { url width height } } } }
  variants(first: 50) { nodes { media(first: 1) { nodes { id } } } } } } }"""


def empreinte(url):
    u = url + ("&" if "?" in url else "?") + "width=120"
    for _ in range(3):
        try:
            return hashlib.sha1(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()).hexdigest()
        except Exception:
            pass
    return None


s = Shopify()
a, n = None, collections.Counter()
while True:
    d = s.gql(Q, {"a": a})["products"]
    for p in d["nodes"]:
        n["fiches"] += 1
        ims = [m for m in p["media"]["nodes"] if m.get("image")]
        autres = [m for m in ims if "/pyramide-" not in m["image"]["url"]]
        tailles = collections.Counter((m["image"]["width"], m["image"]["height"]) for m in autres)
        if len(autres) < 2 or max(tailles.values()) < 2:
            continue
        lies = {mm["id"] for v in p["variants"]["nodes"] for mm in v["media"]["nodes"]}
        vus, retirer = {}, []
        for m in autres:
            if tailles[(m["image"]["width"], m["image"]["height"])] < 2:
                continue
            h = empreinte(m["image"]["url"])
            if not h:
                n["empreinte impossible"] += 1
                continue
            if h in vus:
                garde = vus[h]
                if m["id"] in lies and garde["id"] not in lies:  # garder celle liée à un format
                    retirer.append(garde["id"]); vus[h] = m
                else:
                    retirer.append(m["id"])
            else:
                vus[h] = m
        if retirer:
            n["fiches avec doublon"] += 1
            n["photos en double"] += len(retirer)
            print("doublon :", p["handle"], "·", len(retirer), "photo(s)")
            if not ESSAI:
                r = s.gql("mutation($id: ID!, $m: [ID!]!) { productDeleteMedia(productId: $id, mediaIds: $m) { deletedMediaIds mediaUserErrors { message } } }",
                          {"id": p["id"], "m": retirer})["productDeleteMedia"]
                if r["mediaUserErrors"]:
                    n["erreurs"] += 1
                    print("   erreur :", r["mediaUserErrors"])
                else:
                    n["photos retirées"] += len(r["deletedMediaIds"] or [])
    if not d["pageInfo"]["hasNextPage"]:
        break
    a = d["pageInfo"]["endCursor"]
print("Bilan photos en double :", ", ".join("%s %d" % kv for kv in n.items()), "(essai)" if ESSAI else "")
