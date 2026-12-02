#!/usr/bin/env python3
"""Sonde (02/12/2026) : les sites de notes répondent-ils depuis le serveur GitHub ? Affiche code HTTP + titre, rien d'autre."""
import re, urllib.request
for u in ["https://fragranceindex.ai/perfumes/carolina-herrera-212-vip-men",
          "https://fragranceindex.ai/api/perfumes/carolina-herrera-212-vip-men",
          "https://www.fragrantica.com/perfume/Carolina-Herrera/212-VIP-Men-6519.html",
          "https://www.parfumo.com/Perfumes/Carolina_Herrera/212_VIP_Men",
          "https://www.notino.be/carolina-herrera/212-vip-men-eau-de-toilette-pour-homme/"]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
                                                                     "Accept": "text/html,application/json", "Accept-Language": "en"}), timeout=30)
        t = r.read().decode("utf-8", "replace"); code = r.status
    except urllib.error.HTTPError as e:
        t = e.read().decode("utf-8", "replace"); code = e.code
    except Exception as e:
        t, code = "", str(e)[:80]
    titre = re.search(r"<title[^>]*>([^<]{0,90})", t)
    print(code, len(t), (titre.group(1).strip() if titre else t[:90].replace("\n", " ")), "| notes" if re.search(r"(?i)top notes|heart notes|base notes|Kopnoten|notes de tête", t) else "", "|", u.split("/")[2])
