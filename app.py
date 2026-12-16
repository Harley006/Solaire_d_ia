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
<stop offset='0' stop-color='#0f4c75'/><stop offset='0.55' stop-color='#3a8fc4'/><stop offset='1' stop-color='#f7d58b'/>
</linearGradient>
<radialGradient id='soleil'><stop offset='0' stop-color='#fff6d5'/><stop offset='0.35' stop-color='#ffd25a' stop-opacity='0.9'/><stop offset='1' stop-color='#ffd25a' stop-opacity='0'/></radialGradient>
<linearGradient id='pan' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='#1d3f6e'/><stop offset='1' stop-color='#0b1f3a'/></linearGradient>
</defs>
<rect width='1600' height='900' fill='url(#ciel)'/>
<circle cx='1330' cy='170' r='260' fill='url(#soleil)'/>
<circle cx='1330' cy='170' r='70' fill='#fff3c4'/>
<path d='M0 640 Q400 590 800 630 T1600 610 V900 H0Z' fill='#2f6b4f' opacity='0.85'/>
<g fill='url(#pan)' stroke='#9fc3e8' stroke-width='2' opacity='0.92'>
<polygon points='80,740 330,705 360,775 90,815'/><polygon points='380,700 630,668 660,735 392,770'/>
<polygon points='680,664 920,636 950,700 692,732'/><polygon points='970,634 1200,610 1228,672 982,700'/>
<polygon points='1250,608 1470,590 1495,648 1262,672'/>
<polygon points='40,850 340,815 380,900 40,900'/><polygon points='400,812 700,780 740,880 440,900'/>
<polygon points='760,778 1060,752 1100,860 800,890'/><polygon points='1120,750 1420,730 1460,830 1160,858'/>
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
    st.markdown(f"""
    <style>
    .stApp {{ background: url("{url}") center / cover fixed no-repeat; }}
    [data-testid="stHeader"] {{ background: transparent; }}
    [data-testid="stMainBlockContainer"], .block-container {{
        background: rgba(255, 255, 255, 0.93);
        border-radius: 16px; padding: 2rem 2.5rem 3rem 2.5rem; margin-top: 1.5rem;
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.25);
    }}
    [data-testid="stMetric"] {{
        background: #f4f8fc; border: 1px solid #d5e3f1; border-radius: 12px; padding: 0.8rem 1rem;
    }}
    h1 {{ color: #0f4c75; }}
    h2, h3 {{ color: #1b4f78; }}
    </style>""", unsafe_allow_html=True)


st.set_page_config(page_title="Micro-réseau solaire hybride", page_icon="☀️", layout="wide")
appliquer_fond()
st.title("☀️ Dimensionnement d'un micro-réseau solaire hybride")
st.caption("Panneaux + batterie lithium + groupe électrogène. "
           "Estimation indicative, à confirmer par une étude sur site.")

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
