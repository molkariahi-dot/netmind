from agent.classifier import mesures_depuis_collector, predire
def test_panne_dns():
    m = {
        "ping_ok": True, "latence_ms": 22, "perte_pct": 0, "dns_ok": False,
        "dns_temps_ms": 3000, "port_etat": "ouvert", "connexion_ms": 30,
        "nb_sauts": 5, "dernier_saut_atteint": True,
    }
    assert predire(m)[0] == "panne_dns"

def test_pipeline_collector_panne_dns():
    ping = {"test": "ping", "success": True, "latency_ms": 22, "packet_loss": 0}
    dns = {"test": "dns", "success": False, "latency_ms": 3000}
    port = {"test": "port", "success": True, "latency_ms": 30, "state": "open"}
    trace = {"test": "traceroute", "success": True,
             "hops": [{"hop": i, "ip": f"10.0.0.{i}", "latency_ms": 1} for i in range(1, 6)]}
    mesures = mesures_depuis_collector(ping, dns, port, trace)
    assert predire(mesures)[0] == "panne_dns"