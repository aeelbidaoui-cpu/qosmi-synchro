#!/usr/bin/env python3
"""Envoie une vidéo mp4 dans Contenu → Fichiers comme fichier simple (FILE), sans conversion par Shopify (29/11/2026).
Shopify ramène les vidéos (type VIDEO) à 1080 px de haut : une vidéo portrait 1080x1920 devient 606x1080, floue sur téléphone.
Servie comme fichier simple, elle reste en 1080x1920 ; le thème la lit via le réglage video_mobile_leger de qk-hero.
Usage : FICHE=<nom dans assets/hero> NOM=<nom dans Shopify> python scripts/video_brute.py"""
import os, sys, time, urllib.request, uuid

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)


def main():
    from shopify_api import Shopify
    s = Shopify()
    src = os.environ.get("FICHE") or "qosmi-hero-notes-mobile.mp4"
    nom = os.environ.get("NOM") or src.replace(".mp4", "-hd.mp4")
    q = "query($q: String!) { files(first: 5, query: $q) { nodes { __typename ... on GenericFile { id url fileStatus } ... on Video { id fileStatus } } } }"
    for x in s.gql(q, {"q": "filename:%s" % nom})["files"]["nodes"]:
        if x.get("url"):
            print("DÉJÀ LÀ :", x["url"])
            return
    donnees = open(os.path.join(os.path.dirname(ICI), "assets", "hero", src), "rb").read()
    r = s.gql("""mutation($i: [StagedUploadInput!]!) { stagedUploadsCreate(input: $i) { stagedTargets { url resourceUrl parameters { name value } } userErrors { message } } }""",
              {"i": [{"resource": "FILE", "filename": nom, "mimeType": "video/mp4", "httpMethod": "POST", "fileSize": str(len(donnees))}]})["stagedUploadsCreate"]
    if r["userErrors"]:
        sys.exit("stagedUploadsCreate : %s" % r["userErrors"])
    cible = r["stagedTargets"][0]
    limite = "----qosmi" + uuid.uuid4().hex
    corps = b"".join(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (limite, p["name"], p["value"])).encode()
                     for p in cible["parameters"])
    corps += ("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\nContent-Type: video/mp4\r\n\r\n" % (limite, nom)).encode()
    corps += donnees + ("\r\n--%s--\r\n" % limite).encode()
    urllib.request.urlopen(urllib.request.Request(cible["url"], data=corps, method="POST",
                                                  headers={"Content-Type": "multipart/form-data; boundary=" + limite}), timeout=300).read()
    f = s.gql("""mutation($f: [FileCreateInput!]!) { fileCreate(files: $f) { files { id __typename } userErrors { message } } }""",
              {"f": [{"originalSource": cible["resourceUrl"], "contentType": "FILE", "filename": nom, "alt": "Qosmi"}]})["fileCreate"]
    if f["userErrors"]:
        sys.exit("fileCreate : %s" % f["userErrors"])
    fid = f["files"][0]["id"]
    print("créé :", fid, f["files"][0]["__typename"])
    for _ in range(40):
        time.sleep(4)
        n = s.gql("query($id: ID!) { node(id: $id) { __typename ... on GenericFile { url fileStatus } ... on Video { fileStatus } } }", {"id": fid})["node"]
        if n.get("fileStatus") in ("READY", "FAILED"):
            print("ÉTAT :", n.get("fileStatus"), "URL :", n.get("url"))
            break


if __name__ == "__main__":
    main()
