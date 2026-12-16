# -*- coding: utf-8 -*-
"""
Démonstration sans réseau ni matériel : 7 jours simulés heure par heure,
trois façons de piloter le groupe. Lancer :  python demo_controleur.py
"""
import numpy as np
from controleur import Config
from adaptateurs import MaterielSimule, boucle_controle
from moteur import Batterie, Groupe


def donnees(jours=7, graine=1):
    rng = np.random.default_rng(graine)
    h = np.arange(24 * jours) % 24
    jour = np.arange(24 * jours) // 24
    nuage = np.clip(rng.normal(0.65, 0.25, jours), 0.15, 1.0)          # un facteur par jour
    pv = 100 * np.clip(np.sin((h - 6) / 12 * np.pi), 0, None) * 0.85 * nuage[jour]
    charge = (5 + 15 * np.exp(-0.5 * ((h - 7) / 1.5) ** 2)
              + 40 * np.exp(-0.5 * (np.minimum(abs(h - 19.5), 24 - abs(h - 19.5)) / 2) ** 2))
    return pv, charge * (1 + rng.normal(0, 0.05, len(h)))


def essai(nom, config, previsions=0, graines=range(1, 9)):
    """Moyenne sur 8 semaines simulées (une météo différente par semaine)."""
    res = []
    for g in graines:
        pv, ch = donnees(graine=g)
        mat = MaterielSimule(pv, ch, Batterie(200, 50), Groupe(60), avec_previsions=previsions)
        boucle_controle(mat, config, n_pas=len(pv))
        res.append((mat.litres, mat.demarrages, mat.non_servi, mat.ecrete))
    m = np.mean(res, axis=0)
    print(f"{nom:<36}: {m[0]:6.0f} L | démarrages {m[1]:5.1f} | "
          f"non servi {m[2]:5.1f} kWh | PV écrêté {m[3]:5.0f} kWh  (moyenne sur {len(res)} semaines)")


if __name__ == "__main__":
    reactif = Config(soc_demarrage=0.0, soc_arret=0.0, duree_min_marche_min=0, duree_min_arret_min=0)
    essai("Réactif (groupe en dernier recours)", reactif)
    essai("Seuils + hystérésis", Config())
    essai("Seuils + prévision 3 h", Config(horizon_anticipation_h=3), previsions=3)
