# Micro-réseau solaire hybride : prévision, dimensionnement et gestion du réseau d'alimentation

Outil qui, à partir d'une **ville** et d'une **consommation**, propose un dimensionnement
(panneaux, onduleurs, batterie lithium, groupe électrogène), un **devis**, le **retour sur
investissement**, la **prévision solaire** et permet de **gérer la source d'alimentation de l'installation**.

## Lancer en local
```
pip install -r requirements.txt
streamlit run app.py
```

## Fichiers
| Fichier | Rôle |
|---|---|
| `moteur.py` | Météo NASA POWER, composants, optimisation, simulation, économie |
| `devises.py` | Monnaie d'affichage selon le pays (taux en ligne, secours hors ligne) |
| `app.py` | Interface web (Streamlit) |
| `requirements.txt` | Bibliothèques |
| `LICENSE` | Licence MIT |

## Méthode
1. Météo horaire NASA POWER (6 dernières années complètes), téléchargée pour la ville saisie.
2. Prévision de l'indice de clarté par Random Forest, comparée à la persistance.
3. Recherche du couple PV/batterie le moins cher respectant la continuité (≤ 0,1 % d'énergie non servie).
4. Pilotage : règles simples, ou MPC (programmation linéaire en nombres entiers, `scipy.optimize.milp`).
5. Coût du kWh (LCOE) et retour simple, comparés à un fonctionnement 100 % diesel.

## Hypothèses de prix (à modifier en tête de `moteur.py`)
Diesel 705 FCFA/L · panneau 280 W : 80 000 FCFA · batterie lithium : 135 000 FCFA/kWh ·
onduleur pur sinus 2 kW : 120 000 FCFA l'appareil · groupe 7 kVA : 1 100 000 FCFA (cos φ 0,8) · pose : +10 %.
**Sources à citer dans le rapport** (fournisseurs, dates).

## Limites
- La **charge est synthétique** (profils école, maison, dispensaire, village) : estimation indicative, pas un devis ferme.
- Les prix sont ceux du Gabon ; seule la **devise d'affichage** change selon le pays (taux en ligne, sinon taux approximatifs à vérifier).
- La prévision est évaluée sur les **7 derniers jours connus**, pas sur « demain ».
- Le **pilotage MPC** consomme parfois plus que les règles quand le PV est très surdimensionné : non optimisé.
- **Un seul calcul à la fois** (variables globales protégées par un verrou) : les utilisateurs simultanés attendent.
- Le retour sur investissement suppose un diesel seul défavorable (groupe à 120 % de la pointe) : à relativiser.

## Vitesse
Le premier calcul d'une ville télécharge la météo et entraîne le modèle (plus long). Les calculs
suivants pour la même ville (autre consommation, autre type de site) réutilisent ces résultats gardés
en mémoire (3 villes au maximum). Les réglages du Random Forest sont en tête de `moteur.py`
(`RF_PARAMS`, `RF_PAS_ORIGINES`) : plus d'arbres et plus d'exemples = plus précis mais plus lent.

## Licence
Code publié sous licence MIT (voir `LICENSE`). Les données météo proviennent de NASA POWER.

## Pilotage de la source d'énergie (indépendant du matériel)
| Fichier | Rôle |
|---|---|
| `controleur.py` | Décision : groupe on/off et puissance, selon batterie, solaire, charge (sans dépendance) |
| `adaptateurs.py` | Liaison avec un matériel : `MaterielSimule`, `MaterielHTTP`, ou le vôtre (`lire_etat`, `appliquer`) |
| `api.py` | API HTTP (FastAPI) : `POST /decision` renvoie la consigne ; `uvicorn api:app --port 8000` |
| `demo_controleur.py` | Démonstration sans matériel (`python demo_controleur.py`) |

Installation de l'API : `pip install -r requirements-api.txt`. Documentation interactive : `/docs`.
Clé API facultative : variable d'environnement `API_KEY`, en-tête `X-API-Key`.

Exemple de requête :
```
POST /decision
{"etat": {"soc": 0.22, "pv_kw": 0, "charge_kw": 30, "groupe_on": false}}
```

**Limites** : testé uniquement en simulation et avec un faux serveur HTTP, jamais sur du matériel réel.
Le démarrage du groupe sur seuil bas doit aussi être assuré localement par l'équipement : le logiciel
ne doit pas être la seule protection de la batterie. En simulation, les seuils réduisent les démarrages
(environ 3 fois moins) à consommation de diesel équivalente ; l'anticipation par prévision n'a pas
montré de gain et est désactivée par défaut (`horizon_anticipation_h = 0`).
