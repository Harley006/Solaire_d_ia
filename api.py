# -*- coding: utf-8 -*-
"""
API de décision : le matériel (ou sa passerelle) envoie son état, l'API répond
« groupe on/off + puissance ». Sans mémoire : tout l'état est fourni à chaque appel.

Lancer :   uvicorn api:app --host 0.0.0.0 --port 8000
Docs :     http://localhost:8000/docs
Clé API (recommandé si l'API est publique) : variable d'environnement API_KEY,
puis en-tête  X-API-Key: <clé>  dans chaque requête.
"""
import os
from dataclasses import asdict
from typing import List, Optional

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from controleur import Config, Etat, decider

app = FastAPI(title="Pilotage solaire / groupe électrogène", version="1.0")


class ConfigIn(BaseModel):
    cap_bat_kwh: float = Field(200.0, gt=0)
    p_bat_max_kw: float = Field(50.0, gt=0)
    eta: float = Field(0.95, gt=0, le=1)
    soc_min: float = Field(0.20, ge=0, le=1)
    soc_max: float = Field(0.95, ge=0, le=1)
    p_groupe_nom_kw: float = Field(60.0, gt=0)
    charge_min_groupe: float = Field(0.30, ge=0, le=1)
    soc_demarrage: float = Field(0.25, ge=0, le=1)
    soc_arret: float = Field(0.65, ge=0, le=1)
    reserve: float = Field(0.05, ge=0, le=1)
    horizon_anticipation_h: int = Field(0, ge=0, le=48)
    duree_min_marche_min: float = Field(30, ge=0)
    duree_min_arret_min: float = Field(10, ge=0)


class EtatIn(BaseModel):
    soc: float = Field(..., ge=0, le=1, description="niveau de batterie entre 0 et 1")
    pv_kw: float = Field(..., ge=0)
    charge_kw: float = Field(..., ge=0)
    groupe_on: bool = False
    minutes_depuis_changement: float = Field(1e9, ge=0)
    pv_prevu_kw: List[float] = []
    charge_prevue_kw: List[float] = []


class Requete(BaseModel):
    etat: EtatIn
    config: Optional[ConfigIn] = None


def _verifier_cle(x_api_key):
    attendue = os.environ.get("API_KEY")
    if attendue and x_api_key != attendue:
        raise HTTPException(status_code=401, detail="Clé API invalide")


@app.get("/sante")
def sante():
    return {"statut": "ok"}


@app.post("/decision")
def decision(req: Requete, x_api_key: Optional[str] = Header(default=None)):
    _verifier_cle(x_api_key)
    cfg = Config(**(req.config or ConfigIn()).model_dump())
    d = decider(Etat(**req.etat.model_dump()), cfg)
    return asdict(d)
