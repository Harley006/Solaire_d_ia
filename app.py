import re
import os
import base64
import urllib.parse
import streamlit as st
import matplotlib.pyplot as plt
import moteur
from moteur import etude_site, devis_excel, PROFILS
import devises
from devises import fmt, DEVISES

FOND_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1600 900' preserveAspectRatio='xMidYMid slice'>
<defs>
<linearGradient id='ciel' x1='0' y1='0' x2='0' y2='1'>
<stop offset='0' stop-color='#08305a'/><stop offset='0.5' stop-color='#1e88d4'/><stop offset='1' stop-color='#ffd27a'/>
</linearGradient>
<radialGradient id='soleil'><stop offset='0' stop-color='#ffffff'/><stop offset='0.3' stop-color='#ffe27a' stop-opacity='0.95'/><stop offset='1' stop-color='#ffd25a' stop-opacity='0'/></radialGradient>
<linearGradient id='pan' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='#2a6fd6'/><stop offset='1' stop-color='#0a2f78'/></linearGradient>
</defs>
<rect width='1600' height='900' fill='url(#ciel)'/>
<circle cx='1330' cy='160' r='300' fill='url(#soleil)'/>
<circle cx='1330' cy='160' r='85' fill='#fffbe0'/>
<path d='M0 600 Q400 540 800 585 T1600 560 V900 H0Z' fill='#2e8b57'/>
<g fill='url(#pan)' stroke='#ffffff' stroke-width='5'>
<polygon points='40,700 400,650 450,760 50,820'/><polygon points='450,650 810,610 860,715 470,760'/>
<polygon points='860,608 1200,575 1250,675 880,712'/><polygon points='1250,572 1580,548 1600,640 1270,672'/>
<polygon points='0,830 470,775 540,900 0,900'/><polygon points='520,772 980,725 1060,880 600,900'/>
<polygon points='1030,722 1480,685 1600,830 1110,880'/>
</g>
</svg>"""

HERO_SVG = """<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1600 300' preserveAspectRatio='xMidYMid slice'>
<defs>
<linearGradient id='c' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#06284d'/><stop offset='0.65' stop-color='#1e88d4'/><stop offset='1' stop-color='#ffd27a'/></linearGradient>
<radialGradient id='s'><stop offset='0' stop-color='#ffffff'/><stop offset='0.3' stop-color='#ffe27a' stop-opacity='0.95'/><stop offset='1' stop-color='#ffd25a' stop-opacity='0'/></radialGradient>
<linearGradient id='p' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='#3b82f0'/><stop offset='1' stop-color='#0a2f78'/></linearGradient>
</defs>
<rect width='1600' height='300' fill='url(#c)'/>
<circle cx='1400' cy='90' r='190' fill='url(#s)'/><circle cx='1400' cy='90' r='60' fill='#fffbe0'/>
<path d='M0 262 Q400 240 800 258 T1600 246 V300 H0Z' fill='#2e8b57'/>
<g fill='url(#p)' stroke='#ffffff' stroke-width='4'>
<polygon points='30,293 290,270 320,300 40,300'/><polygon points='330,268 590,248 620,300 345,300'/>
<polygon points='630,246 890,230 920,282 645,300'/><polygon points='930,228 1190,214 1215,264 945,280'/>
<polygon points='1230,213 1490,202 1515,250 1245,262'/>
</g>
</svg>"""


def appliquer_fond():
    """Fond de page. Pour votre propre image : déposez fond.jpg (ou fond.png) à côté de app.py."""
    for nom, mime in (("fond.jpg", "image/jpeg"), ("fond.jpeg", "image/jpeg"), ("fond.png", "image/png")):
        if os.path.exists(nom):
            with open(nom, "rb") as f:
                url = f"data:{mime};base64," + base64.b64encode(f.read()).decode()
            break
    else:
        url = "data:image/svg+xml;utf8," + urllib.parse.quote(FOND_SVG)
    # bannière : bandeau.jpg, sinon la photo de fond, sinon le dessin
    src_hero = next((n for n in ("bandeau.jpg", "fond.jpg") if os.path.exists(n)), None)
    if src_hero:
        with open(src_hero, "rb") as f:
            hero = ("linear-gradient(rgba(0,0,0,0.62), rgba(0,0,0,0.32)), url(\"data:image/jpeg;base64,"
                    + base64.b64encode(f.read()).decode() + "\")")
    else:
        hero = 'url("data:image/svg+xml;utf8,' + urllib.parse.quote(HERO_SVG) + '")'
    st.session_state["_images"] = (f"fond : {'oui' if os.path.exists('fond.jpg') else 'non'}"
                                   f" · bandeau : {src_hero or 'dessin'}")
    st.markdown(f"""
    <style>
    html, body, .stApp, [data-testid="stApp"], [data-testid="stAppViewContainer"] {{
        background-color: #1d6fa5 !important;
        background-image: url("{url}") !important;
        background-position: center !important;
        background-size: cover !important;
        background-attachment: fixed !important;
        background-repeat: no-repeat !important;
    }}
    [data-testid="stHeader"], [data-testid="stToolbar"] {{ background: transparent !important; }}
    [data-testid="stMain"], section.main {{ background: transparent !important; }}
    .stApp [data-testid="stMainBlockContainer"], .stApp .block-container {{
        background: rgba(255, 255, 255, 0.92) !important;
        border-radius: 16px; padding: 1.2rem 2.5rem 3rem 2.5rem; margin-top: 1.5rem;
        max-width: min(1200px, 94vw) !important; margin-left: auto; margin-right: auto;
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.35);
    }}
    [data-testid="stMetric"] {{
        background: #f4f8fc; border: 1px solid #d5e3f1; border-radius: 12px; padding: 0.8rem 1rem;
    }}
    .block-container label, .block-container p, .block-container li, .block-container span,
    [data-testid="stWidgetLabel"] *, [data-testid="stCaptionContainer"] *,
    [data-testid="stMetric"] * {{ color: #1b1b1b !important; }}
    .block-container input, .block-container textarea,
    .block-container [data-baseweb="select"] > div {{
        background-color: #eef4f9 !important; color: #1b1b1b !important;
    }}
    .block-container h1, .block-container h1 * {{ color: #0f4c75 !important; }}
    .block-container h2, .block-container h3, .block-container h2 *, .block-container h3 * {{ color: #1b4f78 !important; }}
    .hero {{ background: {hero} center / cover no-repeat; border-radius: 14px;
             padding: 1.6rem 2rem 4.5rem 2rem; margin: 0.5rem 0 1.2rem 0; min-height: 290px;
             box-shadow: 0 4px 16px rgba(0,0,0,0.35); }}
    .block-container .hero h1, .block-container .hero h1 * {{
        color: #ffffff !important; text-shadow: 0 3px 10px rgba(0,0,0,0.75); margin: 0; font-size: 2.1rem; }}
    .block-container .hero p, .block-container .hero p * {{
        color: #ffffff !important; text-shadow: 0 2px 8px rgba(0,0,0,0.8); font-size: 1.1rem; }}
    </style>""", unsafe_allow_html=True)


st.set_page_config(page_title="Micro-réseau solaire hybride", page_icon="☀️", layout="wide")
appliquer_fond()
st.markdown(
    '<div class="hero"><h1>☀️ Dimensionnement d\'un micro-réseau solaire hybride</h1>'
    '<p>Panneaux + batterie lithium + groupe électrogène. '
    'Estimation indicative, à confirmer par une étude sur site.</p></div>',
    unsafe_allow_html=True)

with st.form("saisie"):
    c1, c2 = st.columns(2)
    with c1:
        ville = st.text_input("Ville (ex : Libreville, Gabon)", "Libreville, Gabon")
        conso = st.number_input("Consommation (kWh par jour)", min_value=1.0, value=360.0)
        profil = st.selectbox("Type de site", list(PROFILS), index=list(PROFILS).index("village"),
                              format_func=str.capitalize)
        prix = st.number_input("Prix du diesel (FCFA/L)", min_value=1.0, value=705.0)
    with c2:
        heures = st.slider("Heures de service par jour", 1, 24, 24)
        h_debut = st.slider("Début du service (heure)", 0, 23, 0)
        avec_groupe = st.checkbox("Avec groupe électrogène", value=True,
                                  help="Décochez pour une installation solaire + batterie seule.")
        p_gen = st.number_input("Groupe du client (kW, 0 = choix automatique)",
                                min_value=0.0, value=0.0, disabled=not avec_groupe)
        possede = st.checkbox("Le client possède déjà ce groupe", disabled=not avec_groupe)
        coupure = st.slider("Coupures acceptées sans groupe (% de l'énergie)", 0.0, 10.0, 2.0, 0.5,
                            disabled=avec_groupe)
        choix_dev = st.selectbox(
            "Monnaie d'affichage", ["Automatique (selon la ville)"] + list(DEVISES),
            format_func=lambda c: c if c.startswith("Auto") else f"{DEVISES[c][0]} ({c})")
        mpc = st.checkbox("Comparer avec le pilotage IA (MPC) : plus long (5 à 15 min)")
    envoi = st.form_submit_button("Calculer")

if envoi:
    try:
        etat = st.empty()
        with st.spinner("Calcul en cours (un seul calcul à la fois)..."):
            res = etude_site(ville, conso, profil, prix, heures=heures, h_debut=h_debut,
                             p_gen_client=p_gen, groupe_possede=possede, valider_mpc=mpc,
                             devise=None if choix_dev.startswith("Auto") else choix_dev,
                             suivi=lambda m: etat.info(m),
                             avec_groupe=avec_groupe,
                             coupure_max_pct=None if avec_groupe else coupure)
        etat.empty()
        st.session_state["res"] = res
        st.session_state["nom"] = re.sub(r"\W+", "_", ville.lower())
    except Exception as e:
        st.session_state.pop("res", None)
        st.error(f"Calcul impossible : {e}")

res = st.session_state.get("res")
if res:
    devises.definir_devise(code=res["monnaie"], taux_manuel=res["taux_monnaie"])
    n_ond, cal = res["onduleurs"]
    s = res["site"]
    st.subheader(f"{s['nom']}  ({s['lat']:.2f}, {s['lon']:.2f})")

    st.markdown("### Dimensionnement")
    a, b, c, d = st.columns(4)
    a.metric("Panneaux", f"{res['kwc']} kWc", f"{res['nb_panneaux']} panneaux")
    b.metric("Onduleurs PV", f"{n_ond} × {cal:g} kW")
    c.metric("Batterie lithium", f"{res['bat_kwh']} kWh")
    d.metric("Groupe", f"{res['groupe_kw']:.0f} kW" if res["avec_groupe"] else "Aucun",
             ("existant" if res["groupe_possede"] else "neuf") if res["avec_groupe"] else None)

    st.markdown("### Devis")
    aff = res["devis"].copy()
    for col in ("Prix unitaire", "Montant"):
        aff[col] = aff[col].map(fmt)
    st.dataframe(aff, hide_index=True, width="stretch")
    e, f_, g = st.columns(3)
    e.metric("Montant total", fmt(res["capex"]))
    f_.metric("Retour sur investissement",
              "aucun" if res["retour_ans"] is None else f"{res['retour_ans']:.1f} an(s)")
    g.metric("Coût du kWh", fmt(res["lcoe"]), f"diesel seul : {fmt(res['lcoe_diesel'])}",
             delta_color="off")
    st.download_button("Télécharger le devis (Excel)", devis_excel(res),
                       file_name=f"devis_{st.session_state['nom']}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    st.markdown("### Performance sur un an")
    st.dataframe(res["performance"], hide_index=True, width="stretch")
    st.write(f"Réduction de diesel : **{res['reduction_diesel_pct']:.1f} %** "
             f"(pilotage retenu : {res['pilotage_retenu']}) · "
             f"durée de vie estimée de la batterie : {res['vie_batterie_ans']} ans")

    st.markdown("### Prévision solaire")
    st.pyplot(res["figure"])
    plt.close(res["figure"])
    st.dataframe(res["prevision_7j"], width="stretch")
    st.write(f"Production moyenne : {res['prod_moyenne_kwh_jour']:.0f} kWh/jour")

    st.info(res["note_monnaie"])
    for msg in res["avertissements"]:
        st.warning(msg)

st.caption(f"Interface v5 · Streamlit {st.__version__} · images — {st.session_state.get('_images', '?')}")
