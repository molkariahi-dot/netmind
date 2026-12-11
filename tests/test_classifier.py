from agent.classifier import predire


def test_panne_dns():
    m = {
        "ping_ok": True, "latence_ms": 22, "perte_pct": 0, "dns_ok": False,
        "dns_temps_ms": 3000, "port_etat": "ouvert", "connexion_ms": 30,
        "nb_sauts": 5, "dernier_saut_atteint": True,
    }
    assert predire(m)[0] == "panne_dns"