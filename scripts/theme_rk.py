"""Qosmi « façon Riklis Karto » (demande d'Amine du 07/11/2026) appliqué au thème d'aperçu.

construire(fichiers, marques) reçoit le contenu actuel des fichiers du thème d'aperçu et renvoie
(fichiers_liquid_et_css, fichiers_json) à envoyer, dans cet ordre (les sections doivent exister avant les modèles).
Les sections et la feuille de style propres à Qosmi sont dans theme_rk/ (préfixe qk-).
"""
import copy, json, os, re

# 03/12/2026 (Amine : « cache tous les délais de livraison partout du site », les clients ne sont pas contents des délais) :
# plus aucune date ni durée de livraison affichée (fiche, données Google). Remettre True quand les délais seront revus.
AFFICHER_DELAIS = False
# 05/12/2026 (Amine : « annonce clairement sur les fiches des produits les délais [...] tu écris maximum le ... ») :
# la fiche affiche la date de livraison AU PLUS TARD (pas de fourchette). Délais larges, calcul du 05/12 (colis SoleLuna
# du 30/11 : facture +2 j, transport 64 h). Données Google : toujours sans durée (AFFICHER_DELAIS).
AFFICHER_DATE_FICHE = True

ICI = os.path.dirname(os.path.abspath(__file__))
DOSSIER = os.path.join(os.path.dirname(ICI), "theme_rk")
FICHIERS = ["layout/theme.liquid", "templates/index.json", "templates/product.json", "templates/collection.json",
            "templates/search.json", "sections/header-group.json", "sections/footer-group.json", "templates/cart.json",
            "sections/main-collection.liquid", "sections/search-results.liquid", "snippets/predictive-search-products-list.liquid"]
OPTIONNELS = ["snippets/meta-tags.liquid",  # 09/11/2026 : titre Google de l'accueil FR (lu s'il existe)
              "sections/header.liquid", "sections/product-information.liquid", "sections/main-blog-post.liquid",  # 26/11/2026 : audit SEO (H1, données structurées)
              "snippets/product-media.liquid"]  # 26/11/2026 : vitesse (photo de fiche plus petite sur téléphone)

# 26/11/2026 (audit SEO) : données produit de Shopify corrigées à l'affichage : https au lieu de http, @id absolus, état neuf et
# vendeur sur chaque offre, tailles (variesBy), et sans le paragraphe « Dans le même esprit » (liens vers d'autres parfums)
# 29/11/2026 (Amine : « oui vasy ») : frais et délais de livraison (point relais, 9 pays) sur chaque offre, repris de la page
# /pages/livraison : préparation 2-3 jours + transport → BE 6-7, NL/LU/FR 8-9, ES/PT/IT/DE/PL 9-11 jours. À changer si les tarifs changent.
QK_PRODUIT_LD = ("{%- comment -%}qk-produit-ld{%- endcomment -%}"
    "{%- capture qk_sd -%}{{ closest.product | structured_data }}{%- endcapture -%}"
    "{%- capture qk_id -%}\"@id\":\"{{ request.origin | replace: '/', '\\/' }}\\/{%- endcapture -%}"
    "{%- assign qk_sd = qk_sd | replace: 'http:\\/\\/schema.org\\/', 'https:\\/\\/schema.org\\/' | replace: '\"@id\":\"\\/', qk_id"
    " | replace: '\"@type\":\"Offer\",', '\"@type\":\"Offer\",\"itemCondition\":\"https:\\/\\/schema.org\\/NewCondition\",\"seller\":{\"@id\":\"https:\\/\\/qosmi.be\\/#org\"},\"hasMerchantReturnPolicy\":{\"@id\":\"https:\\/\\/qosmi.be\\/#retours\"},\"shippingDetails\":[{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"0\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"BE\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":4,\"maxValue\":4,\"unitCode\":\"DAY\"}}},{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"0\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"NL\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":6,\"maxValue\":6,\"unitCode\":\"DAY\"}}},{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"0\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"LU\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":6,\"maxValue\":6,\"unitCode\":\"DAY\"}}},{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"0\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"FR\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":6,\"maxValue\":6,\"unitCode\":\"DAY\"}}},{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"5.95\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"ES\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":7,\"maxValue\":8,\"unitCode\":\"DAY\"}}},{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"5.95\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"PT\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":7,\"maxValue\":8,\"unitCode\":\"DAY\"}}},{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"5.95\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"IT\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":7,\"maxValue\":8,\"unitCode\":\"DAY\"}}},{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"7.95\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"DE\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":7,\"maxValue\":8,\"unitCode\":\"DAY\"}}},{\"@type\":\"OfferShippingDetails\",\"shippingRate\":{\"@type\":\"MonetaryAmount\",\"value\":\"7.95\",\"currency\":\"EUR\"},\"shippingDestination\":{\"@type\":\"DefinedRegion\",\"addressCountry\":\"PL\"},\"deliveryTime\":{\"@type\":\"ShippingDeliveryTime\",\"handlingTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":2,\"maxValue\":3,\"unitCode\":\"DAY\"},\"transitTime\":{\"@type\":\"QuantitativeValue\",\"minValue\":7,\"maxValue\":8,\"unitCode\":\"DAY\"}}}],'"
    " | replace: '\"@type\":\"ProductGroup\",', '\"@type\":\"ProductGroup\",\"variesBy\":[\"https:\\/\\/schema.org\\/size\"],' -%}"
    "{%- assign qk_ms = 'Dans le même esprit|In dezelfde sfeer|In the same spirit' | split: '|' -%}{%- for qk_m in qk_ms -%}"
    "{%- assign qk_p = qk_sd | split: qk_m -%}{%- if qk_p.size > 1 -%}{%- assign qk_r = qk_p[1] | split: '\",\"hasVariant\"' -%}"
    "{%- if qk_r.size == 2 -%}{%- assign qk_t = qk_p[0] | split: '\\n' | join: ' ' | strip -%}"
    "{%- assign qk_sd = qk_t | append: '\",\"hasVariant\"' | append: qk_r[1] -%}{%- endif -%}{%- endif -%}{%- endfor -%}"
    # taille de chaque format (« 100 ml ») sur sa variante : c'est ce qui les distingue (variesBy size)
    "{%- for qk_v in closest.product.variants -%}{%- assign qk_t = qk_v.option1 | split: ' ·' | first | split: ' —' | first | strip -%}"
    "{%- if qk_t contains 'ml' -%}{%- capture qk_a -%}?variant={{ qk_v.id }}#variant\",\"@type\":\"Product\",{%- endcapture -%}"
    "{%- capture qk_b -%}{{ qk_a }}\"size\":{{ qk_t | json }},{%- endcapture -%}{%- assign qk_sd = qk_sd | replace: qk_a, qk_b -%}{%- endif -%}{%- endfor -%}"
    "{{ qk_sd }}")

# 26/11/2026 (audit SEO) : données des articles du Magazine : auteur = l'organisation Qosmi (pas une « personne »), éditeur relié
# à la fiche entreprise (#org, avec logo), https, @id absolu, et date de modification jamais antérieure à la publication
QK_ARTICLE_LD = ("{%- comment -%}qk-article-ld{%- endcomment -%}"
    "{%- capture qk_ad -%}{{ article | structured_data }}{%- endcapture -%}"
    "{%- capture qk_id -%}\"@id\":\"{{ request.origin | replace: '/', '\\/' }}\\/{%- endcapture -%}"
    "{%- assign qk_ad = qk_ad | replace: 'http:\\/\\/schema.org\\/', 'https:\\/\\/schema.org\\/' | replace: '\"@id\":\"\\/', qk_id -%}"
    "{%- assign qk_p = qk_ad | split: '\"author\":{' -%}{%- if qk_p.size == 2 -%}{%- assign qk_r = qk_p[1] | split: '}' -%}"
    "{%- assign qk_reste = qk_p[1] | remove_first: qk_r[0] | remove_first: '}' -%}"
    "{%- assign qk_ad = qk_p[0] | append: '\"author\":{\"@type\":\"Organization\",\"@id\":\"https:\\/\\/qosmi.be\\/#org\",\"name\":\"Qosmi\",\"url\":\"https:\\/\\/qosmi.be\\/\"}' | append: qk_reste -%}{%- endif -%}"
    "{%- assign qk_ad = qk_ad | replace: '\"publisher\":{\"@type\":\"Organization\",\"name\":\"Qosmi\"}', '\"publisher\":{\"@id\":\"https:\\/\\/qosmi.be\\/#org\"}' -%}"
    "{%- assign qk_pub = qk_ad | split: '\"datePublished\":\"' -%}{%- assign qk_mod = qk_ad | split: '\"dateModified\":\"' -%}"
    "{%- if qk_pub.size == 2 and qk_mod.size == 2 -%}{%- assign qk_dp = qk_pub[1] | split: '\"' | first -%}{%- assign qk_dm = qk_mod[1] | split: '\"' | first -%}"
    "{%- if qk_dm < qk_dp -%}{%- capture qk_a -%}\"dateModified\":\"{{ qk_dm }}\"{%- endcapture -%}{%- capture qk_b -%}\"dateModified\":\"{{ qk_dp }}\"{%- endcapture -%}"
    "{%- assign qk_ad = qk_ad | replace: qk_a, qk_b -%}{%- endif -%}{%- endif -%}"
    "{{ qk_ad }}")


# 26/11/2026 (audit SEO) : qosmi.nl (marché Pays-Bas) : les titres et descriptions traduits pour la Belgique disent « in België »
QK_META_MARCHE = ("{%- comment -%}qk-meta-marche{%- endcomment -%}"
    "{%- if request.host contains 'qosmi.nl' -%}"
    "{%- assign page_title = page_title | replace: 'in België', 'in Nederland' -%}"
    "{%- assign page_description = page_description | replace: 'heel België', 'heel Nederland' | replace: 'in België', 'in Nederland' -%}"
    "{%- endif -%}"
    "{%- assign page_title = page_title | replace: 'Parfums Parfums ', 'Parfums ' -%}"
    # collections vides (testeurs, soins, maquillage…) : pas indexées tant qu'elles n'ont aucun produit
    "{%- if request.page_type == 'collection' and collection.products_count == 0 -%}<meta name=\"robots\" content=\"noindex, follow\">{%- endif -%}"
    "{%- comment -%}/qk-meta-marche{%- endcomment -%}")


def ambiance(n, alt, cote, fr, nl, lien):
    """Bloc photo + texte (photos d'ambiance Unsplash validées par Amine le 09/11/2026, qosmi-ambiance-<n>.jpg ;
    n peut aussi être un nom de fichier, ex. les images d'Amine de assets/site)."""
    return {"type": "qk-ambiance", "settings": {
        "fichier": n if isinstance(n, str) else "qosmi-ambiance-%d.jpg" % n, "alt": alt, "cote": cote,
        "surtitre": fr[0], "titre": fr[1], "texte": "<p>%s</p>" % fr[2], "lien_texte": fr[3],
        "surtitre_nl": nl[0], "titre_nl": nl[1], "texte_nl": "<p>%s</p>" % nl[2], "lien_texte_nl": nl[3], "lien": lien}}


# 09/11/2026 (SEO) : l'accueil FR n'avait que « Qosmi » comme titre et aucune méta-description (le NL était bon).
ACCUEIL_FR = ("{%- if request.page_type == 'index' and request.locale.iso_code == 'fr' -%}"
              "{%- assign page_title = 'Qosmi – Parfums de marque et de niche en Belgique' -%}"
              "{%- assign page_description = 'Parfumerie en ligne belge : Creed, Xerjoff, Chanel, Dior, Tom Ford et plus de 100 maisons. "
              "Parfums 100 % authentiques et neufs, livrés partout en Belgique.' -%}"
              "{%- endif -%}\n")
# 09/11/2026 (SEO) : la boutique en données structurées, avec sa politique de retour (Google la lit au niveau de la boutique).
ORG_LD = """    {%- comment -%}qk-org-ld{%- endcomment -%}<script type="application/ld+json" id="qk-org-ld">{"@context":"https://schema.org","@type":"OnlineStore","@id":"https://qosmi.be/#org","name":"Qosmi","alternateName":["qosmi.be","qosmi.nl","Qosmi parfums"],"url":"https://qosmi.be/","logo":"https:{{ 'qosmi-logo.png' | file_url }}","description":"Qosmi est une parfumerie en ligne belge (Deway BV) : parfums de marque, de niche et arabes 100 % authentiques et neufs, plus de 100 maisons, livraison en Belgique, aux Pays-Bas, au Luxembourg et en France.","slogan":"Fragrance & Beauty","sameAs":["https://www.linkedin.com/company/qosmi/","https://www.instagram.com/qosmi.be","https://www.facebook.com/profile.php?id=1431220653407419","https://www.tiktok.com/@qosmi.be","https://qosmi.nl/"],"email":"contact@qosmi.be","telephone":"+32465436329","vatID":"BE1040851867","taxID":"1040.851.867","legalName":"Deway BV","contactPoint":[{"@type":"ContactPoint","contactType":"customer service","email":"contact@qosmi.be","telephone":"+32465436329","availableLanguage":["French","Dutch","English"],"areaServed":["BE","NL","LU","FR","ES","PT","IT","DE","PL"]}],"areaServed":["BE","NL","LU","FR","ES","PT","IT","DE","PL"],"currenciesAccepted":"EUR","paymentAccepted":["Bancontact","Visa","Mastercard","Apple Pay"],"knowsAbout":["parfum","parfumerie de niche","parfums arabes","eau de parfum","notes olfactives"],"hasMerchantReturnPolicy":{"@type":"MerchantReturnPolicy","@id":"https://qosmi.be/#retours","applicableCountry":["BE","NL","LU","FR","ES","PT","IT","DE","PL"],"returnPolicyCountry":"BE","returnPolicyCategory":"https://schema.org/MerchantReturnFiniteReturnWindow","merchantReturnDays":14,"returnMethod":"https://schema.org/ReturnByMail","returnFees":"https://schema.org/ReturnShippingFees","merchantReturnLink":"https://qosmi.be/pages/retours"},"subjectOf":{"@type":"AboutPage","url":"https://qosmi.be/pages/a-propos"}}</script>{%- if request.page_type == 'index' -%}<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebSite","@id":"{{ request.origin }}/#site","name":"Qosmi","alternateName":["qosmi.be","qosmi.nl","Qosmi parfums"],"url":"{{ request.origin }}/","inLanguage":["fr-BE","nl-BE","en"],"publisher":{"@id":"https://qosmi.be/#org"},"potentialAction":{"@type":"SearchAction","target":{"@type":"EntryPoint","urlTemplate":"{{ request.origin }}/search?q={search_term_string}"},"query-input":"required name=search_term_string"}}</script>{%- endif -%}{%- comment -%}/qk-org-ld{%- endcomment -%}
"""

# 02/12/2026 (commandes grossiste lundi + mercredi) : préparation 3-6 j ouvrables, transport BE 1-2, NL/LU/FR 2-3, autres 6 → 4-8 / 5-9 / 9-12
# 23/11/2026 (plan SEO) : conditions de livraison des 9 pays en données structurées, sur la page Livraison (Google ShippingService)
LIVRAISON_LD = """    {%- comment -%}qk-livraison-ld{%- endcomment -%}
    {%- if request.page_type == 'page' -%}{%- case page.handle -%}{%- when 'livraison', 'levering', 'shipping' -%}<script type="application/ld+json">{"@context":"https://schema.org","@type":"OnlineStore","@id":"https://qosmi.be/#org","name":"Qosmi","url":"https://qosmi.be/","areaServed":["BE","NL","LU","FR","ES","PT","IT","DE","PL"],"hasShippingService":[{"@type":"ShippingService","name":"Point relais Mondial Relay","fulfillmentType":"https://schema.org/FulfillmentTypeCollectionPoint","handlingTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":3,"maxValue":6,"unitCode":"DAY"}},"shippingConditions":[{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"BE"},"shippingRate":{"@type":"MonetaryAmount","value":0,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":1,"maxValue":2,"unitCode":"DAY"}},"numItems":{"@type":"QuantitativeValue","maxValue":1}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"BE"},"shippingRate":{"@type":"MonetaryAmount","value":0,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":1,"maxValue":2,"unitCode":"DAY"}},"numItems":{"@type":"QuantitativeValue","minValue":2}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"NL"},"shippingRate":{"@type":"MonetaryAmount","value":0,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":2,"maxValue":3,"unitCode":"DAY"}},"numItems":{"@type":"QuantitativeValue","maxValue":1}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"NL"},"shippingRate":{"@type":"MonetaryAmount","value":0,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":2,"maxValue":3,"unitCode":"DAY"}},"numItems":{"@type":"QuantitativeValue","minValue":2}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"LU"},"shippingRate":{"@type":"MonetaryAmount","value":0,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":2,"maxValue":3,"unitCode":"DAY"}},"numItems":{"@type":"QuantitativeValue","maxValue":1}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"LU"},"shippingRate":{"@type":"MonetaryAmount","value":0,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":2,"maxValue":3,"unitCode":"DAY"}},"numItems":{"@type":"QuantitativeValue","minValue":2}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"FR"},"shippingRate":{"@type":"MonetaryAmount","value":0,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":2,"maxValue":3,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"ES"},"shippingRate":{"@type":"MonetaryAmount","value":5.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":6,"maxValue":6,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"PT"},"shippingRate":{"@type":"MonetaryAmount","value":5.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":6,"maxValue":6,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"IT"},"shippingRate":{"@type":"MonetaryAmount","value":5.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":6,"maxValue":6,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"DE"},"shippingRate":{"@type":"MonetaryAmount","value":7.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":6,"maxValue":6,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"PL"},"shippingRate":{"@type":"MonetaryAmount","value":7.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":6,"maxValue":6,"unitCode":"DAY"}}}]},{"@type":"ShippingService","name":"Livraison à domicile","fulfillmentType":"https://schema.org/FulfillmentTypeDelivery","handlingTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":3,"maxValue":6,"unitCode":"DAY"}},"shippingConditions":[{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"BE"},"shippingRate":{"@type":"MonetaryAmount","value":6.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":1,"maxValue":2,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"LU"},"shippingRate":{"@type":"MonetaryAmount","value":12.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":2,"maxValue":3,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"FR"},"shippingRate":{"@type":"MonetaryAmount","value":12.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":2,"maxValue":3,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"ES"},"shippingRate":{"@type":"MonetaryAmount","value":12.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":6,"maxValue":6,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"PT"},"shippingRate":{"@type":"MonetaryAmount","value":12.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":6,"maxValue":6,"unitCode":"DAY"}}},{"@type":"ShippingConditions","shippingDestination":{"@type":"DefinedRegion","addressCountry":"DE"},"shippingRate":{"@type":"MonetaryAmount","value":12.95,"currency":"EUR"},"transitTime":{"@type":"ServicePeriod","businessDays":["https://schema.org/Monday","https://schema.org/Tuesday","https://schema.org/Wednesday","https://schema.org/Thursday","https://schema.org/Friday"],"duration":{"@type":"QuantitativeValue","minValue":6,"maxValue":6,"unitCode":"DAY"}}}]}]}</script>{%- endcase -%}{%- endif -%}
"""

if not AFFICHER_DELAIS:  # 03/12/2026 : aucune durée de livraison dans les données Google non plus
    QK_PRODUIT_LD = re.sub(r',"deliveryTime":\{"@type":"ShippingDeliveryTime","handlingTime":\{[^{}]*\},"transitTime":\{[^{}]*\}\}',
                           "", QK_PRODUIT_LD)

    def _sans_durees(o):
        if isinstance(o, dict):
            return {k: _sans_durees(v) for k, v in o.items() if k not in ("handlingTime", "transitTime", "deliveryTime")}
        return [_sans_durees(x) for x in o] if isinstance(o, list) else o

    def _ld_sans_durees(m):
        return m.group(1) + json.dumps(_sans_durees(json.loads(m.group(2))), ensure_ascii=False, separators=(",", ":")) + m.group(3)

    LIVRAISON_LD = re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', _ld_sans_durees, LIVRAISON_LD, flags=re.S)


# 04/12/2026 (Amine) : plus de livraison en Espagne, au Portugal, en Italie, en Allemagne et en Pologne → retirés des données Google.
PAYS_ARRETES = ("ES", "PT", "IT", "DE", "PL")


def _sans_pays_arretes(txt):
    txt = re.sub(r'\{"@type":"OfferShippingDetails","shippingRate":\{[^{}]*\},"shippingDestination":\{[^{}]*"addressCountry":"(%s)"\}\},?'
                 % "|".join(PAYS_ARRETES), "", txt)
    txt = txt.replace(',]', ']')
    return txt.replace('"areaServed":["BE","NL","LU","FR","ES","PT","IT","DE","PL"]', '"areaServed":["BE","NL","LU","FR"]')


def _ld_pays(m):
    def f(o):
        if isinstance(o, dict):
            return {k: f(v) for k, v in o.items()}
        if isinstance(o, list):
            garde = [x for x in o if not (isinstance(x, str) and x in PAYS_ARRETES)]
            garde = [x for x in garde if not (isinstance(x, dict) and set(re.findall(r'"addressCountry":"([A-Z]{2})"', json.dumps(x, separators=(",", ":")))) and
                                               set(re.findall(r'"addressCountry":"([A-Z]{2})"', json.dumps(x, separators=(",", ":")))) <= set(PAYS_ARRETES))]
            return [f(x) for x in garde]
        return o
    return m.group(1) + json.dumps(f(json.loads(m.group(2))), ensure_ascii=False, separators=(",", ":")) + m.group(3)


QK_PRODUIT_LD = _sans_pays_arretes(QK_PRODUIT_LD)
ORG_LD = _sans_pays_arretes(ORG_LD)
LIVRAISON_LD = re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', _ld_pays, LIVRAISON_LD, flags=re.S)


def logos_slugs():
    """Marques dont le logo est dans les Fichiers Shopify (config/logos_marques.json), une par ligne (nom simplifié).
    Sert aux pages de marque et à la bande des marques de l'accueil (logos cliquables, demande d'Amine du 08/11/2026)."""
    chemin = os.path.join(os.path.dirname(ICI), "config", "logos_marques.json")
    logos = json.load(open(chemin, encoding="utf-8"))["par_marque"] if os.path.exists(chemin) else {}
    return "\n".join(sorted(v["slug"] for v in logos.values()))

# 10/11/2026 (site lent, signalé par Amine) : la bande de l'accueil n'affiche plus les 132 marques (264 logos dans la page,
# 264 recherches d'image côté Shopify) mais les 40 plus connues qui ont un logo ; les autres sont sur la page Marques.
MARQUES_PHARES = ["Dior", "Chanel", "Creed", "Tom Ford", "Yves Saint Laurent", "Xerjoff", "Parfums de Marly", "Maison Francis Kurkdjian",
                  "Giorgio Armani", "Guerlain", "Hermes", "Versace", "Lattafa", "Initio", "Nishane", "By Kilian", "Le Labo", "Amouage",
                  "Mancera", "Montale", "Dolce&Gabbana", "Gucci", "Prada", "Jean Paul Gaultier", "Carolina Herrera", "Paco Rabanne",
                  "Valentino", "Givenchy", "Lancôme", "Bvlgari", "Acqua di Parma", "Diptyque", "Jo Malone", "Frederic Malle",
                  "Viktor & Rolf", "Narciso Rodriguez", "Tiziana Terenzi", "Kayali", "Armaf", "Afnan", "Rasasi", "Maison Alhambra",
                  "Al Haramain", "Swiss Arabian", "Ajmal", "Loewe", "Memo Paris", "Cartier", "Boucheron", "Calvin Klein", "Hugo Boss"]


def marques_bande(marques):
    """Marques phares d'abord (dans cet ordre), puis les autres ; le thème garde les 40 premières qui ont un logo."""
    toutes = [m for m in marques if not m.endswith("_")]
    return [m for m in MARQUES_PHARES if m in toutes] + [m for m in toutes if m not in MARQUES_PHARES]


ACHETER = """{%- if closest.product.available -%}
<button type="button" class="qk-acheter" data-qk-acheter>{% if request.locale.iso_code == 'nl' %}Nu kopen{% elsif request.locale.iso_code == 'en' %}Buy now{% else %}Acheter maintenant{% endif %}</button>
<script>
document.querySelectorAll('[data-qk-acheter]').forEach(function (b) {
  if (b.dataset.pret) return; b.dataset.pret = '1';
  b.addEventListener('click', function () {
    var f = document.querySelector('form[action*="/cart/add"]');
    var id = f && f.querySelector('[name="id"]');
    var q = document.querySelector('input[name="quantity"]');
    if (!id) { window.location.href = (window.Shopify && Shopify.routes ? Shopify.routes.root : '/') + 'cart'; return; }
    b.disabled = true;
    var racine = (window.Shopify && Shopify.routes) ? Shopify.routes.root : '/';
    fetch(racine + 'cart/add.js', { method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify({ items: [{ id: +id.value, quantity: Math.max(1, parseInt(q && q.value, 10) || 1) }] }) })
      .then(function () { window.location.href = racine + 'cart'; })
      .catch(function () { b.disabled = false; });
  });
});
/* qk-barre-achat (26/11/2026) : sur mobile, barre d'achat du thème affichée tant que le bouton d'achat n'est pas à l'écran */
(function () {
  if (window.qkBarreAchat || !window.matchMedia('(max-width: 749px)').matches) return;
  window.qkBarreAchat = true;
  function init() {
    var hote = document.querySelector('sticky-add-to-cart');
    var barre = hote && hote.querySelector('[ref="stickyBar"]');
    var bloc = document.querySelector('.product-information .buy-buttons-block') || document.querySelector('.buy-buttons-block');
    if (!barre || !bloc) return;
    var pied = document.querySelector('footer');
    function maj() {
      var r = bloc.getBoundingClientRect();
      var visible = r.bottom > 48 && r.top < window.innerHeight - 48;  // bouton vraiment à l'écran (pas juste un bord)
      var basAtteint = pied && pied.getBoundingClientRect().top < window.innerHeight;
      var montrer = !visible && !basAtteint && hote.dataset.variantAvailable !== 'false';
      barre.dataset.stuck = montrer ? 'true' : 'false';
      document.body.classList.toggle('qk-barre-achat', montrer);
    }
    window.addEventListener('scroll', maj, { passive: true });
    window.addEventListener('resize', maj);
    setTimeout(maj, 400);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
</script>
{%- endif -%}"""
CARTE_TEXTE = "{% render 'qk-carte-texte', product: closest.product %}"
LIVRAISON = "Point relais offert · à domicile 6,95 €"  # 18/11/2026 (Amine) ; 07/12/2026 (Amine) : point relais offert (coût dans le prix), domicile payant
LIVRAISON_ANCIEN = "Livraison 2,95 € · offerte dès 2 articles"  # formulation sans « sinon » (demande d'Amine du 08/11/2026, 22 h) ; sans délai (demande d'Amine du 08/11/2026 : le délai est donné au paiement et dans les pages légales)
# « Le parfum du jour » sur l'accueil (demande d'Amine du 08/11/2026) : grandes marques et parfums très connus, prix habituel.
# Un par jour à tour de rôle ; ceux qui ne sont pas en ligne, en stock et avec photo sont sautés automatiquement.
DU_JOUR = [
    "dior-sauvage-eau-de-toilette-pour-homme", "lancome-la-vie-est-belle-eau-de-parfum-pour-femme",
    "chanel-bleu-de-chanel-eau-de-parfum-pour-homme", "carolina-herrera-good-girl-eau-de-parfum-pour-femme",
    "creed-aventus-eau-de-parfum-pour-homme", "yves-saint-laurent-libre-eau-de-parfum-pour-femme",
    "giorgio-armani-acqua-di-gio-eau-de-parfum-pour-homme", "dior-j-adore-eau-de-parfum-pour-femme",
    "paco-rabanne-1-million-eau-de-toilette-pour-homme", "chanel-coco-mademoiselle-eau-de-parfum-pour-femme",
    "jean-paul-gaultier-le-male-eau-de-toilette-pour-homme", "lancome-idole-eau-de-parfum-pour-femme",
    "parfums-de-marly-layton-eau-de-parfum-mixte", "giorgio-armani-my-way-eau-de-parfum-pour-femme",
    "versace-eros-eau-de-toilette-pour-homme", "chanel-chance-eau-de-parfum-pour-femme",
    "dior-sauvage-elixir-parfum-pour-homme", "yves-saint-laurent-mon-paris-eau-de-parfum-pour-femme",
    "paco-rabanne-invictus-eau-de-toilette-pour-homme", "mugler-angel-eau-de-parfum-pour-femme",
    "hermes-terre-d-hermes-eau-de-toilette-pour-homme", "viktor-rolf-flowerbomb-eau-de-parfum-pour-femme",
    "yves-saint-laurent-y-eau-de-parfum-pour-homme", "dolce-gabbana-light-blue-eau-de-toilette-pour-femme",
    "xerjoff-erba-pura-eau-de-parfum-mixte", "gucci-bloom-eau-de-parfum-pour-femme",
    "dolce-gabbana-the-one-eau-de-parfum-pour-homme", "jean-paul-gaultier-scandal-eau-de-parfum-pour-femme",
    "chanel-allure-homme-sport-eau-extreme-eau-de-parfum-pour-homme", "lancome-la-nuit-tresor-eau-de-parfum-pour-femme",
    "paco-rabanne-phantom-eau-de-toilette-pour-homme", "givenchy-l-interdit-eau-de-parfum-pour-femme",
    "nishane-hacivat-extrait-de-parfum-mixte", "guerlain-shalimar-eau-de-parfum-pour-femme",
    "hugo-boss-boss-bottled-eau-de-parfum-pour-homme", "paco-rabanne-olympea-eau-de-parfum-pour-femme",
    "dior-fahrenheit-eau-de-toilette-pour-homme", "marc-jacobs-daisy-eau-de-toilette-pour-femme",
    "tom-ford-ombre-leather-eau-de-parfum-mixte", "dior-hypnotic-poison-eau-de-parfum-pour-femme",
    "carolina-herrera-bad-boy-eau-de-toilette-pour-homme", "burberry-her-eau-de-parfum-pour-femme",
    "parfums-de-marly-pegasus-eau-de-parfum-pour-homme", "tom-ford-black-orchid-eau-de-parfum-pour-femme",
    "giorgio-armani-code-eau-de-toilette-pour-homme", "jean-paul-gaultier-la-belle-eau-de-parfum-pour-femme",
    "yves-saint-laurent-la-nuit-de-l-homme-eau-de-toilette-pour-homme", "gucci-guilty-eau-de-parfum-pour-femme",
]

# Mise en avant sur l'accueil (demande d'Amine du 08/11/2026) : seulement les maisons choisies le 04/11 (les plus demandées),
# pas les marques ajoutées ensuite parce qu'elles avaient de belles photos. Les parfums arabes : les grands succès.
VEDETTES = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "selection.json"),
                          encoding="utf-8")).get("vedettes") or []
# 07/12/2026 (Amine) : « Favoris » de l'accueil = les grands succès connus de tous (pour ceux qui ne connaissent pas les
# parfums), pas les dernières ventes. Ordre = du plus connu au moins connu ; seuls ceux en stock s'affichent (10 par onglet).
NICHE_VEDETTES = [
    "maison-francis-kurkdjian-baccarat-rouge-540-eau-de-parfum-mixte", "parfums-de-marly-layton-eau-de-parfum-mixte",
    "creed-aventus-absolu-eau-de-parfum-pour-homme", "tom-ford-tobacco-vanille-eau-de-parfum-mixte",
    "tom-ford-private-blend-lost-cherry-eau-de-parfum-mixte", "parfums-de-marly-delina-eau-de-parfum-pour-femme",
    "xerjoff-erba-pura-eau-de-parfum-mixte", "initio-black-gold-project-oud-for-greatness-eau-de-parfum-mixte",
    "nishane-hundred-silent-ways-extrait-de-parfum-mixte-2", "by-kilian-the-liquors-angels-share-eau-de-parfum-mixte",
    "tom-ford-private-blend-oud-wood-eau-de-parfum-mixte", "tiziana-terenzi-kirke-extrait-de-parfum-mixte",
    "xerjoff-v-collection-accento-eau-de-parfum-mixte", "parfums-de-marly-pegasus-eau-de-parfum-pour-homme",
    "parfums-de-marly-greenley-eau-de-parfum-mixte-2", "creed-green-irish-tweed-eau-de-parfum-pour-homme"]
FEMME_VEDETTES = [
    "yves-saint-laurent-libre-eau-de-parfum-pour-femme", "lancome-la-vie-est-belle-eau-de-parfum-pour-femme",
    "carolina-herrera-good-girl-eau-de-parfum-pour-femme", "yves-saint-laurent-black-opium-eau-de-parfum-pour-femme",
    "giorgio-armani-si-passione-eau-de-parfum-pour-femme", "giorgio-armani-my-way-eau-de-parfum-pour-femme",
    "paco-rabanne-lady-million-eau-de-parfum-pour-femme-2", "prada-paradoxe-eau-de-parfum-pour-femme-3",
    "jean-paul-gaultier-la-belle-eau-de-parfum-pour-femme", "lancome-idole-eau-de-parfum-pour-femme",
    "mugler-alien-eau-de-parfum-pour-femme", "yves-saint-laurent-mon-paris-eau-de-parfum-pour-femme",
    "jean-paul-gaultier-scandal-eau-de-parfum-pour-femme", "chanel-chance-eau-de-toilette-pour-femme",
    "paco-rabanne-olympea-eau-de-parfum-pour-femme", "dolce-gabbana-light-blue-eau-de-toilette-pour-femme"]
HOMME_VEDETTES = [
    "dior-sauvage-parfum-pour-homme", "yves-saint-laurent-y-eau-de-parfum-pour-homme",
    "jean-paul-gaultier-le-male-le-parfum-eau-de-parfum-pour-homme", "paco-rabanne-1-million-eau-de-toilette-pour-homme",
    "paco-rabanne-invictus-eau-de-toilette-pour-homme", "giorgio-armani-acqua-di-gio-profondo-eau-de-parfum-pour-homme",
    "versace-eros-eau-de-toilette-pour-homme", "giorgio-armani-stronger-with-you-intensely-eau-de-parfum-pour-homme",
    "jean-paul-gaultier-le-male-elixir-parfum-pour-homme-2", "prada-luna-rossa-ocean-eau-de-parfum-pour-homme",
    "valentino-uomo-born-in-roma-intense-eau-de-parfum-pour-homme", "hugo-boss-boss-bottled-eau-de-parfum-pour-homme",
    "azzaro-the-most-wanted-intense-eau-de-parfum-pour-homme-2", "viktor-rolf-spicebomb-extreme-eau-de-parfum-pour-homme-2",
    "hermes-terre-d-hermes-eau-de-toilette-pour-homme", "giorgio-armani-code-eau-de-parfum-pour-homme"]
MIXTE_VEDETTES = [
    "maison-francis-kurkdjian-baccarat-rouge-540-eau-de-parfum-mixte", "tom-ford-tobacco-vanille-eau-de-parfum-mixte",
    "tom-ford-private-blend-lost-cherry-eau-de-parfum-mixte", "maison-margiela-paris-replica-lazy-sunday-morning-eau-de-toilette-mixte",
    "tom-ford-ombre-leather-eau-de-parfum-mixte", "escentric-molecules-escentric-01-eau-de-toilette-mixte",
    "kayali-yum-pistachio-gelato-33-eau-de-parfum-mixte", "tom-ford-private-blend-oud-wood-eau-de-parfum-mixte",
    "xerjoff-erba-pura-eau-de-parfum-mixte", "tom-ford-private-blend-bitter-peach-eau-de-parfum-mixte",
    "serge-lutens-santal-majuscule-eau-de-parfum-mixte-2", "maison-margiela-paris-replica-afternoon-delight-eau-de-toilette-mixte",
    "initio-black-gold-project-oud-for-greatness-eau-de-parfum-mixte", "escentric-molecules-molecule-01-mandarin-eau-de-toilette-mixte"]
ARABES_VEDETTES = [  # 08/11/2026 : grands succès arabes réellement en ligne (moins chers que Deloox avec 3 € net) ; les fiches masquées ne s'affichent pas
    "armaf-club-de-nuit-intense-man-eau-de-parfum-pour-homme", "lattafa-qaed-al-fursan-eau-de-parfum-mixte",
    "al-haramain-amber-oud-gold-edition-eau-de-parfum-mixte", "armaf-club-de-nuit-precieux-i-extrait-de-parfum-mixte",
    "afnan-supremacy-in-heaven-eau-de-parfum-pour-homme", "rasasi-hawas-fire-eau-de-parfum-pour-homme",
    "al-haramain-l-aventure-intense-eau-de-parfum-pour-homme", "lattafa-eclaire-eau-de-parfum-pour-femme",
    "armaf-club-de-nuit-milestone-eau-de-parfum-mixte", "afnan-turathi-brown-eau-de-parfum-pour-homme",
    "al-haramain-amber-oud-tobacco-edition-eau-de-parfum-mixte", "armaf-odyssey-eau-de-parfum-pour-homme",
    "armaf-club-de-nuit-untold-eau-de-parfum-mixte", "hamidi-the-lost-paradise-sublime-cherry-eau-de-parfum-mixte",
    "amouage-existence-eau-de-parfum-mixte", "lattafa-khamrah-eau-de-parfum-mixte", "lattafa-yara-eau-de-parfum-pour-femme",
    "rasasi-hawas-eau-de-parfum-pour-homme", "afnan-9pm-eau-de-parfum-pour-homme", "lattafa-asad-eau-de-parfum-pour-homme"]
ANNONCES = ["Livraison suivie en Belgique, aux Pays-Bas, au Luxembourg et en France",
            "Parfums 100 % authentiques et neufs",
            "Plus de 100 maisons, des grands classiques à la niche",
            "Paiement sécurisé : Bancontact, carte, Apple Pay",
            "14 jours pour changer d'avis"]


PARTAGE = """    {%- comment -%}qk-partage{%- endcomment -%}
    {%- unless page_image -%}
      {%- assign qk_partage = images['qosmi-partage.jpg'] -%}
      {%- if qk_partage -%}
        <meta property="og:image" content="https:{{ qk_partage | image_url: width: 1200 }}">
        <meta property="og:image:secure_url" content="https:{{ qk_partage | image_url: width: 1200 }}">
        <meta property="og:image:width" content="1200">
        <meta property="og:image:height" content="630">
        <meta property="og:image:alt" content="Qosmi, parfums de marque et de niche">
        <meta name="twitter:image" content="https:{{ qk_partage | image_url: width: 1200 }}">
      {%- endif -%}
    {%- endunless -%}
"""


FAQ_LD = """    {%- comment -%}qk-faq-ld{%- endcomment -%}
    {%- if template.name == 'article' and article -%}
      {%- if request.locale.iso_code == 'nl' -%}{%- assign qk_faq = article.metafields.qosmi.faq_nl.value -%}{%- else -%}{%- assign qk_faq = article.metafields.qosmi.faq_fr.value -%}{%- endif -%}
      {%- if qk_faq and qk_faq.size > 0 -%}
        <script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{%- for f in qk_faq -%}{"@type":"Question","name":{{ f.q | json }},"acceptedAnswer":{"@type":"Answer","text":{{ f.r | json }}}}{%- unless forloop.last -%},{%- endunless -%}{%- endfor -%}]}</script>
      {%- endif -%}
    {%- endif -%}
"""


def lire(texte):
    i = texte.find("{")
    return texte[:i], json.loads(texte[i:])


def ecrire(entete, d):
    return entete + json.dumps(d, ensure_ascii=False, indent=2)


def liquide(code):
    return {"type": "custom-liquid", "settings": {"custom_liquid": code}, "blocks": {}}


def fichiers_qk():
    out = {}
    for racine, _, noms in os.walk(DOSSIER):
        for n in noms:
            chemin = os.path.join(racine, n)
            out[os.path.relpath(chemin, DOSSIER).replace(os.sep, "/")] = open(chemin, encoding="utf-8").read()
    return out


def cartes(noeud):
    """Dans toute carte produit d'Horizon : titre + prix remplacés par « marque · prix / nom » (snippet qk-carte-texte)."""
    if isinstance(noeud, dict):
        if noeud.get("type") == "_product-card" and "blocks" in noeud:
            b = noeud["blocks"]
            for k in [k for k, x in b.items() if x["type"] in ("product-title", "price")]:
                del b[k]
            b["qk_texte"] = liquide(CARTE_TEXTE)
            ordre = [k for k in noeud.get("block_order", list(b)) if k in b and k != "qk_texte"]
            noeud["block_order"] = ordre + ["qk_texte"]
            noeud.setdefault("settings", {})["product_card_gap"] = 0
            for x in b.values():  # toutes les photos dans un même cadre 4:5 (sinon chaque carte prend la forme de sa photo)
                if x.get("type") == "_product-card-gallery":
                    x.setdefault("settings", {})["image_ratio"] = "portrait"
        for v in list(noeud.values()):
            cartes(v)
    elif isinstance(noeud, list):
        for v in noeud:
            cartes(v)


def snippet_gpsr():
    """Mention GPSR (règlement (UE) 2023/988, art. 19) sur chaque fiche : fabricant ou personne responsable de la marque
    (config/gpsr.json, vérifié par Amine) + consignes de sécurité. Marque absente du fichier : consignes seules."""
    import html
    chemin = os.path.join(os.path.dirname(ICI), "config", "gpsr.json")
    data = json.load(open(chemin, encoding="utf-8")) if os.path.exists(chemin) else {}
    cas = []
    for marque, d in sorted(data.items()):
        if not d.get("fabricant") or d.get("confiance") == "faible":
            continue
        contact = d.get("contact", "")
        lien = ('<a href="%s" rel="nofollow">%s</a>' % (html.escape(contact if contact.startswith("http") else "mailto:" + contact),
                                                           html.escape(contact.replace("mailto:", "")))) if contact else ""
        cas.append("{%% when %s %%}<p><strong>{{ t_fab }}</strong> : %s, %s%s</p>" % (
            json.dumps(marque), html.escape(d["fabricant"]), html.escape(d["adresse"]), (" · " + lien) if lien else ""))
    return """{%- comment -%} Généré par scripts/theme_rk.py depuis config/gpsr.json — ne pas modifier à la main. {%- endcomment -%}
{%- liquid
  if request.locale.iso_code == 'nl'
    assign t_titre = 'Productveiligheid'
    assign t_fab = 'Fabrikant / verantwoordelijke persoon'
    assign t_avert = 'Ontvlambaar. Buiten bereik van kinderen houden. Niet in de ogen of op geïrriteerde huid sprayen. Uitsluitend voor uitwendig gebruik. Bewaren op een koele plaats, uit de buurt van warmte, vlammen en zonlicht. Lees de ingrediëntenlijst op de verpakking als u allergisch bent.'
  elsif request.locale.iso_code == 'en'
    assign t_titre = 'Product safety'
    assign t_fab = 'Manufacturer / responsible person'
    assign t_avert = 'Flammable. Keep out of reach of children. Do not spray into the eyes or onto irritated skin. For external use only. Store in a cool place, away from heat, flames and sunlight. If you have allergies, check the ingredient list on the packaging.'
  else
    assign t_titre = 'Sécurité du produit'
    assign t_fab = 'Fabricant / personne responsable'
    assign t_avert = "Inflammable. Tenir hors de portée des enfants. Ne pas vaporiser dans les yeux ni sur une peau irritée. Usage externe uniquement. Conserver au frais, à l'abri de la chaleur, des flammes et de la lumière. En cas d'allergie, consultez la liste des ingrédients sur l'emballage."
  endif
-%}
<details class="qk-gpsr">
  <summary>{{ t_titre }}</summary>
  {%- case product.vendor -%}
""" + "\n".join("    " + c for c in cas) + """
  {%- endcase -%}
  <p>{{ t_avert }}</p>
</details>
"""



def snippet_recherche():
    """Fenêtre de recherche vide (demande d'Amine du 08/11/2026) : au lieu des 4 premiers parfums du catalogue (toujours les
    Acqua di Parma, ordre alphabétique), 4 grands classiques de DU_JOUR, qui changent chaque jour ; les fiches non disponibles
    sont sautées. Remplace le snippet d'origine du thème (même balisage, même carte produit)."""
    liste = ",".join(DU_JOUR)
    return """{%- comment -%} Généré par scripts/theme_rk.py (snippet_recherche) — ne pas modifier à la main. {%- endcomment -%}
<div
  id="predictive-search-results"
  class="predictive-search-dropdown"
  role="listbox"
  aria-expanded="true"
  style="--color-shadow: rgb(var(--color-foreground-rgb) / {{ shadow_opacity }});"
>
  {% if load_empty_state %}
    <div class="predictive-search-results__inner">
      <div id="predictive-search-products" class="predictive-search-results__products"{% if products_test_id %} data-testid="{{ products_test_id }}"{% endif %}>
        <h4 class="predictive-search-results__title">{% if request.locale.iso_code == 'nl' %}Populair{% elsif request.locale.iso_code == 'en' %}Must-haves{% else %}Les incontournables{% endif %}</h4>
        <ul class="predictive-search-results__list predictive-search-results__wrapper-products list-unstyled">
          {%- assign qk_liste = '""" + liste + """' | split: ',' -%}
          {%- assign qk_jour = 'now' | date: '%j' | times: 1 -%}
          {%- assign qk_depart = qk_jour | times: 4 | modulo: qk_liste.size -%}
          {%- assign qk_vus = 0 -%}
          {%- for i in (0..40) -%}
            {%- if qk_vus >= 4 -%}{%- break -%}{%- endif -%}
            {%- assign qk_idx = qk_depart | plus: i | modulo: qk_liste.size -%}
            {%- assign qk_p = all_products[qk_liste[qk_idx]] -%}
            {%- if qk_p != blank and qk_p.available and qk_p.featured_image -%}
              {%- assign qk_vus = qk_vus | plus: 1 -%}
              <li class="predictive-search-results__card predictive-search-results__card--product" ref="resultsItems[]">
                {% render 'resource-card', resource_type: 'product', resource: qk_p, image_width: 500, image_hover: true, image_aspect_ratio: '4 / 5', product_view_context: 'search' %}
              </li>
            {%- endif -%}
          {%- endfor -%}
        </ul>
      </div>
    </div>
  {% endif %}
</div>
"""

# 10/11/2026 (demande d'Amine) : les coffrets ne se voient que dans la collection Coffrets (et la mise en avant de l'accueil),
# jamais dans les autres collections (marques, niche, arabes) ni dans la recherche, sauf si on cherche un coffret.
QK_COFFRET = "{%- if product.type == 'Coffrets' or product.type == 'Geschenksets' -%}{%- continue -%}{%- endif -%}"
QK_COFFRET_COLL = ("{%- if collection.handle != 'coffrets' -%}{%- if product.type == 'Coffrets' or product.type == 'Geschenksets'"
                   " -%}{%- continue -%}{%- endif -%}{%- endif -%}")
QK_COFFRET_RECH = ("{%- assign qk_t = qk_termes | downcase -%}{%- unless qk_t contains 'coffret' or qk_t contains 'geschenk' or qk_t contains 'gift' -%}"
                   + QK_COFFRET + "{%- endunless -%}")
COFFRETS_VEDETTES = [  # coffrets à belle photo (≥ 800 px, Notino et Trista), seuls mis en avant sur l'accueil
    "hermes-terre-d-hermes-coffret-2", "xerjoff-discovery-set-i-coffret",
    "armaf-club-de-nuit-intense-man-coffret", "afnan-supremacy-not-only-intense-coffret", "lattafa-yara-collection-coffret",
    "armaf-club-de-nuit-woman-coffret", "afnan-discovery-set-9pm-coffret", "orientica-luxury-collection-discovery-set-coffret",
    "lattafa-bade-e-al-oud-collection-coffret", "lattafa-najdia-coffret", "lattafa-fakhar-lattafa-coffret",
    "lattafa-ameer-al-oudh-coffret", "lattafa-washwashah-coffret", "lattafa-sheikh-al-shuyukh-coffret", "lattafa-pure-oudi-coffret"]


def sans_coffrets(texte, boucle, garde):
    """Ajoute le filtre des coffrets juste après chaque boucle « boucle » (une seule fois)."""
    if "qk-coffrets" in texte:
        return texte
    return texte.replace(boucle, boucle + "{%- comment -%}qk-coffrets{%- endcomment -%}" + garde)


def snippet_notes_du_jour():
    """10/11/2026 (demande d'Amine : « Le parfum du jour » plus beau) : famille et 3 notes du parfum du jour,
    tirées de config/descriptions_parfums.json (FR et NL)."""
    chemin = os.path.join(os.path.dirname(ICI), "config", "descriptions_parfums.json")
    D = json.load(open(chemin, encoding="utf-8"))["parfums"] if os.path.exists(chemin) else {}
    def trois(n, bas=True):
        l = n.get("cle") or [x for k in ("tete", "coeur", "fond") for x in n.get(k, [])[:1]]
        out = []
        for x in l:
            if x not in out:
                out.append(x)
        return [x[0].lower() + x[1:] if bas else x for x in out[:3]]
    lignes = ["{%- comment -%} Généré par scripts/theme_rk.py (snippet_notes_du_jour) : ne pas modifier à la main. {%- endcomment -%}",
              "{%- case h -%}"]
    for h in DU_JOUR:
        d = D.get(h)
        if not d:
            continue
        fr, nl = trois(d.get("notes_fr") or {}), trois(d.get("notes_nl") or {}, False)
        if not fr:
            continue
        esc = lambda t: (t or "").replace("<", "").replace(">", "")
        lignes.append("{%%- when '%s' -%%}<span class=\"qk-dujour__notes\">{%%- if nl -%%}%s<b>%s</b>{%%- else -%%}%s<b>%s</b>{%%- endif -%%}</span>" % (
            h, ("<i>%s</i>" % esc(d.get("famille_nl"))) if d.get("famille_nl") else "", esc(" · ".join(nl)),
            ("<i>%s</i>" % esc(d.get("famille_fr"))) if d.get("famille_fr") else "", esc(" · ".join(fr))))
    lignes.append("{%- endcase -%}")
    return "\n".join(lignes) + "\n"


def construire(fichiers, marques):
    liquides, jsons = fichiers_qk(), {}
    liquides["snippets/qk-gpsr.liquid"] = snippet_gpsr()
    liquides["snippets/qk-du-jour-notes.liquid"] = snippet_notes_du_jour()
    # recherche par odeurs + parfums aux notes proches (12/11/2026) : index tiré de config/descriptions_parfums.json
    import odeurs as _odeurs
    liquides["assets/qk-odeurs.js"] = _odeurs.asset_js()
    liquides["snippets/predictive-search-empty-state.liquid"] = snippet_recherche()
    liquides["sections/main-collection.liquid"] = sans_coffrets(fichiers["sections/main-collection.liquid"],
                                                                "{% for product in collection.products %}", QK_COFFRET_COLL)
    rech = fichiers["sections/search-results.liquid"]
    if "qk-coffrets" not in rech:
        rech = sans_coffrets(rech, "{% for product in products %}", QK_COFFRET_RECH)
        rech = rech.replace("{% paginate search.results", "{%- assign qk_termes = search.terms -%}\n    {% paginate search.results", 1)
    liquides["sections/search-results.liquid"] = rech
    pred = fichiers["snippets/predictive-search-products-list.liquid"]
    if "qk-coffrets" not in pred:
        tete, sep, corps = pred.partition("{%- enddoc -%}")
        if not sep:
            tete, sep, corps = "", "", pred
        pred = tete + sep + "\n{%- assign qk_termes = predictive_search.terms -%}" + corps
        pred = pred.replace(
            "{% for product in products limit: limit %}",
            "{% for product in products limit: limit %}{%- comment -%}qk-coffrets{%- endcomment -%}" + QK_COFFRET_RECH)
    liquides["snippets/predictive-search-products-list.liquid"] = pred

    # ---------- feuille de style ----------
    lay = fichiers["layout/theme.liquid"]
    # favoris (08/11/2026) : cœurs sur les cartes et la fiche, page /pages/favoris, liste gardée dans le navigateur
    if "qk-favoris.js" not in lay:
        lay = lay.replace("</head>", "    <script src=\"{{ 'qk-favoris.js' | asset_url }}\" defer></script>\n  </head>", 1)
    # « Complète ta commande » dans le panier (13/11/2026)
    if "qk-paiement.js" not in lay:  # 15/11/2026 : Bancontact d'abord dans le panier, autres moyens derrière un bouton
        lay = lay.replace("</head>", "    <script type=\"module\" src=\"{{ 'qk-paiement.js' | asset_url }}\"></script>\n  </head>", 1)
    # 20/11/2026 (Amine) : plus de carte Mondial Relay dans le panier (« ça ne fluidifie pas l'expérience client ») ;
    # sans choix, le point relais le plus proche de l'adresse est pris (CGV art. 4.1)
    lay = lay.replace("    <script type=\"module\" src=\"{{ 'qk-relais-tiroir.js' | asset_url }}\"></script>\n", "")
    if "qk-bancontact-logo" not in lay:
        lay = lay.replace("</body>", "  <template id=\"qk-bancontact-logo\">{{ 'bancontact' | payment_type_svg_tag }}</template>\n  </body>", 1)
    if "QK_SUR_COMMANDE" not in lay:  # 14/11/2026 : fiche propre au 2e grossiste → note « Bon plan » sur toute la fiche
        lay = lay.replace("</head>", "    {%- if template.name == 'product' and product.tags contains 'sur-commande' -%}<script>window.QK_SUR_COMMANDE = true;</script>{%- endif -%}\n  </head>", 1)
    if "QK_BF" not in lay:  # 17/11/2026 : Black Friday -10 % (27-30/11) : ligne sous le prix des fiches de la sélection
        lay = lay.replace("</head>", "    {%- if template.name == 'product' -%}{%- assign qk_bf_h = product.collections | map: 'handle' -%}{%- if qk_bf_h contains 'black-friday' -%}<script>window.QK_BF = {{ 'now' | date: '%Y%m%d' }};</script>{%- endif -%}{%- endif -%}\n  </head>", 1)
    if "qk-bf.js" not in lay:
        lay = lay.replace("</head>", "    <script type=\"module\" src=\"{{ 'qk-bf.js' | asset_url }}\"></script>\n  </head>", 1)
    if "qk-b2b.js" not in lay:  # 29/11/2026 : Qosmi Wholesale, un pro connecté voit les prix HT
        lay = lay.replace("</head>", "    {%- if customer and customer.b2b? -%}<script type=\"module\" src=\"{{ 'qk-b2b.js' | asset_url }}\"></script>{%- endif -%}\n  </head>", 1)
    if "qk-bonplan.js" not in lay:  # 14/11/2026 : option « Bon plan » (cachée si épuisée, délai expliqué)
        lay = lay.replace("</head>", "    <script type=\"module\" src=\"{{ 'qk-bonplan.js' | asset_url }}\"></script>\n  </head>", 1)
    if "qk-cadeau.js" not in lay:  # 13/11/2026 : message cadeau dans le panier
        lay = lay.replace("</head>", "    <script type=\"module\" src=\"{{ 'qk-cadeau.js' | asset_url }}\"></script>\n  </head>", 1)
    if "qk-complete.js" not in lay:
        lay = lay.replace("</head>", "    <script>window.QK_COMPLETE = { odeurs: \"{{ 'qk-odeurs.js' | asset_url }}\", outils: \"{{ 'qk-odeurs-outils.js' | asset_url }}\" };</script>\n"
                                     "    <script type=\"module\" src=\"{{ 'qk-complete.js' | asset_url }}\"></script>\n  </head>", 1)
    # retour après la vérification anti-robot de Shopify (13/11/2026) : si un formulaire Qosmi a noté sa page de retour
    # (sessionStorage « qk-retour », 15 min) et que le client atterrit ailleurs, on le renvoie vers la page de confirmation
    if "qk-retour" not in lay:
        lay = lay.replace("</head>", "    <script>/* qk-retour */(function(){try{var r=JSON.parse(sessionStorage.getItem('qk-retour')||'null');"
                                     "if(!r||Date.now()-r.t>9e5){sessionStorage.removeItem('qk-retour');return;}"
                                     "var apres=/customer_posted=true/.test(location.search)||document.referrer.indexOf('/challenge')>=0;"
                                     "if(!apres)return;sessionStorage.removeItem('qk-retour');"
                                     "if(location.pathname+location.search!==r.url)location.replace(r.url);}catch(e){}})();</script>\n  </head>", 1)
    if "qk-inscription" not in lay:  # 17/11/2026 : fenêtre d'inscription aux e-mails (cadeau de bienvenue, Black Friday)
        lay = lay.replace("</body>", "  {% render 'qk-inscription' %}\n  </body>", 1)
    if "qk-fetes" not in lay:  # 07/12/2026 (Amine) : fenêtre « Qosmi fermé pendant les fêtes » (s'éteint seule le 04/01/2027)
        lay = lay.replace("</body>", "  {% render 'qk-fetes' %}\n  </body>", 1)
    if "qosmi-rk.css" not in lay:
        lay = lay.replace("</head>", "    {{ 'qosmi-rk.css' | asset_url | stylesheet_tag }}\n  </head>", 1)
    # image de partage (réseaux sociaux, WhatsApp) quand la page n'a pas d'image propre (demande d'Amine du 08/11/2026)
    if "qk-partage" not in lay:
        lay = lay.replace("</head>", PARTAGE + "  </head>", 1)
    # FAQ des articles du Journal en données structurées (08/11/2026)
    if "qk-faq-ld" not in lay:
        lay = lay.replace("</head>", FAQ_LD + "  </head>", 1)
    # données de livraison (23/11/2026) : remplacées à chaque passage (FR livraison, NL levering, EN shipping)
    import re as _re0
    lay = _re0.sub(r"    \{%- comment -%\}qk-livraison-ld\{%- endcomment -%\}.*?\{%- endif -%\}\n", "", lay, flags=_re0.S)
    lay = lay.replace("</head>", LIVRAISON_LD + "  </head>", 1)
    # 17/11/2026 : « qosmi » corrigé en « kosmi » par Google → nom de marque, autres noms, logo, Instagram, WebSite (nom du site)
    import re as _re
    lay = _re.sub(r"    \{%- if request\.page_type == 'index' -%\}<script type=\"application/ld\+json\" id=\"qk-org-ld\">.*?\{%- endif -%\}\n", "", lay, flags=_re.S)
    lay = _re.sub(r"    \{%- comment -%\}qk-org-ld\{%- endcomment -%\}.*?\{%- comment -%\}/qk-org-ld\{%- endcomment -%\}\n", "", lay, flags=_re.S)  # 25/11/2026 : sur toutes les pages
    lay = lay.replace("</head>", ORG_LD + "  </head>", 1)
    # titre et méta-description de l'accueil FR : dans le fichier qui écrit <title>
    if "Parfums de marque et de niche en Belgique" not in lay + fichiers.get("snippets/meta-tags.liquid", ""):
        if "<title" in fichiers.get("snippets/meta-tags.liquid", ""):
            liquides["snippets/meta-tags.liquid"] = ACCUEIL_FR + fichiers["snippets/meta-tags.liquid"]
        elif "<title" in lay:
            lay = ACCUEIL_FR + lay
        else:
            print("  (titre de l'accueil : balise <title> introuvable, rien changé)")
    # 26/11/2026 (audit SEO) : frais de livraison des 9 pays aussi sur les fiches produit (même @id que la boutique)
    lay = _re0.sub(r"    \{%- comment -%\}qk-livraison-produit-ld\{%- endcomment -%\}.*?\{%- endif -%\}\n", "", lay, flags=_re0.S)
    _ship = _re0.search(r"<script type=\"application/ld\+json\">.*?</script>", LIVRAISON_LD, _re0.S).group(0)
    lay = lay.replace("</head>", "    {%- comment -%}qk-livraison-produit-ld{%- endcomment -%}{%- if request.page_type == 'product' -%}" + _ship + "{%- endif -%}\n  </head>", 1)
    # 26/11/2026 : vérification Bing Webmaster Tools (qosmi.nl ; qosmi.be est vérifié par l'import Search Console)
    if "msvalidate.01" not in lay:
        lay = lay.replace("</head>", "    {%- if request.page_type == 'index' -%}<meta name=\"msvalidate.01\" content=\"A252B7BA294BAC727EBE6AE61402D2A5\" />{%- endif -%}\n  </head>", 1)
    if "qk-collection-ld" not in lay:  # 26/11/2026 : fil d'Ariane + liste de produits des collections (données structurées)
        lay = lay.replace("</head>", "    {%- if request.page_type == 'collection' -%}{% render 'qk-collection-ld', collection: collection %}{%- endif -%}\n  </head>", 1)
    liquides["layout/theme.liquid"] = lay
    # titres et descriptions : qosmi.nl dit « Nederland », plus de « Parfums Parfums de Marly »
    meta = liquides.get("snippets/meta-tags.liquid", fichiers.get("snippets/meta-tags.liquid"))
    if meta and "<title" in meta:
        meta = _re0.sub(r"\{%- comment -%\}qk-meta-marche\{%- endcomment -%\}.*?\{%- comment -%\}/qk-meta-marche\{%- endcomment -%\}", "", meta, flags=_re0.S)
        if meta.startswith(ACCUEIL_FR):
            meta = ACCUEIL_FR + QK_META_MARCHE + meta[len(ACCUEIL_FR):]
        else:
            meta = QK_META_MARCHE + meta
        # 26/11/2026 (audit) : pas de retour à la ligne dans <title>, og:image en https, og:price:amount avec un point
        meta = _re0.sub(r"<title>(.*?)</title>", lambda m: "<title>" + _re0.sub(r"\s*\n\s*", "", m.group(1)) + "</title>",
                        meta.replace("{{ page_title }}", "{{ page_title | strip }}", 1), count=1, flags=_re0.S)
        meta = _re0.sub(r'(property="og:image(?::secure_url)?"\s*content=")http:', r"\1https:", meta)
        meta = _re0.sub(r'(property="og:price:amount"\s*content=")\{\{\s*([\w.]+?)\.price\s*\|[^}]*money[^}]*\}\}',
                        r"\1{{ \2.price | divided_by: 100.0 | round: 2 }}", meta)
        liquides["snippets/meta-tags.liquid"] = meta
    else:
        print("  (meta-tags.liquid introuvable : titres qosmi.nl non corrigés)")
    # en-tête : un seul H1 (celui du bandeau d'accueil) et plus de 2e bloc « Organization » (doublon de qk-org-ld)
    hdr = fichiers.get("sections/header.liquid")
    if hdr:
        n0 = len(hdr)
        hdr = hdr.replace('<h1 class="visually-hidden">{{ shop.name }}</h1>', '<p class="visually-hidden">{{ shop.name }}</p>')
        k = hdr.find('"@type": "Organization"')
        if k > 0:
            a = hdr.rfind('<script type="application/ld+json">', 0, k)
            b = hdr.find("</script>", k)
            if a > 0 and b > k and k - a < 300:
                hdr = hdr[:a] + "{%- comment -%}qk : bloc Organization retiré (doublon, audit SEO 26/11/2026){%- endcomment -%}" + hdr[b + 9:]
        print("  en-tête : H1 caché -> p, Organization retiré (%d -> %d caractères)" % (n0, len(hdr)))
        liquides["sections/header.liquid"] = hdr
    blog = fichiers.get("sections/main-blog-post.liquid")
    if blog:
        # 26/11/2026 : le bloc contient lui-même « {{ article | structured_data }} » -> on teste d'abord le repère, et on remplace
        # tout le bloc (du 1er repère au DERNIER {{ qk_ad }}), ce qui répare aussi un bloc imbriqué par un passage précédent
        if "qk-article-ld" in blog:
            a = blog.index("{%- comment -%}qk-article-ld{%- endcomment -%}")
            b = blog.rindex("{{ qk_ad }}") + len("{{ qk_ad }}")
            liquides["sections/main-blog-post.liquid"] = blog[:a] + QK_ARTICLE_LD + blog[b:]
            print("  articles : données structurées mises à jour")
        elif "{{ article | structured_data }}" in blog:
            liquides["sections/main-blog-post.liquid"] = blog.replace("{{ article | structured_data }}", QK_ARTICLE_LD, 1)
            print("  articles : données structurées corrigées")
    pinfo = fichiers.get("sections/product-information.liquid")
    if pinfo:
        # 26/11/2026 : même piège que pour les articles (bloc imbriqué à chaque passage -> champs répétés) : repère d'abord
        if "qk-produit-ld" in pinfo:
            a = pinfo.index("{%- comment -%}qk-produit-ld{%- endcomment -%}")
            b = pinfo.rindex("{{ qk_sd }}") + len("{{ qk_sd }}")
            n = pinfo.count("qk-produit-ld")
            liquides["sections/product-information.liquid"] = pinfo[:a] + QK_PRODUIT_LD + pinfo[b:]
            print("  fiche produit : données structurées mises à jour (%d bloc(s) imbriqué(s) ramené(s) à 1)" % n)
        elif "{{ closest.product | structured_data }}" in pinfo:
            liquides["sections/product-information.liquid"] = pinfo.replace("{{ closest.product | structured_data }}", QK_PRODUIT_LD, 1)
            print("  fiche produit : données structurées corrigées")
    pm = fichiers.get("snippets/product-media.liquid")
    if pm and "qk-taille-mobile" not in pm:
        # 26/11/2026 : sur téléphone la photo de fiche n'occupe que 64 % de la largeur (qosmi-rk.css) ; Horizon annonçait
        # 100vw, donc le téléphone chargeait une image 1200 px pour 250 px affichés
        liquides["snippets/product-media.liquid"] = ("{%- comment -%}qk-taille-mobile{%- endcomment -%}"
            "{%- if sizes contains 'calc(100vw - ' -%}{%- assign qk_t = sizes | split: ', ' -%}"
            "{%- if qk_t.last == '100vw' -%}{%- assign sizes = sizes | remove_last: '100vw' | append: '64vw' -%}{%- endif -%}{%- endif -%}\n" + pm)
        print("  fiche produit : taille de photo annoncée 64vw sur téléphone")

    # ---------- accueil ----------
    e, d = lire(fichiers["templates/index.json"])
    d["sections"] = {
        "qk_hero": {"type": "qk-hero", "settings": {
            "titre": "Ton parfum,", "titre_doux": "au juste prix.",
            "texte": "Parfums de marque et de niche, 100 % authentiques.", "bouton": "Découvrir",
            "lien": "shopify://collections/parfums", "hauteur": 85,
            # 30/11/2026 (Amine : « enlève la vidéo avec les notes… fais une image comme ICI Paris XL avec un parfum qu'on vend ») :
            # photo de flacons en vente sur Qosmi (Sauvage, Libre, La Vie est Belle, Good Girl, Eros), fond blanc papier + paillettes,
            # texte foncé. Ancienne vidéo : décommenter les lignes « video » ci-dessous.
            "image": "shopify://shop_images/qosmi-hero-flacons.jpg",
            "image_mobile": "shopify://shop_images/qosmi-hero-flacons-mobile.jpg",
            "texte_sombre": True,
            # 29/11/2026 (demande d'Amine) : nouvelle vidéo « notes de parfum » faite à partir de photos d'ingrédients (Pixabay),
            # 4K pour ordinateur, 1080x1920 native pour téléphone. RETOUR ARRIÈRE si Amine n'aime pas : remettre
            # video = qosmi-hero-ingredients-4k.mp4, video_mobile = qosmi-hero-mobile.mp4 et video_mobile_leger =
            # https://cdn.shopify.com/videos/c/vp/41c5006435394219a269968ed0394031/41c5006435394219a269968ed0394031.HD-720p-1.6Mbps-102877473.mp4
            # "video": "shopify://files/videos/qosmi-hero-ocean.mp4",  # 30/11 v4 mer turquoise, 1920x1080 2,2 Mo (v3 anthracite : qosmi-hero-notes-v3.mp4 ; v2 : qosmi-hero-notes-v2.mp4)
            # "video_mobile": "shopify://files/videos/qosmi-hero-ocean-mobile.mp4",  # v3 : qosmi-hero-notes-v3-mobile.mp4
            # Shopify ramène la vidéo portrait à 606x1080 : la version 1080x1920 d'origine est servie comme fichier simple (action video-brute)
            # "video_mobile_leger": "https://cdn.shopify.com/s/files/1/0989/9140/7428/files/qosmi-hero-ocean-mobile-hd.mp4?v=1795995892",  # 720x1280 1,2 Mo ; v3 : …/qosmi-hero-notes-v3-mobile-hd.mp4?v=1795924023
            # carrousel : 2e image = « Le parfum du jour » (08/11/2026)
            "dujour_titre": "Le parfum du jour", "dujour_compte": "Prochain parfum dans", "produits": DU_JOUR, "duree": 7}},
        "qk_favoris": {"type": "qk-onglets", "settings": {
            "titre": "Favoris", "nombre": 10, "vedettes": "\n".join(VEDETTES),
            "texte": "Les parfums qu'on nous demande le plus. Une sélection de grandes maisons et de niche, choisie avec soin."},
            "blocks": {
                "o1": {"type": "onglet", "settings": {"collection": "niche", "label": "Niche", "produits": NICHE_VEDETTES}},
                "o2": {"type": "onglet", "settings": {"collection": "parfums-femme", "label": "Femme", "produits": FEMME_VEDETTES}},
                "o3": {"type": "onglet", "settings": {"collection": "parfums-homme", "label": "Homme", "produits": HOMME_VEDETTES}},
                "o4": {"type": "onglet", "settings": {"collection": "parfums-mixtes", "label": "Mixte", "produits": MIXTE_VEDETTES}},  # testeurs en suspens (08/11)
                "o5": {"type": "onglet", "settings": {"collection": "parfums-arabes", "label": "Arabes", "produits": ARABES_VEDETTES}},
                "o6": {"type": "onglet", "settings": {"collection": "coffrets", "label": "Coffrets", "produits": COFFRETS_VEDETTES}}},
            "block_order": ["o1", "o2", "o3", "o4", "o5", "o6"]},
        "qk_banniere": {"type": "qk-banniere", "settings": {
            "titre": "Les incontournables", "lien_texte": "Voir la niche", "lien": "shopify://collections/niche",
            "image": "shopify://shop_images/qosmi-banniere-niche.jpg",
            "image_mobile": "shopify://shop_images/qosmi-banniere-niche-mobile.jpg",
            "alt": "Parfums de Marly Layton, Maison Francis Kurkdjian Baccarat Rouge 540, Xerjoff Erba Pura, Nishane Hundred Silent Ways et Creed Aventus"}},
        "qk_tuiles": {"type": "qk-tuiles", "settings": {"titre": ""}, "blocks": {
            "t1": {"type": "tuile", "settings": {"collection": "niche", "titre": "Parfums de niche",
                                                 "produit": "sospiro-vibrato-eau-de-parfum-mixte",
                                                 "sous_titre": "Xerjoff, Nishane, Initio, Parfums de Marly et plus"}},
            "t2": {"type": "tuile", "settings": {"collection": "parfums-homme", "titre": "Parfums homme",  # testeurs en suspens (08/11)
                                                 "produit": "dior-sauvage-elixir-parfum-pour-homme",
                                                 "sous_titre": "Dior, Chanel, Tom Ford et plus"}},
            "t3": {"type": "tuile", "settings": {"collection": "parfums-mixtes", "titre": "Parfums mixtes",
                                                 "produit": "acqua-di-parma-colonia-eau-de-cologne-mixte",
                                                 "sous_titre": "À porter par tout le monde"}},
            "t4": {"type": "tuile", "settings": {"collection": "parfums-femme", "titre": "Parfums femme",
                                                 "produit": "chanel-coco-mademoiselle-eau-de-parfum-pour-femme",
                                                 "sous_titre": "Chanel, Dior, Guerlain et plus"}}},
            "block_order": ["t1", "t2", "t3", "t4"]},
        "qk_marques": {"type": "qk-marques", "settings": {
            "titre": "Marques", "liste": "\n".join(marques_bande(marques)), "logos": logos_slugs(), "maximum": 40,
            "tout_texte": "Toutes les marques", "tout_texte_nl": "Alle merken", "tout_lien": "/pages/marques",
            "texte": "Des parfums originaux et neufs, des grandes maisons aux créateurs de niche."}},
        # 13/11/2026 : bloc Noël vers le guide cadeaux (demande d'Amine), à retirer après les fêtes
        "qk_amb_noel": ambiance("qosmi-decor-coffret-noel.jpg", "Coffret cadeau en carton, papier de soie et anis étoilé", "gauche",
            ("Noël", "Idées cadeaux parfum", "Des coffrets, des parfums pour tous les budgets et de l'aide pour choisir celui qui lui ressemble. "
             "Tu peux aussi ajouter un petit mot au moment de commander.", "Voir le guide cadeaux"),
            ("Kerst", "Parfum cadeau-ideeën", "Geschenksets, parfums voor elk budget en hulp om de geur te kiezen die bij die persoon past. "
             "Je kunt bij je bestelling ook een kort berichtje toevoegen.", "Bekijk de cadeaugids"),
            "/pages/idees-cadeaux-noel"),
        "qk_amb_journal": ambiance(3, "Main qui vaporise un parfum", "droite",
            ("Le Magazine", "Le bon geste", "Conseils pour bien porter ton parfum, matières premières, portraits de parfumeurs : tout ce qu'il faut savoir avant de choisir.", "Lire le Magazine"),
            ("Het Magazine", "De juiste reflex", "Tips om je parfum goed te dragen, grondstoffen, portretten van parfumeurs: alles wat je moet weten voor je kiest.", "Lees het Magazine"),
            "/blogs/journal"),
        "qk_amb_arabes": ambiance(4, "Flacons de parfum dorés dans la lumière", "gauche",
            ("Parfums arabes", "L'Orient en flacon", "Oud, ambre, vanille, rose : Lattafa, Armaf, Al Haramain, Afnan et bien d'autres maisons des Émirats.", "Découvrir"),
            ("Arabische parfums", "Het Oosten in een flacon", "Oud, amber, vanille, roos: Lattafa, Armaf, Al Haramain, Afnan en nog veel meer huizen uit de Emiraten.", "Ontdek"),
            "/collections/parfums-arabes"),
        # 13/11/2026 : photo d'Amine (Gemini) « flacons sur une console en marbre », vidéo de l'accueil gardée
        "qk_apropos": ambiance("qosmi-accueil-flacons.jpg", "Flacons de parfum sur une console en marbre, pétales séchés et branche d'olivier", "droite",
            ("À propos", "Qosmi", "Qosmi, c'est une parfumerie en ligne belge, simple et honnête : des parfums 100 % authentiques, neufs, au juste prix. "
             "On choisit les maisons qu'on aime, des grands classiques aux créateurs de niche, et on te les livre en Belgique, aux Pays-Bas, au Luxembourg et en France.", "Voir tous les parfums"),
            ("Over ons", "Qosmi", "Qosmi is een Belgische online parfumerie, eenvoudig en eerlijk: 100% originele, nieuwe parfums tegen de juiste prijs. "
             "We kiezen de huizen die we graag hebben, van grote klassiekers tot nichecreateurs, en leveren ze in België, Nederland, Luxemburg en Frankrijk.", "Alle parfums"),
            "/collections/parfums"),
        "qk_apropos_ancien": {"type": "qk-texte", "disabled": True, "settings": {
            "surtitre": "À propos", "titre": "Qosmi",
            "texte": "<p>Qosmi, c'est une parfumerie en ligne belge, simple et honnête : des parfums 100 % authentiques, "
                     "neufs, au juste prix. On choisit les maisons qu'on aime, des grands classiques aux créateurs de niche, "
                     "et on te les livre en Belgique, aux Pays-Bas, au Luxembourg et en France.</p>",
            "lien_texte": "Voir tous les parfums", "lien": "shopify://collections/parfums", "alignement": "centre"}},
    }
    d["order"] = ["qk_hero", "qk_favoris", "qk_amb_noel", "qk_amb_journal", "qk_banniere", "qk_tuiles", "qk_amb_arabes", "qk_marques", "qk_apropos", "qk_apropos_ancien"]
    jsons["templates/index.json"] = ecrire(e, d)

    # ---------- fiche produit ----------
    e, d = lire(fichiers["templates/product.json"])
    main = d["sections"]["main"]
    if "media-gallery" in main["blocks"]:
        # 22/11/2026 (Amine) : les photos défilent en carrousel (flèches + vignettes), plus l'une sous l'autre
        main["blocks"]["media-gallery"]["settings"].update({
            "media_columns": "one", "large_first_image": True, "media_presentation": "carousel",
            "icons_style": "arrow", "slideshow_controls_style": "thumbnails", "thumbnail_position": "bottom",
            "slideshow_mobile_controls_style": "dots", "aspect_ratio": "1"})
    det = main["blocks"]["product-details"]
    grp_id = next(k for k, b in det["blocks"].items() if b["type"] == "group")
    grp = det["blocks"][grp_id]
    for k in [k for k, b in grp["blocks"].items() if b["type"] == "text"]:
        del grp["blocks"][k]
    grp["blocks"]["qk_titre"] = liquide(
        "{%- assign t = closest.product.title | split: ' — ' -%}{%- assign n = t[0] | remove_first: closest.product.vendor | strip -%}"
        "{%- if n == blank -%}{%- assign n = t[0] -%}{%- endif -%}"
        # 10/11/2026 (SEO) : la marque fait partie du titre principal (H1 « Creed Aventus »), même rendu qu'avant
        "{% render 'qk-etiquette', product: closest.product, classe: 'qk-etiquette--fiche' %}"
        "<div class=\"qk-titre-ligne\"><h1 class=\"qk-titre-produit\"><span class=\"qk-marque-produit\">{{ closest.product.vendor }}</span> {{ n }}</h1>"
        "{% render 'qk-favori', product: closest.product, classe: 'qk-fav--fiche' %}</div>"
        "{%- if t[1] -%}<p class=\"qk-type-produit\">{{ t[1] }}</p>{%- endif -%}")
    grp["block_order"] = ["qk_titre"] + [k for k in grp.get("block_order", grp["blocks"]) if k in grp["blocks"] and k != "qk_titre"]
    for k in ("qosmi_livraison", "qosmi_garanties"):
        det["blocks"].pop(k, None)
    det["blocks"]["qk_livraison"] = liquide(
        "<p class=\"qk-livraison\">{% if request.locale.iso_code == 'nl' %}Afhaalpunt gratis · aan huis € 6,95"
        "{% elsif request.locale.iso_code == 'en' %}Pickup point free · home delivery €6.95"
        "{% else %}" + LIVRAISON + "{% endif %}</p>")
    # 02/12/2026 (Amine : « oui vasy ») : date de livraison estimée selon le jour et le format choisi.
    # Grossiste principal (SKU QS-<chiffres>) : commandé lundi + mercredi à l'aube (clôtures dimanche et mardi minuit),
    # livré 3 à 5 jours ouvrables après la commande au grossiste ; Bons plans (QS-B/C/D) : commandés le lundi, livrés 3 à 4
    # jours ouvrables après ; stock propre (QD-) : 1 à 3 jours ouvrables. +1 jour vers les Pays-Bas et la France (selon le
    # domaine). 4e grossiste (QS-E/F/G) : commandé lundi + mercredi avant 15 h, enlevé le jour même, transport ~4 jours
    # ouvrables (02/12) → livré 5 à 7 jours ouvrables après la commande au grossiste. Formats épuisés : rien d'affiché. Aucun SKU dans la page : seulement le type.
    det["blocks"]["qk_delai"] = liquide(
        "<p class=\"qk-livraison qk-delai\" data-qk-delai data-lang=\"{{ request.locale.iso_code }}\" hidden></p>"
        "<script type=\"application/json\" data-qk-delais>{ {%- for v in closest.product.variants -%}"
        "{%- assign qk_t = '' -%}{%- assign qk_p = v.sku | slice: 0, 4 -%}{%- assign qk_c = v.sku | slice: 3, 1 -%}"
        "{%- if v.sku contains 'QD-' -%}{%- assign qk_t = 's' -%}"
        "{%- elsif qk_p == 'QS-B' or qk_p == 'QS-C' or qk_p == 'QS-D' -%}{%- assign qk_t = 't' -%}"
        "{%- elsif qk_p == 'QS-E' or qk_p == 'QS-F' or qk_p == 'QS-G' -%}{%- assign qk_t = 'n' -%}"
        "{%- elsif qk_p contains 'QS-' and qk_c != blank and '0123456789' contains qk_c -%}{%- assign qk_t = 'l' -%}{%- endif -%}"
        "{%- unless v.available -%}{%- assign qk_t = '' -%}{%- endunless -%}"
        "\"{{ v.id }}\":\"{{ qk_t }}\"{%- unless forloop.last -%},{%- endunless -%}{%- endfor -%} }</script>"
        "<script>(function(){var d=document.querySelector('[data-qk-delais]'),p=document.querySelector('[data-qk-delai]');if(!d||!p)return;"
        "var m={};try{m=JSON.parse(d.textContent)}catch(e){return}"
        "var FER=['2026-12-25','2027-01-01','2027-03-29','2027-05-06','2027-05-17','2027-07-21','2027-11-01','2027-11-11','2027-12-25'];"
        "var SL=['2026-12-23','2026-12-24','2026-12-26','2026-12-27','2026-12-31'];"
        "function iso(x){return x.getFullYear()+'-'+('0'+(x.getMonth()+1)).slice(-2)+'-'+('0'+x.getDate()).slice(-2)}"
        "function ok(x,f){var j=x.getDay();return j>0&&j<6&&FER.indexOf(iso(x))<0&&(!f||SL.indexOf(iso(x))<0)}"
        "function plus(x,n,f){var y=new Date(x);while(n>0){y.setDate(y.getDate()+1);if(ok(y,f))n--}return y}"
        "var L=(p.getAttribute('data-lang')||'fr').slice(0,2),loc=L==='nl'?'nl-BE':L==='en'?'en-GB':'fr-BE';"
        "var h=location.hostname,P=/\\.nl$/.test(h)?'NL':/\\.fr$/.test(h)?'FR':'BE',e=P==='BE'?0:1;"
        "var PN={fr:{BE:'en Belgique',NL:'aux Pays-Bas',FR:'en France'},nl:{BE:'in België',NL:'in Nederland',FR:'in Frankrijk'},en:{BE:'in Belgium',NL:'in the Netherlands',FR:'in France'}}[L]||{};"
        "function f(x){return new Intl.DateTimeFormat(loc,{weekday:'long',day:'numeric',month:'long'}).format(x)}"
        "function jr(x){return new Intl.DateTimeFormat(loc,{weekday:'long'}).format(x)}"
        "var b=new Date(new Date().toLocaleString('en-US',{timeZone:'Europe/Brussels'})),a=new Date(b.getFullYear(),b.getMonth(),b.getDate());"
        "function texte(t){if(!t)return '';var c,ma,o=P==='BE'?PN.BE:PN[P];"
        # stock propre : 5 jours ouvrables max (6 hors Belgique) ; grossiste principal et 4e grossiste : prochaine commande
        # groupée (lundi ou mercredi) + 9 jours ouvrables (10 hors Belgique ; grossiste principal : les 4 premiers sautent
        # ses fermetures de fin d'année, pas les 5 suivants) ; Bons plans : lundi suivant + 7 (8).
        # → au pire 12 jours ouvrables en Belgique, 13 ailleurs (annonce officielle du 05/12 : 7-12 BE, 8-13 NL/LU/FR).
        # 08/12/2026 : Bons plans (fournisseur fermé : dernier envoi le 16/12, reprise le 04/01/2027) → commande du 04/01 + 2 jours de marge.
        "if(t==='s'){ma=plus(a,5+e,true)}else{var g=(t==='l'||t==='n');c=new Date(a);do{c.setDate(c.getDate()+1)}while(g?!(c.getDay()===1||c.getDay()===3):c.getDay()!==1);"
        "while(!ok(c,t==='l'))c.setDate(c.getDate()+1);var x2=0;if(t==='t'&&iso(c)>'2026-12-16'&&iso(c)<'2027-01-04'){c=new Date(2027,0,4);x2=2}"
        "ma=t==='l'?plus(plus(c,4,true),5+e):plus(c,(t==='t'?7+x2:9)+e)}"
        "return L==='nl'?'Uiterlijk geleverd op '+f(ma)+' ('+o.replace(/^in /,'')+').':L==='en'?'Delivered by '+f(ma)+' at the latest ('+o.replace(/^in (the )?/,'')+').':'Livraison au plus tard le '+f(ma)+' ('+o.replace(/^(en|aux) /,'')+').'}"
        "var der=null;function maj(){var g=document.querySelector('form[action*=\"/cart/add\"] [name=id]');"
        "var id=(g&&g.value)||new URLSearchParams(location.search).get('variant')||Object.keys(m)[0]||'';if(id===der)return;der=id;"
        "var x=texte(m[id]);var q=document.querySelector('[data-qk-delai]');if(!q)return;if(x){q.textContent=x;q.hidden=false}else{q.hidden=true}}"
        "document.addEventListener('variant:update',function(){setTimeout(maj,50)});document.addEventListener('change',function(){setTimeout(maj,80)});"
        "window.addEventListener('popstate',maj);setInterval(maj,800);maj();})();</script>")
    det["blocks"]["qk_rassurance"] = liquide(
        "<div class=\"qk-rassurance\">{% if request.locale.iso_code == 'nl' %}"
        "<span><a href=\"{{ pages['authenticite'].url | default: '/nl/pages/echtheid' }}\">Origineel parfum, nieuw, met aankoopfactuur</a></span><span>14 dagen om van gedachten te veranderen (ongeopende fles)</span>"
        "<span>Betalen met Bancontact, kaart of Apple Pay</span>{% elsif request.locale.iso_code == 'en' %}"
        "<span><a href=\"{{ pages['authenticite'].url | default: '/en/pages/authenticity' }}\">Original fragrance, new, with purchase invoice</a></span><span>14 days to change your mind (unopened bottle)</span>"
        "<span>Pay with Bancontact, card or Apple Pay</span>{% else %}"
        "<span><a href=\"{{ pages['authenticite'].url | default: '/pages/authenticite' }}\">Parfum original, neuf, avec facture d'achat</a></span><span>14 jours pour changer d'avis (flacon non ouvert)</span>"
        "<span>Paiement Bancontact, carte ou Apple Pay</span>{% endif %}</div>")
    det["blocks"]["qk_gpsr"] = liquide("{% render 'qk-gpsr', product: closest.product %}")
    # 29/11/2026 (Amine : « vasy affiche le ») : code EAN du format choisi, en petit sous les garanties (recherches par
    # code-barres, preuve du produit exact). Il suit le format choisi : liste format → EAN dans la page, mise à jour au changement.
    det["blocks"]["qk_ean"] = liquide(
        "{%- assign qk_v = closest.product.selected_or_first_available_variant -%}"
        "<p class=\"qk-ean\" data-qk-ean{% if qk_v.barcode == blank %} hidden{% endif %}>EAN : <span>{{ qk_v.barcode }}</span></p>"
        "<script type=\"application/json\" data-qk-eans>{ {%- for v in closest.product.variants -%}\"{{ v.id }}\":{{ v.barcode | json }}"
        "{%- unless forloop.last -%},{%- endunless -%}{%- endfor -%} }</script>"
        "<script>(function(){var d=document.querySelector('[data-qk-eans]'),p=document.querySelector('[data-qk-ean]');if(!d||!p)return;"
        "var m={};try{m=JSON.parse(d.textContent)}catch(e){return}var der='';"
        "function maj(){var f=document.querySelector('form[action*=\"/cart/add\"] [name=id]');"
        "var id=(f&&f.value)||new URLSearchParams(location.search).get('variant')||'';if(!id||id===der)return;der=id;var e=m[id];"
        "var q=document.querySelector('[data-qk-ean]');if(!q)return;if(e){q.querySelector('span').textContent=e;q.hidden=false}else{q.hidden=true}}"
        "document.addEventListener('variant:update',function(){setTimeout(maj,50)});document.addEventListener('change',function(){setTimeout(maj,80)});"
        "window.addEventListener('popstate',maj);setInterval(maj,800);maj();})();</script>")
    # Profil du parfum (13/11/2026) : saison, tenue, sillage, occasions, pyramide (métachamp qosmi.profil)
    det["blocks"]["qk_profil"] = liquide("{% render 'qk-profil', product: closest.product %}")
    # « Acheter maintenant » (demande d'Amine du 08/11/2026) : remplace « Acheter avec Shop », qui demandait de se connecter.
    # Ajoute le format choisi au panier et ouvre la page panier. Le bouton Shop Pay est masqué en CSS (.shopify-payment-button).
    det["blocks"]["qk_acheter"] = liquide(ACHETER)
    # 25/11/2026 (Amine : trop de défilement sur ordinateur) : sur grand écran, la pyramide, la description et la sécurité
    # du produit passent sous la photo (colonne de gauche) ; sur mobile rien ne bouge.
    det["blocks"]["qk_sous_photo"] = liquide(
        "<script>(function(){function go(){if(!window.matchMedia('(min-width: 990px)').matches)return;"
        "var m=document.querySelector('.product-information__media');var d=document.querySelector('.product-details');"
        "if(!m||!d||m.querySelector('.qk-sous-photo'))return;var box=document.createElement('div');box.className='qk-sous-photo';"
        "var items=[];var p=d.querySelector('.qk-profil');if(p)items.push(p.parentElement||p);"
        "d.querySelectorAll('rte-formatter.text-block').forEach(function(t){if(t.querySelector('.qk-desc-profil')||t.textContent.length>160)items.push(t);});"
        "var g=d.querySelector('.qk-gpsr');if(g)items.push(g.parentElement||g);"
        "items.forEach(function(x){if(x&&!box.contains(x))box.appendChild(x);});if(box.children.length)m.appendChild(box);}"
        "if(document.readyState!=='loading')go();else document.addEventListener('DOMContentLoaded',go);})();</script>")
    if not AFFICHER_DATE_FICHE:
        det["blocks"].pop("qk_delai", None)
    ordre = [k for k in det["block_order"] if k in det["blocks"] and not k.startswith("qk_")]
    i = ordre.index(next(k for k in ordre if det["blocks"][k]["type"] == "buy-buttons")) + 1
    det["block_order"] = ordre[:i] + ["qk_acheter", "qk_livraison"] + (["qk_delai"] if AFFICHER_DATE_FICHE else []) + ["qk_rassurance", "qk_ean", "qk_profil", "qk_gpsr"] + ordre[i:] + ["qk_sous_photo"]
    # 25/11/2026 (Amine) : bandeau fil d'Ariane tout en haut de la fiche, pour espacer l'en-tête et la photo
    d["sections"]["qk_fil"] = {"type": "qk-fil", "settings": {}}
    d["order"] = ["qk_fil"] + [k for k in d["order"] if k != "qk_fil"]
    d["sections"]["qk_marque"] = {"type": "qk-texte", "settings": {"mode_marque": True, "alignement": "centre"}}
    d["order"] = [k for k in d["order"] if k != "qk_marque"]
    d["order"].insert(d["order"].index("main") + 1 if "main" in d["order"] else 1, "qk_marque")
    for s in d["sections"].values():
        if s["type"] == "product-recommendations":
            for b in s["blocks"].values():
                if b["type"] == "text":
                    b["settings"]["text"] = "<h3>Tu aimeras aussi</h3>"
    cartes(d)
    d["sections"]["qk_amb"] = ambiance(6, "Flacon de parfum sur une fourrure blanche", "gauche",
        ("Qosmi", "100 % authentique", "Chaque parfum est neuf et d'origine. Livraison en Belgique, aux Pays-Bas, au Luxembourg et en France.", "Nos marques"),
        ("Qosmi", "100% origineel", "Elk parfum is nieuw en origineel. Levering in België, Nederland, Luxemburg en Frankrijk.", "Onze merken"),
        "/pages/marques")
    d["order"] = [k for k in d["order"] if k != "qk_amb"] + ["qk_amb"]
    # « Préviens-moi quand il revient » (12/11/2026) : la section se place d'elle-même sous le bouton d'achat
    d["sections"]["qk_alerte"] = {"type": "qk-alerte", "settings": {}}
    d["order"] = [k for k in d["order"] if k != "qk_alerte"]
    d["order"].insert(d["order"].index("main") + 1 if "main" in d["order"] else 0, "qk_alerte")
    # « Parfums aux notes proches » (12/11/2026) : avant « Tu aimeras aussi » du thème
    d["sections"]["qk_proches"] = {"type": "qk-proches", "settings": {}}
    d["order"] = [k for k in d["order"] if k != "qk_proches"]
    reco = next((k for k in d["order"] if d["sections"][k]["type"] == "product-recommendations"), "qk_amb")
    d["order"].insert(d["order"].index(reco), "qk_proches")
    # Avis clients Judge.me (13/11/2026) : juste avant « Parfums aux notes proches »
    d["sections"]["qk_avis"] = {"type": "qk-avis", "settings": {}}
    d["order"] = [k for k in d["order"] if k != "qk_avis"]
    d["order"].insert(d["order"].index("qk_proches"), "qk_avis")
    jsons["templates/product.json"] = ecrire(e, d)

    # ---------- collections et recherche ----------
    for nom in ("templates/collection.json", "templates/search.json"):
        e, d = lire(fichiers[nom])
        cartes(d)
        if nom == "templates/collection.json":
            # en-tête Qosmi : titre et texte à gauche, image des flacons à droite (demande d'Amine du 08/11/2026) ;
            # l'en-tête d'origine est gardé mais désactivé
            # pages de marque : logo de la maison (config/logos_marques.json, logos Fragrantica vérifiés à la main, 08/11/2026)
            chemin_logos = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "logos_marques.json")
            logos = json.load(open(chemin_logos, encoding="utf-8"))["par_marque"] if os.path.exists(chemin_logos) else {}
            d["sections"]["qk_entete"] = {"type": "qk-entete-collection", "settings": {"logos": "\n".join(sorted(v["slug"] for v in logos.values()))}}
            for k, s in d["sections"].items():
                if k != "qk_entete" and s.get("type") == "section":
                    s["disabled"] = True
            d["order"] = ["qk_entete"] + [k for k in d["order"] if k != "qk_entete"]
        if nom == "templates/collection.json":
            d["sections"]["qk_amb"] = ambiance(2, "Flacons de parfum alignés, en lumière douce", "droite",
                ("Toutes nos marques", "Plus de 100 maisons", "Des grands classiques aux créateurs de niche, retrouve chaque maison sur sa page.", "Voir les marques"),
                ("Al onze merken", "Meer dan 100 huizen", "Van grote klassiekers tot nichecreateurs: elk huis heeft zijn eigen pagina.", "Bekijk de merken"),
                "/pages/marques")
        else:
            d["sections"]["qk_amb"] = ambiance(7, "Reflets dorés d'un flacon de parfum", "gauche",
                ("Besoin d'idées ?", "Le Magazine", "Guides, conseils et parfums du jour pour t'aider à trouver le tien.", "Lire le Magazine"),
                ("Ideeën nodig?", "Het Magazine", "Gidsen, tips en parfums van de dag om de jouwe te vinden.", "Lees het Magazine"),
                "/blogs/journal")
        d["order"] = [k for k in d["order"] if k != "qk_amb"] + ["qk_amb"]
        jsons[nom] = ecrire(e, d)

    # ---------- en-tête ----------
    # ---------- panier : rappel « livraison offerte dès 2 articles » (08/11/2026) ----------
    if "templates/cart.json" in fichiers:
        e, d = lire(fichiers["templates/cart.json"])
        d["sections"].pop("qk_panier_livraison", None)  # 04/12/2026 : plus de livraison offerte dès 2 articles (Amine)
        d["sections"].pop("qk_point_relais", None)  # 20/11/2026 : carte Mondial Relay retirée du panier (Amine)
        if "order" in d:
            d["order"] = [k for k in d["order"] if k != "qk_point_relais"]
        # panier en français et suggestions variées (demande d'Amine du 08/11/2026) : titre « Panier » ; la liste
        # « You may also like » du thème (4 premiers produits du catalogue, tous pareils) est remplacée par qk-suggestions
        for sec in d["sections"].values():
            for b in sec.get("blocks", {}).values():
                if b.get("type") == "_cart-title":
                    b["settings"]["title"] = "Panier"
        for k in [k for k, sec in d["sections"].items() if sec.get("type") == "product-list"]:
            del d["sections"][k]
        d["sections"]["qk_suggestions"] = {"type": "qk-suggestions", "settings": {"titre": "Tu aimeras aussi", "produits": DU_JOUR, "nombre": 8}}
        d["sections"]["qk_amb"] = ambiance(5, "Pivoine blanche dans un petit flacon de verre", "droite",
            ("Un cadeau ?", "Offre un parfum", "Livraison en point relais ou à domicile, en Belgique, aux Pays-Bas, au Luxembourg et en France.", "Idées de parfums"),
            ("Een cadeau?", "Geef een parfum", "Levering in een afhaalpunt of aan huis, in België, Nederland, Luxemburg en Frankrijk.", "Parfumideeën"),
            "/collections/parfums")
        d["order"] = [k for k in d["order"] if k in d["sections"] and k not in ("qk_panier_livraison", "qk_point_relais", "qk_suggestions", "qk_amb")] + ["qk_suggestions", "qk_amb"]
        jsons["templates/cart.json"] = ecrire(e, d)

    e, d = lire(fichiers["sections/header-group.json"])
    for s in d["sections"].values():
        if s["type"] == "header":
            s["settings"].update({"localization_position": "left", "divider_width": 1})
    # bandeau d'annonces : section Qosmi qui défile en continu (demande d'Amine du 08/11/2026), à la place de
    # « header-announcements » de Horizon (diaporama à flèches, texte décentré)
    for cle in [k for k, s in d["sections"].items() if s["type"] == "header-announcements"]:
        del d["sections"][cle]
        d["order"] = [k for k in d["order"] if k != cle]
    d["sections"]["qk_annonces"] = {"type": "qk-annonces", "settings": {"messages": "\n".join(ANNONCES), "duree": 45}}
    d["order"] = ["qk_annonces"] + [k for k in d["order"] if k != "qk_annonces"]
    jsons["sections/header-group.json"] = ecrire(e, d)

    # ---------- pied de page ----------
    e, d = lire(fichiers["sections/footer-group.json"])
    d["sections"] = {"qk_pied": {"type": "qk-pied", "settings": {"menu_parfums": "main-menu", "menu_infos": "footer",
                                                                 "email": "contact@qosmi.be"}}}
    d["order"] = ["qk_pied"]
    jsons["sections/footer-group.json"] = ecrire(e, d)
    return liquides, jsons
