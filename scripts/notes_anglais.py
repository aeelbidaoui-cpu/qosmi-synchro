#!/usr/bin/env python3
"""Notes en anglais pour la pyramide (02/12/2026, Amine : « la pyramide tu peux la mettre en anglais pour toutes les images »).
Les notes des fiches sont rangées en français : on remonte à l'anglais par la table de scripts/notes_traductions.py
(anglais → français), complétée ici des notes françaises qui n'y figurent pas. Note inconnue : laissée telle quelle."""
from notes_traductions import T

EN_EN_PLUS = {
    "poivre rose": "pink pepper", "noix de muscade": "nutmeg", "muscs blancs": "white musk", "note marine": "marine notes",
    "bois ambrés": "amber woods", "nagarmotha": "nagarmotha", "notes d'agrumes": "citrus notes", "praline": "praline",
    "feuilles de violette": "violet leaves", "note salée": "salty notes", "tiaré": "tiare flower", "bois de santal": "sandalwood",
    "fruits tropicaux": "tropical fruits", "baume": "balsam", "accord cachemire": "cashmere accord", "bois de cèdre": "cedarwood",
    "lys de la madone": "madonna lily", "limette": "lime", "graine d'ambrette": "ambrette seed", "ambrocénide": "ambrocenide",
    "ambrettolide": "ambrettolide", "accord marin": "marine accord", "bourgeon de cassis": "blackcurrant bud",
    "note ozonique": "ozonic notes", "fève tonka torréfiée": "roasted tonka bean", "ambrofix": "ambrofix",
    "patchouli indien": "indian patchouli", "bois balsamique": "balsamic wood", "cade": "cade", "pitaya": "dragon fruit",
    "accord cuir": "leather accord", "pomelo": "pomelo", "accord chicha à la pomme": "apple shisha accord",
    "graines de piment": "pimento seeds", "poussière d'étoile": "stardust", "accord floral": "floral accord",
    "santal indien": "indian sandalwood", "s'mores à la fraise": "strawberry s'mores", "thé rooibos": "rooibos tea",
    "musc naturel": "natural musk", "accord peau": "skin accord", "pomarose": "pomarose", "bois d'olivier": "olive wood",
    "thé fumé": "smoked tea", "fraise des bois": "wild strawberry", "pamplemousse rouge": "red grapefruit",
    "feuille de vigne": "vine leaf", "aquozone": "aquozone", "accord ambre minéral": "mineral amber accord", "lin": "linen",
    "jasmin grandiflorum": "jasmine grandiflorum", "gingembre de madagascar": "madagascar ginger", "poivre de timur": "timut pepper",
    "fruits méditerranéens": "mediterranean fruits", "fleur de chocolat": "chocolate flower", "sirop de griotte": "sour cherry syrup",
    "rose turque": "turkish rose", "gaïac": "guaiac wood", "kulfi": "kulfi", "truffe noire": "black truffle", "prune noire": "black plum",
    "vanille salée": "salted vanilla", "camomille romaine": "roman chamomile", "oliban (encens)": "olibanum", "accord cola": "cola accord",
    "accord lacté": "milky accord", "sclarène": "sclarene", "lait chaud": "warm milk", "ambrox": "ambrox",
    "feuille de géranium rosat": "rose geranium leaf", "seringa": "mock orange", "cédrat main de bouddha": "buddha's hand citron",
    "bois de cabreuva": "cabreuva wood", "tabac blond": "blond tobacco", "kaki": "persimmon", "oud du vietnam": "vietnamese oud",
    "pin de sibérie": "siberian pine", "muscone": "muscone", "bois de teck": "teak wood", "orange amère confite": "candied bitter orange",
    "grain de café": "coffee bean", "feuille de cassis": "blackcurrant leaf", "cetalox": "cetalox", "crème chantilly": "whipped cream",
    "accord ananas": "pineapple accord", "bouleau fumé": "smoked birch", "santal du sri lanka": "sri lankan sandalwood",
    "baie rose": "pink pepper", "patchouli ambré": "amber patchouli", "notes ambrées-cèdre": "amber cedar notes",
    "notes boisées musquées": "musky woody notes", "santal de nouvelle-calédonie": "new caledonian sandalwood",
    "absolu de géranium": "geranium absolute", "accord boisé": "woody accord", "vanille tahitensis": "tahitian vanilla",
    "passiflore": "passionflower", "bellini": "bellini", "feuille d'oranger": "orange leaf",
    "fleur de cerisier du japon": "japanese cherry blossom", "orme": "elm",
}

INVERSE = {}
for en, (fr, _nl) in T.items():
    INVERSE.setdefault(fr.lower(), en)
INVERSE.update(EN_EN_PLUS)

PETITS = {"of", "de", "and", "with", "the", "à", "d'"}


def anglais(note_fr):
    n = (note_fr or "").strip()
    en = INVERSE.get(n.lower().replace("’", "'"))
    if not en:
        return n[:1].upper() + n[1:]
    return " ".join(w if (i and w in PETITS) else w[:1].upper() + w[1:] for i, w in enumerate(en.split()))


TYPES = [("eau de parfum", "Eau de Parfum"), ("eau de toilette", "Eau de Toilette"), ("eau de cologne", "Eau de Cologne"),
         ("extrait de parfum", "Extrait de Parfum"), ("eau fraîche", "Eau Fraîche"), ("parfum", "Parfum"), ("extrait", "Extrait"),
         ("elixir", "Elixir"), ("coffret", "Gift set")]


def type_anglais(typ):
    """« Eau de Parfum mixte » → « Eau de Parfum · Unisex » ; « pour homme » → « for men » ; « coffret » → « Gift set »."""
    t = (typ or "").strip()
    bas = t.lower()
    debut = next((en for fr, en in TYPES if bas.startswith(fr)), t.split(" pour ")[0].replace(" mixte", "").strip())
    genre = "Unisex" if "mixte" in bas else "For men" if "pour homme" in bas else "For women" if "pour femme" in bas else ""
    return "%s · %s" % (debut, genre) if genre and debut else (debut or genre)
