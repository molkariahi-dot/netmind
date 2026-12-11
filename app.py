"""NetMind-ML : interface Streamlit (F1).
Lancer :  streamlit run app.py
Fichiers necessaires dans le meme dossier : netmind_model.joblib, netmind_collector.py
"""
import ipaddress, json, re
from pathlib import Path

import joblib
import pandas as pd
import requests
import streamlit as st

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.2:3b"          # ou "qwen2.5:3b"
MODEL_PATH = Path(__file__).parent / "netmind_model.joblib"

COLONNES = ["ping_ok", "latence_ms", "perte_pct", "dns_ok", "dns_temps_ms",
            "port_etat", "connexion_ms", "nb_sauts", "dernier_saut_atteint"]
BOOLS = ["ping_ok", "dns_ok", "dernier_saut_atteint"]


# ---------- validation des entrees (F11) ----------
def hote_valide(h: str) -> bool:
    try:
        ipaddress.ip_address(h)
        return True
    except ValueError:
        if re.fullmatch(r"[\d.]+", h):   # ex. 999.1.1.1 : fausse IP
            return False
        return bool(re.fullmatch(r"(?=.{1,253}$)([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)*[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", h))


def port_valide(p) -> bool:
    return isinstance(p, int) and 1 <= p <= 65535


# ---------- Ollama ----------
def ollama(prompt: str, timeout: int = 90) -> str:
    r = requests.post(OLLAMA_URL, json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
                      timeout=timeout)
    r.raise_for_status()
    return r.json()["response"]


def extraire_cible_regles(texte: str):
    """Plan B sans Ollama : IP / domaine et port trouves par regex."""
    m_ip = re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", texte)
    m_dom = re.search(r"\b(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}\b", texte)
    m_port = re.search(r"(?:port\s*:?\s*|:)(\d{1,5})\b", texte, re.I)
    hote = m_ip.group(0) if m_ip else (m_dom.group(0) if m_dom else None)
    port = int(m_port.group(1)) if m_port else 80
    return hote, port


def extraire_cible(texte: str):
    prompt = ("Extrait l'hote (IP ou nom de domaine) et le port de cette demande. "
              'Reponds UNIQUEMENT avec un JSON : {"hote": "...", "port": 80}. '
              "Si le port n'est pas donne, mets 80.\n\nDemande : " + texte)
    try:
        brut = ollama(prompt)
        data = json.loads(re.search(r"\{.*\}", brut, re.S).group(0))
        return str(data["hote"]).strip(), int(data["port"]), "ollama"
    except Exception:
        hote, port = extraire_cible_regles(texte)   # Plan B
        return hote, port, "regles"


# ---------- modele ML ----------
@st.cache_resource
def charger_modele():
    return joblib.load(MODEL_PATH)


def predire(mesures: dict) -> str:
    ligne = pd.DataFrame([mesures]).reindex(columns=COLONNES)
    for c in BOOLS:
        ligne[c] = ligne[c].map(lambda v: 1 if str(v).strip().lower() in ("true", "1", "oui") else 0)
    return charger_modele().predict(ligne)[0]


# ---------- explication (F10) ----------
EXPLICATIONS_SECOURS = {
    "normal": "Les tests sont bons : le reseau semble sain.",
    "panne_dns": "Le nom ne se resout pas alors que la connectivite IP fonctionne. Verifiez le serveur DNS configure (resolv.conf) et testez avec un autre serveur DNS.",
    "hote_injoignable": "La machine cible ne repond a aucun test. Verifiez qu'elle est allumee, son interface reseau, son adresse IP et le cable ou le reseau virtuel.",
    "port_ferme": "L'hote repond mais le port refuse la connexion. Verifiez que le service ecoute bien sur ce port.",
    "port_filtre": "L'hote repond mais le port ne repond pas (timeout). Verifiez le pare-feu (ufw / iptables) de la machine cible.",
    "latence_elevee": "Le ping reussit mais avec un delai anormal. Verifiez la charge du reseau et la qualite de la liaison.",
    "perte_paquets": "Le ping reussit avec une perte importante. Verifiez la liaison physique ou virtuelle et la congestion.",
}


def expliquer(panne: str, mesures: dict) -> str:
    prompt = ("Tu es un assistant de diagnostic reseau. Un modele de machine learning a predit la panne "
              f"« {panne} » a partir de ces mesures reelles : {json.dumps(mesures, ensure_ascii=False)}. "
              "Explique en francais, en 4 phrases maximum, pourquoi, puis donne 2 ou 3 pistes de resolution. "
              "Ne propose aucune commande a executer automatiquement. N'invente aucune mesure.")
    try:
        return ollama(prompt)
    except Exception:
        return ("⚠️ Ollama ne repond pas (verifiez qu'il est lance : `ollama serve`). "
                "Explication de secours : " + EXPLICATIONS_SECOURS.get(panne, ""))


# ---------- interface ----------
def main():
    st.set_page_config(page_title="NetMind-ML", page_icon="🛰️")
    st.title("NetMind-ML")
    st.caption("Diagnostic de pannes reseau : tests reels, modele ML, explication par une IA locale. "
               "NetMind diagnostique et recommande, il ne modifie jamais la configuration.")

    with st.sidebar:
        st.header("Options")
        nom_dns = st.text_input("Nom DNS a tester (optionnel)", "")
        serveur_dns = st.text_input("Serveur DNS (optionnel)", "")

    demande = st.text_area("Decrivez votre probleme",
                           placeholder="Je n'arrive pas a joindre le serveur web 192.168.56.119 sur le port 8080")

    if st.button("Diagnostiquer", type="primary"):
        if not demande.strip():
            st.warning("Ecrivez d'abord votre demande.")
            return

        with st.spinner("Analyse de la demande..."):
            hote, port, origine = extraire_cible(demande)
        if not hote or not hote_valide(hote) or not port_valide(port):
            st.error(f"Cible invalide ou introuvable (hote={hote}, port={port}). "
                     "Indiquez une adresse IP ou un nom de domaine, et un port entre 1 et 65535.")
            return
        st.info(f"Cible : **{hote}**, port **{port}** (extraction : {origine})")

        try:
            from netmind_collector import collecter
        except ImportError:
            st.error("netmind_collector.py est introuvable dans le dossier de l'application.")
            return

        with st.spinner("Tests reseau en cours (ping, DNS, port, traceroute)..."):
            try:
                resultat = collecter(hote, port, nom_dns or None, serveur_dns or None)
                mesures = resultat["mesures"]
            except Exception as e:
                st.error(f"Echec de la collecte : {e}")
                return

        try:
            panne = predire(mesures)
        except Exception as e:
            st.error(f"Echec de la prediction : {e}")
            return

        st.subheader("Diagnostic")
        st.success(f"Panne predite : **{panne}**")

        with st.spinner("Redaction de l'explication..."):
            st.write(expliquer(panne, mesures))

        with st.expander("Preuves : mesures reelles"):
            st.json(mesures)
            if isinstance(resultat, dict) and len(resultat) > 1:
                st.json(resultat)


if __name__ == "__main__":
    main()