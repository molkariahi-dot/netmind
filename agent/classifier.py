import unicodedata
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "netmind_model.joblib"
COLONNES = ["ping_ok", "latence_ms", "perte_pct", "dns_ok", "dns_temps_ms",
            "port_etat", "connexion_ms", "nb_sauts", "dernier_saut_atteint"]

_modele = None
def _charger():
    global _modele
    if _modele is None:
        _modele = joblib.load(MODEL_PATH)
    return _modele
def _charger():
    global _modele
    if _modele is None:
        _modele = joblib.load(MODEL_PATH)
    return _modele
def _sans_accent(s):
    return unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower()
def predire(mesures: dict):
    """mesures brutes (dict avec les 9 colonnes) -> (panne, probabilités)."""
    ligne = {c: mesures.get(c, np.nan) for c in COLONNES}
    ligne["port_etat"] = _sans_accent(ligne["port_etat"]) if isinstance(ligne["port_etat"], str) else ligne["port_etat"]  # 'filtré' -> 'filtre'
    X_new = pd.DataFrame([ligne], columns=COLONNES)
    modele = _charger()
    pred = modele.predict(X_new)[0]
    proba = dict(zip(modele.classes_,
                     modele.predict_proba(X_new)[0].round(3).tolist()))
    return pred, proba
def mesures_depuis_collector(ping: dict, dns: dict, port: dict, trace: dict) -> dict:
    """Convertit les 4 JSON du collector en mesures pour predire().
    Les clés ci-dessous sont des HYPOTHESES : aligne-les sur CONTRAT_JSON.md."""
    return {
        "ping_ok": bool(ping.get("success")),
        "latence_ms": ping.get("latency_ms"),
        "perte_pct": ping.get("packet_loss", ping.get("loss_pct")),
        "dns_ok": bool(dns.get("success")),
        "dns_temps_ms": dns.get("latency_ms"),
        "port_etat": {"open": "ouvert", "closed": "ferme", "filtered": "filtre"}.get(port.get("state"), port.get("state")),
        "connexion_ms": port.get("latency_ms"),
        "nb_sauts": len(trace.get("hops") or []),
        "dernier_saut_atteint": bool(trace.get("success")),
    }




