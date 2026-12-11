"""agent/classifier.py : prédiction du type de panne (modèle ML entraîné)."""
import unicodedata
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "netmind_model.joblib"

# Mêmes colonnes que dans le notebook (X_train.columns)
COLONNES = ["ping_ok", "latence_ms", "perte_pct", "dns_ok", "dns_temps_ms",
            "port_etat", "connexion_ms", "nb_sauts", "dernier_saut_atteint"]

# Contrat JSON (collector) -> valeurs du CSV d'entraînement
ETATS_PORT = {"open": "ouvert", "closed": "ferme", "filtered": "filtre",
              "ouvert": "ouvert", "ferme": "ferme", "filtre": "filtre"}

_modele = None


def _charger():
    global _modele
    if _modele is None:
        _modele = joblib.load(MODEL_PATH)
    return _modele


def _sans_accent(s):
    return unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower()


def predire(mesures: dict):
    """mesures brutes (dict avec les 9 colonnes) -> (panne, probabilités)."""
    ligne = {c: (np.nan if mesures.get(c) is None else mesures.get(c)) for c in COLONNES}
    if isinstance(ligne["port_etat"], str):
        ligne["port_etat"] = _sans_accent(ligne["port_etat"])  # 'filtré' -> 'filtre'
    X_new = pd.DataFrame([ligne], columns=COLONNES)
    modele = _charger()
    pred = modele.predict(X_new)[0]
    proba = dict(zip(modele.classes_,
                     modele.predict_proba(X_new)[0].round(3).tolist()))
    return pred, proba


def mesures_depuis_collector(ping: dict, dns: dict, port: dict, trace: dict) -> dict:
    """Convertit les 4 JSON du collector (CONTRAT_JSON.md) en mesures pour predire()."""
    hops = trace.get("hops") or []
    perte = ping.get("packet_loss", ping.get("loss_pct"))
    if perte is None and not ping.get("success"):
        perte = 100
    etat = port.get("state")
    return {
        "ping_ok": bool(ping.get("success")),
        "latence_ms": ping.get("latency_ms"),
        "perte_pct": perte,
        "dns_ok": bool(dns.get("success")),
        "dns_temps_ms": dns.get("latency_ms"),
        "port_etat": ETATS_PORT.get(etat, etat),
        "connexion_ms": port.get("latency_ms"),
        "nb_sauts": len(hops),
        "dernier_saut_atteint": bool(trace.get("success")),
    }