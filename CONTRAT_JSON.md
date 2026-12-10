# Contrat JSON NetMind

Chaque fonction du collector renvoie un dictionnaire Python avec ces champs de base :

| Champ | Type | Description |
|---|---|---|
| test | string | "ping", "dns", "traceroute" ou "port" |
| target | string | hôte testé |
| success | bool | true si le test a réussi |
| latency_ms | number ou null | latence en millisecondes |
| raw_output | string | sortie brute de la commande |
| error | string ou null | message d'erreur, sinon null |

## Ping
```json
{"test": "ping", "target": "8.8.8.8", "success": true, "latency_ms": 23,
 "packet_loss": 0, "raw_output": "...", "error": null}
```

## DNS
```json
{"test": "dns", "target": "google.com", "success": true, "latency_ms": null,
 "resolved_ip": "142.250.200.14", "raw_output": "...", "error": null}
```

## Traceroute
```json
{"test": "traceroute", "target": "8.8.8.8", "success": false, "latency_ms": null,
 "hops": [{"hop": 1, "ip": "192.168.56.1", "latency_ms": 1},
          {"hop": 2, "ip": null, "latency_ms": null}],
 "last_hop": 1, "raw_output": "...", "error": null}
```

## Port
```json
{"test": "port", "target": "192.168.56.101", "success": false, "latency_ms": null,
 "port": 80, "state": "closed", "raw_output": "", "error": null}
```
`state` vaut "open", "closed" ou "filtered" (timeout).

## Règle
Aucun champ ne peut être renommé ou supprimé sans prévenir l'autre membre.