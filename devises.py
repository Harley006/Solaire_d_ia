# -*- coding: utf-8 -*-
"""
Conversion de monnaie selon le pays de la ville choisie.

Tous les calculs du programme sont faits en FCFA ; ce module ne sert qu'à
AFFICHER les montants dans la monnaie locale.

  - pays (code ISO à 2 lettres, fourni par la géolocalisation) -> monnaie
  - taux en ligne (open.er-api.com, gratuit) si le réseau répond,
    sinon taux APPROXIMATIFS de secours (TAUX_SECOURS), à vérifier.
  - l'euro est fixe : 1 EUR = 655,957 FCFA (parité officielle).

Les prix des équipements restent ceux saisis en FCFA (Gabon) : ils sont
seulement convertis pour l'affichage, ce n'est pas un prix local réel.
"""
import time
import requests

# code : (nom, abréviation affichée)
DEVISES = {
    "FCFA": ("Franc CFA", "FCFA"), "EUR": ("Euro", "EUR"),
    "USD": ("Dollar américain", "USD"), "GBP": ("Livre sterling", "GBP"),
    "JPY": ("Yen (Japon)", "JPY"), "CNY": ("Yuan (Chine)", "CNY"),
    "CHF": ("Franc suisse", "CHF"), "CAD": ("Dollar canadien", "CAD"),
    "AUD": ("Dollar australien", "AUD"), "KRW": ("Won sud-coréen", "KRW"),
    "INR": ("Roupie indienne", "INR"), "BRL": ("Réal brésilien", "BRL"),
    "MXN": ("Peso mexicain", "MXN"), "RUB": ("Rouble russe", "RUB"),
    "TRY": ("Livre turque", "TRY"), "AED": ("Dirham des Émirats", "AED"),
    "SAR": ("Riyal saoudien", "SAR"), "MAD": ("Dirham marocain", "MAD"),
    "DZD": ("Dinar algérien", "DZD"), "TND": ("Dinar tunisien", "TND"),
    "EGP": ("Livre égyptienne", "EGP"), "NGN": ("Naira nigérian", "NGN"),
    "GHS": ("Cedi ghanéen", "GHS"), "KES": ("Shilling kényan", "KES"),
    "TZS": ("Shilling tanzanien", "TZS"), "UGX": ("Shilling ougandais", "UGX"),
    "ZAR": ("Rand sud-africain", "ZAR"), "CDF": ("Franc congolais", "CDF"),
    "RWF": ("Franc rwandais", "RWF"), "BIF": ("Franc burundais", "BIF"),
    "ETB": ("Birr éthiopien", "ETB"), "MGA": ("Ariary malgache", "MGA"),
    "MUR": ("Roupie mauricienne", "MUR"), "GNF": ("Franc guinéen", "GNF"),
    "MRU": ("Ouguiya mauritanien", "MRU"), "DJF": ("Franc djiboutien", "DJF"),
    "KMF": ("Franc comorien", "KMF"), "CVE": ("Escudo cap-verdien", "CVE"),
    "XPF": ("Franc Pacifique", "XPF"),
}

# FCFA pour 1 unité. APPROXIMATIFS (secours hors ligne), à vérifier avant usage.
TAUX_SECOURS = {
    "FCFA": 1.0, "EUR": 655.957, "USD": 600.0, "GBP": 760.0, "JPY": 3.9,
    "CNY": 83.0, "CHF": 690.0, "CAD": 430.0, "AUD": 390.0, "KRW": 0.43,
    "INR": 7.0, "BRL": 105.0, "MXN": 33.0, "RUB": 7.5, "TRY": 14.0,
    "AED": 163.0, "SAR": 160.0, "MAD": 60.0, "DZD": 4.5, "TND": 195.0,
    "EGP": 12.0, "NGN": 0.4, "GHS": 40.0, "KES": 4.6, "TZS": 0.23,
    "UGX": 0.16, "ZAR": 33.0, "CDF": 0.21, "RWF": 0.43, "BIF": 0.2,
    "ETB": 4.5, "MGA": 0.13, "MUR": 13.0, "GNF": 0.07, "MRU": 15.0,
    "DJF": 3.4, "KMF": 1.333, "CVE": 5.949, "XPF": 5.497,
}
TAUX_FIXES = {"FCFA": 1.0, "EUR": 655.957, "KMF": 1.333, "CVE": 5.949, "XPF": 5.497}

# Pays (code ISO) -> monnaie
PAYS_DEVISE = {}
for _c in ("GA CM CF TD CG GQ SN CI ML BF BJ TG NE GW").split():
    PAYS_DEVISE[_c] = "FCFA"
for _c in ("AT BE HR CY EE FI FR DE GR IE IT LV LT LU MT NL PT SK SI ES AD MC SM VA "
           "ME XK GF GP MQ RE YT BL MF PM").split():
    PAYS_DEVISE[_c] = "EUR"
for _c, _d in {
    "US": "USD", "EC": "USD", "SV": "USD", "PA": "USD", "PR": "USD", "TL": "USD",
    "GB": "GBP", "JP": "JPY", "CN": "CNY", "CH": "CHF", "LI": "CHF", "CA": "CAD",
    "AU": "AUD", "KR": "KRW", "IN": "INR", "BR": "BRL", "MX": "MXN", "RU": "RUB",
    "TR": "TRY", "AE": "AED", "SA": "SAR", "MA": "MAD", "DZ": "DZD", "TN": "TND",
    "EG": "EGP", "NG": "NGN", "GH": "GHS", "KE": "KES", "TZ": "TZS", "UG": "UGX",
    "ZA": "ZAR", "CD": "CDF", "RW": "RWF", "BI": "BIF", "ET": "ETB", "MG": "MGA",
    "MU": "MUR", "GN": "GNF", "MR": "MRU", "DJ": "DJF", "KM": "KMF", "CV": "CVE",
    "PF": "XPF", "NC": "XPF", "WF": "XPF",
}.items():
    PAYS_DEVISE[_c] = _d

# --- état courant (utilisé par fmt / loc) ---
MONNAIE = "FCFA"
TAUX_LOCAL = 1.0
SOURCE_TAUX = "fixe"

_cache = {"t": 0.0, "taux": {}}


def _taux_en_ligne():
    """FCFA pour 1 unité de chaque monnaie, via open.er-api.com (cache 12 h)."""
    if time.time() - _cache["t"] < 12 * 3600 and _cache["taux"]:
        return _cache["taux"]
    try:
        r = requests.get("https://open.er-api.com/v6/latest/XAF", timeout=8)
        r.raise_for_status()
        j = r.json()
        if j.get("result") != "success":
            return {}
        taux = {c: 1.0 / v for c, v in j["rates"].items() if v}
        taux["FCFA"] = 1.0
        _cache["t"], _cache["taux"] = time.time(), taux
        return taux
    except Exception:
        return {}


def devise_du_pays(code_pays):
    """'fr' -> 'EUR' ; code inconnu -> None."""
    return PAYS_DEVISE.get((code_pays or "").upper())


def definir_devise(code=None, code_pays=None, taux_manuel=None):
    """
    Choisit la monnaie d'affichage.
      code        : 'EUR', 'JPY', ... (prioritaire)
      code_pays   : code ISO du pays, ex. 'fr' (sinon)
      taux_manuel : FCFA pour 1 unité (force le taux)
    Retourne (code, fcfa_par_unite, source).
    Monnaie inconnue -> FCFA.
    """
    global MONNAIE, TAUX_LOCAL, SOURCE_TAUX
    code = code or devise_du_pays(code_pays) or "FCFA"
    if code not in DEVISES:
        code = "FCFA"
    if taux_manuel:
        taux, src = float(taux_manuel), "saisi manuellement"
    elif code in TAUX_FIXES:
        taux, src = TAUX_FIXES[code], "parité fixe"
    else:
        live = _taux_en_ligne()
        if code in live:
            taux, src = live[code], "taux en ligne"
        else:
            taux, src = TAUX_SECOURS.get(code, 1.0), "taux approximatif (hors ligne)"
    MONNAIE, TAUX_LOCAL, SOURCE_TAUX = code, taux, src
    return MONNAIE, TAUX_LOCAL, SOURCE_TAUX


def loc(montant_fcfa):
    """Montant FCFA -> monnaie locale (nombre)."""
    return montant_fcfa / TAUX_LOCAL


def fmt(montant_fcfa):
    """Montant FCFA -> texte dans la monnaie locale, avec décimales adaptées."""
    v = loc(montant_fcfa)
    nom = DEVISES[MONNAIE][1]
    decimales = 0 if (MONNAIE in ("FCFA", "JPY", "KRW") or abs(v) >= 1000) else 2
    return f"{v:,.{decimales}f} {nom}".replace(",", " ")


def description():
    nom = DEVISES[MONNAIE][0]
    if MONNAIE == "FCFA":
        return f"Montants en {nom}."
    return (f"Montants affichés en {nom} ({MONNAIE}) : 1 {MONNAIE} = {TAUX_LOCAL:,.2f} FCFA "
            f"({SOURCE_TAUX}). Prix des équipements saisis en FCFA et convertis.")
