#!/usr/bin/env python3
"""Page « Marques » toujours à jour (01/12/2026, Amine : « pourquoi cette liste n'est pas à jour ??? »).
1. seo_marques.main() : une page (collection) pour chaque marque de la sélection qui a des parfums en ligne ;
2. site_theme.page_marques() : la page /pages/marques réécrite avec ces marques, de A à Z.
Lancé chaque jour par synchro.yml (passage de 3 h 17 UTC) et à la main par theme.yml (action page-marques)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seo_marques  # noqa: E402
import site_theme  # noqa: E402
from shopify_api import Shopify  # noqa: E402

seo_marques.main()
site_theme.page_marques(Shopify())
