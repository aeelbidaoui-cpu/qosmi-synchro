#!/usr/bin/env python3
"""Après photos_cadre.py (PHOTOS_G4) : ajoute les nouvelles photos recadrées du 4e grossiste à config/photos_cadrees_g4.json
et les met dans config/photos_a_poser.json (copie de travail, jamais poussée) pour que --photos-marques ne pose qu'elles.
Affiche le nombre de nouvelles photos ; code 0 toujours. 02/12/2026 (Amine : « oui je veux », une fois par jour)."""
import json, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
neuf_ch = os.path.join(R, "rapports", "theme", "photos_cadrees_g4.json")
conf_ch = os.path.join(R, "config", "photos_cadrees_g4.json")
conf = json.load(open(conf_ch, encoding="utf-8")) if os.path.exists(conf_ch) else {"par_cle": {}}
neuf = json.load(open(neuf_ch, encoding="utf-8"))["par_cle"] if os.path.exists(neuf_ch) else {}
nouvelles = {k: v for k, v in neuf.items() if conf["par_cle"].get(k) != v}
conf["par_cle"].update(nouvelles)
json.dump(conf, open(conf_ch, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
a_ch = os.path.join(R, "config", "photos_a_poser.json")
a = json.load(open(a_ch, encoding="utf-8")) if os.path.exists(a_ch) else {}
a["urls"] = sorted(set(nouvelles.values()))
json.dump(a, open(a_ch, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("Nouvelles photos recadrées du 4e grossiste : %d" % len(nouvelles))
open(os.path.join(R, "rapports", "g4_nouvelles.txt"), "w").write(str(len(nouvelles)))
