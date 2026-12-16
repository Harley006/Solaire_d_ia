# -*- coding: utf-8 -*-
"""
Contrôleur de source d'énergie : décide quand démarrer ou arrêter le groupe.

INDÉPENDANT DU MATÉRIEL : il ne connaît que des grandeurs physiques simples
(niveau de batterie, puissance solaire, charge, état du groupe).
La conversion depuis / vers un équipement réel se fait dans un ADAPTATEUR
(voir adaptateurs.py). Aucune bibliothèque externe n'est nécessaire ici.

Unités : puissances en kW, énergie en kWh, niveau de batterie (soc) entre 0 et 1.

SÉCURITÉ : ce logiciel ne doit pas être la seule protection d'une batterie.
Le démarrage du groupe sur seuil bas doit aussi être assuré localement par
l'équipement (onduleur-chargeur ou automate).
"""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Config:
    cap_bat_kwh: float = 200.0         # capacité utile de la batterie
    p_bat_max_kw: float = 50.0         # puissance max de charge / décharge
    eta: float = 0.95                  # rendement à la charge et à la décharge
    soc_min: float = 0.20              # plancher de la batterie
    soc_max: float = 0.95
    p_groupe_nom_kw: float = 60.0
    charge_min_groupe: float = 0.30    # fraction mini de charge du groupe
    soc_demarrage: float = 0.25        # démarrer si la batterie descend sous ce seuil
    soc_arret: float = 0.65            # arrêter quand la batterie remonte à ce seuil
    reserve: float = 0.05              # marge au-dessus du plancher pour l'anticipation
    horizon_anticipation_h: int = 0    # heures de prévision utilisées (0 = désactivé, voir README)
    duree_min_marche_min: float = 30   # évite les démarrages en rafale
    duree_min_arret_min: float = 10


@dataclass
class Etat:
    soc: float                         # 0 à 1
    pv_kw: float                       # puissance solaire mesurée
    charge_kw: float                   # consommation mesurée
    groupe_on: bool = False
    minutes_depuis_changement: float = 1e9   # depuis le dernier démarrage / arrêt
    pv_prevu_kw: List[float] = field(default_factory=list)      # prévision horaire (facultatif)
    charge_prevue_kw: List[float] = field(default_factory=list)


@dataclass
class Decision:
    groupe_on: bool
    p_groupe_kw: float
    raison: str
    soc_prevu_min: Optional[float] = None
    alertes: List[str] = field(default_factory=list)


def _dispo_decharge_kw(soc, c):
    """Puissance que la batterie peut fournir pendant 1 h."""
    e_dispo = max(0.0, (soc - c.soc_min) * c.cap_bat_kwh)
    return min(c.p_bat_max_kw, e_dispo * c.eta)


def _soc_prevu_min(e, c, horizon):
    """Niveau mini de batterie sur l'horizon, SANS groupe (bilan d'énergie simple)."""
    n = min(len(e.pv_prevu_kw), len(e.charge_prevue_kw), horizon)
    if n == 0:
        return None
    en = e.soc * c.cap_bat_kwh
    mini = e.soc
    for t in range(n):
        net = e.charge_prevue_kw[t] - e.pv_prevu_kw[t]
        en = en - net / c.eta if net > 0 else en - net * c.eta
        en = min(en, c.soc_max * c.cap_bat_kwh)
        mini = min(mini, en / c.cap_bat_kwh)
    return mini


def decider(e: Etat, c: Config = None) -> Decision:
    c = c or Config()
    soc = min(1.0, max(0.0, e.soc))
    p_min = c.charge_min_groupe * c.p_groupe_nom_kw
    deficit = e.charge_kw - e.pv_kw                 # > 0 : le solaire ne suffit pas
    dispo = _dispo_decharge_kw(soc, c)
    soc_prevu = _soc_prevu_min(e, c, c.horizon_anticipation_h)
    urgent = deficit > dispo + 1e-6                 # la batterie ne peut pas combler seule
    verrou_marche = e.groupe_on and e.minutes_depuis_changement < c.duree_min_marche_min
    verrou_arret = (not e.groupe_on) and e.minutes_depuis_changement < c.duree_min_arret_min
    alertes = []

    if e.groupe_on:
        arret_possible = soc >= c.soc_arret and not urgent
        if arret_possible and verrou_marche:
            on, raison = True, "maintien : durée minimale de marche"
        elif arret_possible:
            on, raison = False, "arrêt : batterie rechargée, solaire suffisant"
        else:
            on, raison = True, "maintien : recharge de la batterie ou déficit"
    else:
        if urgent:
            on, raison = True, "secours : déficit que la batterie ne peut pas couvrir"
        elif verrou_arret:
            on, raison = False, "attente : durée minimale d'arrêt"
        elif soc <= c.soc_demarrage and deficit > 0:
            on, raison = True, "seuil : batterie basse"
        elif (soc_prevu is not None and deficit > 0
              and soc_prevu < c.soc_min + c.reserve):
            on, raison = True, "anticipé : la prévision annonce une batterie trop basse"
        else:
            on, raison = False, "solaire et batterie suffisent"

    p = 0.0
    if on:
        recharge = 0.0 if soc >= c.soc_arret else min(
            c.p_bat_max_kw, (c.soc_arret - soc) * c.cap_bat_kwh / c.eta)
        p = min(c.p_groupe_nom_kw, max(p_min, deficit + recharge))

    if deficit > dispo + c.p_groupe_nom_kw:
        alertes.append("Puissance insuffisante : coupure inévitable (pointe trop forte).")
    if soc <= c.soc_min + 1e-6:
        alertes.append("Batterie au plancher.")
    return Decision(on, round(p, 3), raison,
                    None if soc_prevu is None else round(soc_prevu, 3), alertes)


def regle_securite(soc, groupe_on, c: Config = None) -> bool:
    """Règle minimale à seuils fixes, sans prévision ni API (secours si tout le reste tombe)."""
    c = c or Config()
    if soc <= c.soc_demarrage:
        return True
    if soc >= c.soc_arret:
        return False
    return groupe_on
