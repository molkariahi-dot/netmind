"""
NetMind - Collector (Membre 2)
Tests réseau : ping, DNS, port, traceroute.
Chaque test renvoie un dict au format de CONTRAT_JSON.md (noms anglais).
collecter() convertit ces dicts en mesures au format du CSV (noms français du cahier des charges).
Sécurité : entrées validées, liste d'arguments (jamais shell=True), timeout sur chaque test.
Dépendance : pip install dnspython
"""
import argparse
import ipaddress
import json
import platform
import re
import socket
import subprocess
import sys
import time

import dns.exception
import dns.resolver

IS_WINDOWS = platform.system() == "Windows"
HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)([a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)*"
    r"[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$"
)
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
TIME_RE = re.compile(r"<?\s*(\d+(?:[.,]\d+)?)\s*ms")

TRACE_MAX_SAUTS = 15
TRACE_TIMEOUT_MS = 1000

# Colonnes officielles du CSV (cahier des charges, section 2.3)
COLONNES_CSV = ["ping_ok", "latence_ms", "perte_pct", "dns_ok", "dns_temps_ms",
                "port_etat", "connexion_ms", "nb_sauts", "dernier_saut_atteint",
                "type_panne"]

# Contrat JSON (anglais) -> CSV (français)
ETAT_PORT_CSV = {"open": "ouvert", "closed": "ferme", "filtered": "filtre"}


# ---------- Validation des entrées ----------
def valider_hote(hote):
    """Accepte une adresse IP ou un nom de domaine valide, sinon lève ValueError."""
    hote = str(hote).strip()
    try:
        ipaddress.ip_address(hote)
        return hote
    except ValueError:
        pass
    if HOSTNAME_RE.match(hote):
        return hote
    raise ValueError(f"Hôte invalide : {hote!r}")


def valider_port(port):
    """Accepte un entier entre 1 et 65535, sinon lève ValueError."""
    try:
        p = int(port)
    except (TypeError, ValueError):
        raise ValueError(f"Port invalide : {port!r}")
    if not 1 <= p <= 65535:
        raise ValueError(f"Port hors plage (1-65535) : {p}")
    return p


def _ms(debut):
    return round((time.perf_counter() - debut) * 1000, 2)


# ---------- Test 1 : ping ----------
def test_ping(hote, nb=4, timeout_s=2):
    hote = valider_hote(hote)
    if IS_WINDOWS:
        cmd = ["ping", "-n", str(nb), "-w", str(timeout_s * 1000), hote]
    else:
        cmd = ["ping", "-c", str(nb), "-W", str(timeout_s), hote]

    res = {"test": "ping", "target": hote, "success": False, "latency_ms": None,
           "packet_loss": None, "raw_output": "", "error": None}
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=nb * timeout_s + 5,
                           encoding="cp850" if IS_WINDOWS else "utf-8",
                           errors="replace")
        sortie = p.stdout + p.stderr
        res["raw_output"] = sortie
    except subprocess.TimeoutExpired:
        res.update(error="timeout de la commande ping", packet_loss=100.0)
        return res
    except FileNotFoundError:
        res["error"] = "commande ping introuvable"
        return res

    # Perte : premier pourcentage de la sortie (Windows FR/EN et Linux)
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", sortie)
    if m:
        res["packet_loss"] = float(m.group(1).replace(",", "."))

    # Latence moyenne
    if IS_WINDOWS:
        m = re.search(r"(?:Moyenne|Average)\s*=\s*(\d+)\s*ms", sortie)
    else:
        m = re.search(r"=\s*[\d.]+/([\d.]+)/", sortie)
    if m:
        res["latency_ms"] = float(m.group(1))

    # Succès seulement si de vraies réponses ont été reçues.
    # Piège Windows : « Impossible de joindre l'hôte de destination » est compté
    # comme une réponse (0 % de perte) alors que la cible n'a pas répondu.
    res["success"] = res["latency_ms"] is not None
    if not res["success"]:
        res["packet_loss"] = 100.0
        res["error"] = "aucune réponse de la cible"
    return res


# ---------- Test 2 : DNS ----------
def test_dns(nom, serveur, timeout_s=2):
    nom = valider_hote(nom)
    ipaddress.ip_address(serveur)  # le serveur DNS doit être une IP
    # latency_ms = temps de résolution (ou d'échec) en ms
    res = {"test": "dns", "target": nom, "success": False, "latency_ms": None,
           "resolved_ip": None, "server": serveur, "raw_output": "", "error": None}

    r = dns.resolver.Resolver(configure=False)  # n'utilise pas le DNS de Windows
    r.nameservers = [serveur]
    r.timeout = timeout_s
    r.lifetime = timeout_s

    debut = time.perf_counter()
    try:
        reponse = r.resolve(nom, "A")
        res["resolved_ip"] = reponse[0].to_text()
        res["raw_output"] = reponse.rrset.to_text()
        res["success"] = True
    except dns.resolver.NXDOMAIN:
        res["error"] = "domaine inexistant"
    except dns.resolver.NoAnswer:
        res["error"] = "pas d'enregistrement A"
    except dns.resolver.NoNameservers:
        res["error"] = "le serveur DNS a refusé ou échoué"
    except dns.exception.Timeout:
        res["error"] = "timeout du serveur DNS"
    except Exception as e:
        res["error"] = f"erreur DNS : {e}"
    res["latency_ms"] = _ms(debut)
    return res


# ---------- Test 3 : port TCP ----------
def test_port(hote, port, timeout_s=3):
    hote = valider_hote(hote)
    port = valider_port(port)
    # state : "open", "closed" ou "filtered" (contrat). latency_ms = durée de la connexion.
    res = {"test": "port", "target": hote, "success": False, "latency_ms": None,
           "port": port, "state": None, "raw_output": "", "error": None}

    debut = time.perf_counter()
    try:
        with socket.create_connection((hote, port), timeout=timeout_s):
            res["state"] = "open"
            res["success"] = True
    except ConnectionRefusedError:      # l'hôte répond « non » : RST
        res["state"] = "closed"
    except socket.timeout:              # aucune réponse : pare-feu DROP
        res["state"] = "filtered"
        res["error"] = "pas de réponse (timeout)"
    except OSError as e:                # hôte injoignable, pas de route...
        res["state"] = "filtered"
        res["error"] = str(e)
    res["latency_ms"] = _ms(debut)
    return res


# ---------- Test 4 : traceroute ----------
def _parser_saut(ligne):
    """Transforme une ligne de tracert/traceroute en {"hop", "ip", "latency_ms"}."""
    num = int(re.match(r"^\s*(\d+)", ligne).group(1))
    reste = ligne.split(None, 1)[1] if len(ligne.split(None, 1)) > 1 else ""
    ips = IP_RE.findall(reste)
    temps = [float(t.replace(",", ".")) for t in TIME_RE.findall(reste)]
    return {"hop": num,
            "ip": ips[-1] if ips else None,
            "latency_ms": round(sum(temps) / len(temps), 2) if temps else None}


def test_traceroute(hote):
    hote = valider_hote(hote)
    if IS_WINDOWS:
        cmd = ["tracert", "-d", "-h", str(TRACE_MAX_SAUTS),
               "-w", str(TRACE_TIMEOUT_MS), hote]
    else:
        cmd = ["traceroute", "-n", "-m", str(TRACE_MAX_SAUTS),
               "-w", str(max(1, TRACE_TIMEOUT_MS // 1000)), hote]

    # success = la cible a été atteinte ; hops = liste de sauts ; last_hop = n° du dernier saut
    res = {"test": "traceroute", "target": hote, "success": False, "latency_ms": None,
           "hops": [], "last_hop": None, "raw_output": "", "error": None}
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=TRACE_MAX_SAUTS * 3 * (TRACE_TIMEOUT_MS / 1000) + 10,
                           encoding="cp850" if IS_WINDOWS else "utf-8",
                           errors="replace")
        sortie = p.stdout + p.stderr
        res["raw_output"] = sortie
    except subprocess.TimeoutExpired:
        res["error"] = "timeout de la commande traceroute"
        return res
    except FileNotFoundError:
        res["error"] = "commande traceroute introuvable"
        return res

    # Lignes de sauts : elles commencent par un numéro
    lignes = [l for l in sortie.splitlines() if re.match(r"^\s*\d+\s+", l)]
    if not lignes:
        res["error"] = "sortie traceroute illisible"
        return res

    res["hops"] = [_parser_saut(l) for l in lignes]
    res["last_hop"] = res["hops"][-1]["hop"]
    res["latency_ms"] = res["hops"][-1]["latency_ms"]

    # Cible atteinte = le dernier saut a l'IP de la cible
    try:
        ip_cible = hote if IP_RE.fullmatch(hote) else socket.gethostbyname(hote)
    except OSError:
        ip_cible = None
    res["success"] = ip_cible is not None and res["hops"][-1]["ip"] == ip_cible
    if not res["success"]:
        res["error"] = "cible non atteinte"
    return res


# ---------- Collecte complète : une ligne de la base ----------
def collecter(hote, port, nom_dns, serveur_dns):
    ping = test_ping(hote)
    dns_ = test_dns(nom_dns, serveur_dns)
    prt = test_port(hote, port)
    trc = test_traceroute(hote)
    mesures = {
        "cible": hote,
        "port": prt["port"],
        "ping_ok": ping["success"],
        "latence_ms": ping["latency_ms"],
        "perte_pct": ping["packet_loss"],
        "dns_ok": dns_["success"],
        "dns_temps_ms": dns_["latency_ms"],
        "port_etat": ETAT_PORT_CSV.get(prt["state"]),
        "connexion_ms": prt["latency_ms"],
        "nb_sauts": trc["last_hop"],
        "dernier_saut_atteint": trc["success"] if trc["last_hop"] is not None else None,
    }
    return {"mesures": mesures, "details": [ping, dns_, prt, trc]}


def ligne_csv(mesures, type_panne=""):
    """Une ligne au format officiel du CSV (valeur manquante = cellule vide)."""
    valeurs = dict(mesures, type_panne=type_panne)
    return ",".join("" if valeurs.get(c) is None else str(valeurs[c])
                    for c in COLONNES_CSV)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NetMind - collector réseau")
    parser.add_argument("--host", required=True, help="IP ou nom de la cible")
    parser.add_argument("--port", required=True, help="port TCP à tester")
    parser.add_argument("--dns-name", required=True, help="nom à résoudre")
    parser.add_argument("--dns-server", default="192.168.56.10", help="IP du serveur DNS")
    parser.add_argument("--details", action="store_true", help="afficher aussi le détail de chaque test")
    parser.add_argument("--csv", action="store_true", help="afficher une ligne au format CSV")
    parser.add_argument("--type-panne", default="", help="étiquette pour la colonne type_panne")
    args = parser.parse_args()

    try:
        resultat = collecter(args.host, args.port, args.dns_name, args.dns_server)
    except ValueError as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        sys.exit(1)

    if args.csv:
        print(",".join(COLONNES_CSV))
        print(ligne_csv(resultat["mesures"], args.type_panne))
    else:
        sortie = resultat if args.details else resultat["mesures"]
        print(json.dumps(sortie, indent=2, ensure_ascii=False))