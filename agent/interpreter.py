"""agent/interpreter.py : Ollama comprend la demande et explique le résultat.
Ollama ne décide jamais de la panne (c'est le modèle ML) et n'exécute aucune commande."""
import json
import re

import requests

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "llama3.2:3b"
HOST_RE = re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$|^[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")

# Plan B : recommandations fixes si Ollama est indisponible
RECOS = {
    "normal": "Le réseau fonctionne normalement. Aucune action nécessaire.",
    "panne_dns": "La résolution du nom échoue alors que la connexion par IP marche. Vérifiez l'orthographe du domaine et le serveur DNS configuré (essayez 8.8.8.8).",
    "hote_injoignable": "La machine ne répond à aucun test. Vérifiez qu'elle est allumée, son câble ou interface réseau, et le pare-feu.",
    "port_ferme": "La machine répond mais le port refuse la connexion. Vérifiez que le service écoute bien sur ce port.",
    "port_filtre": "La machine répond mais le port ne répond pas (timeout). Vérifiez les règles du pare-feu (ufw, iptables).",
    "latence_elevee": "Le ping réussit mais avec un délai anormal. Vérifiez la charge du réseau et de la machine, et le débit du lien.",
    "perte_paquets": "Le ping réussit avec une perte importante. Vérifiez le câble, le Wi-Fi et la saturation du lien.",
}


def _valider(host, port):
    """On ne fait jamais confiance au texte produit par le LLM."""
    if host is not None:
        host = str(host)
        if not HOST_RE.match(host):
            raise ValueError("hôte invalide")
    if port is not None:
        port = int(port)
        if not 1 <= port <= 65535:
            raise ValueError("port invalide")
    return host, port


def _extraire_regles(texte):
    h = re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b|\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\b", texte)
    p = re.search(r"port\s*(\d{1,5})", texte.lower())
    try:
        host, port = _valider(h.group(0) if h else None, p.group(1) if p else None)
    except ValueError:
        host, port = None, None
    return {"host": host, "port": port, "source": "regles"}


def extraire_cible(texte):
    """Phrase en langage naturel -> {'host', 'port', 'source'}."""
    prompt = (
        'Extrais la cible réseau de la demande. Réponds UNIQUEMENT en JSON : '
        '{"host": adresse IP ou nom de domaine ou null, "port": entier ou null}.\n'
        "Demande : " + texte
    )
    try:
        r = requests.post(OLLAMA_URL, json={
            "model": MODEL, "stream": False, "format": "json",
            "messages": [{"role": "user", "content": prompt}],
        }, timeout=30)
        r.raise_for_status()
        data = json.loads(r.json()["message"]["content"])
        host, port = _valider(data.get("host"), data.get("port"))
        return {"host": host, "port": port, "source": "llm"}
    except Exception:
        return _extraire_regles(texte)


def expliquer(mesures, panne, probas=None):
    """Mesures réelles + panne prédite par le modèle ML -> (explication, source)."""
    prompt = (
        "Tu es un assistant de diagnostic réseau. Le type de panne a déjà été "
        "déterminé par un modèle d'apprentissage : ne le change pas. "
        "En français, en 4 phrases maximum, explique la panne à partir des mesures "
        "ci-dessous et donne une ou deux pistes de résolution. N'invente aucune mesure.\n"
        f"Panne prédite : {panne}\nProbabilités : {probas}\nMesures : {mesures}"
    )
    try:
        r = requests.post(OLLAMA_URL, json={
            "model": MODEL, "stream": False,
            "messages": [{"role": "user", "content": prompt}],
        }, timeout=60)
        r.raise_for_status()
        return r.json()["message"]["content"].strip(), "llm"
    except Exception:
        return RECOS.get(panne, "Panne inconnue : vérifiez les mesures."), "regles"


if __name__ == "__main__":
    print(extraire_cible("Je n'arrive pas à joindre le port 80 de 192.168.56.101"))
    m = {"ping_ok": True, "latence_ms": 22, "perte_pct": 0, "dns_ok": False,
         "dns_temps_ms": 3000, "port_etat": "ouvert"}
    print(expliquer(m, "panne_dns"))