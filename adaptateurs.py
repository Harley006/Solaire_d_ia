# -*- coding: utf-8 -*-
"""
Adaptateurs : relient le contrôleur (controleur.py) à un matériel quelconque.

Pour un nouveau matériel, il suffit d'écrire une classe qui :
  - lire_etat()   -> renvoie un Etat (soc 0-1, pv_kw, charge_kw, groupe_on)
  - appliquer(d)  -> envoie la décision (démarrer / arrêter, puissance) à l'équipement

Fournis ici :
  - MaterielSimule : batterie / groupe simulés (pour tester sans matériel)
  - MaterielHTTP   : équipement ou passerelle qui parle JSON sur HTTP
                     (testé seulement avec un faux serveur local, PAS sur du matériel réel)
Les liaisons Modbus, MQTT, etc. s'écrivent de la même façon (non fournies).
"""
import json
import time
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import asdict

from controleur import Etat, Decision, Config, decider


class Materiel(ABC):
    @abstractmethod
    def lire_etat(self) -> Etat: ...

    @abstractmethod
    def appliquer(self, decision: Decision) -> None: ...


# --------------------------------------------------------------------------
class MaterielSimule(Materiel):
    """Simulation heure par heure. bat : objet Batterie, groupe : objet Groupe (moteur.py)."""

    def __init__(self, pv, charge, bat, groupe, avec_previsions=0):
        self.pv, self.charge, self.bat, self.groupe = pv, charge, bat, groupe
        self.t = 0
        self.groupe_on = False
        self.avec_previsions = avec_previsions      # nombre d'heures de prévision parfaite
        self.litres = self.non_servi = self.ecrete = 0.0
        self.demarrages = 0

    def lire_etat(self):
        t, h = self.t, self.avec_previsions
        return Etat(soc=self.bat.soc, pv_kw=float(self.pv[t]), charge_kw=float(self.charge[t]),
                    groupe_on=self.groupe_on,
                    pv_prevu_kw=[float(x) for x in self.pv[t:t + h]],
                    charge_prevue_kw=[float(x) for x in self.charge[t:t + h]])

    def appliquer(self, d):
        t = self.t
        p_g = 0.0
        if d.groupe_on:
            p_g = min(self.groupe.p_nom, max(self.groupe.p_min, d.p_groupe_kw))
        if p_g > 0 and not self.groupe_on:
            self.demarrages += 1
        besoin = p_g + self.pv[t] - self.charge[t]
        p_bat = self.bat.appliquer(besoin)
        reste = besoin - p_bat
        if reste < -1e-6:
            self.non_servi += -reste
        else:
            self.ecrete += reste
        self.litres += self.groupe.conso_l(p_g)
        self.groupe_on = p_g > 0
        self.t += 1


# --------------------------------------------------------------------------
def _extraire(obj, chemin):
    for cle in chemin.split("."):
        obj = obj[cle]
    return obj


class MaterielHTTP(Materiel):
    """
    champs    : où lire chaque valeur dans le JSON de l'équipement, ex.
                {"soc": "batterie.niveau", "pv_kw": "pv.puissance", "charge_kw": "conso.puissance",
                 "groupe_on": "groupe.marche"}
    echelles  : conversion d'unités, ex. {"soc": 0.01, "pv_kw": 0.001}  (% -> 0-1, W -> kW)
    commande  : fonction(decision) -> dict envoyé en POST (par défaut : groupe_on, p_groupe_kw)
    """

    def __init__(self, url_etat, url_commande, champs, echelles=None,
                 commande=None, entetes=None, timeout=5):
        self.url_etat, self.url_commande = url_etat, url_commande
        self.champs, self.echelles = champs, echelles or {}
        self.commande = commande or (lambda d: {"groupe_on": d.groupe_on,
                                               "p_groupe_kw": d.p_groupe_kw})
        self.entetes = {"Content-Type": "application/json", **(entetes or {})}
        self.timeout = timeout

    def lire_etat(self):
        req = urllib.request.Request(self.url_etat, headers=self.entetes)
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            j = json.load(r)
        v = {k: _extraire(j, ch) for k, ch in self.champs.items()}
        for k, f in self.echelles.items():
            v[k] = v[k] * f
        return Etat(soc=float(v["soc"]), pv_kw=float(v["pv_kw"]),
                    charge_kw=float(v["charge_kw"]), groupe_on=bool(v.get("groupe_on", False)))

    def appliquer(self, decision):
        corps = json.dumps(self.commande(decision)).encode()
        req = urllib.request.Request(self.url_commande, data=corps,
                                     headers=self.entetes, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            r.read()


# --------------------------------------------------------------------------
def boucle_controle(materiel: Materiel, config: Config = None, n_pas=24,
                    pas_minutes=60, pause_s=0.0, decideur=decider, journal=None):
    """
    Lit le matériel, décide, applique. Suit le temps écoulé depuis le dernier changement.
    Si la lecture ou la commande échoue : on journalise et on NE touche PAS à la consigne
    précédente (la protection locale du matériel doit rester active).
    """
    config = config or Config()
    prec_on, minutes = None, 1e9
    historique = []
    for _ in range(n_pas):
        try:
            etat = materiel.lire_etat()
        except Exception as ex:
            historique.append({"erreur": f"lecture impossible : {ex}"})
            if journal:
                journal(historique[-1])
            time.sleep(pause_s)
            continue
        if prec_on is not None and etat.groupe_on != prec_on:
            minutes = 0.0
        elif prec_on is not None:
            minutes += pas_minutes
        prec_on = etat.groupe_on
        etat.minutes_depuis_changement = minutes
        d = decideur(etat, config)
        try:
            materiel.appliquer(d)
        except Exception as ex:
            historique.append({"erreur": f"commande impossible : {ex}"})
            if journal:
                journal(historique[-1])
            time.sleep(pause_s)
            continue
        historique.append({"etat": asdict(etat), "decision": asdict(d)})
        if journal:
            journal(historique[-1])
        time.sleep(pause_s)
    return historique
