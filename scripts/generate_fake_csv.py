import numpy as np
import pandas as pd
rng = np.random.default_rng(42)
N = 70 
def base(n):
    return pd.DataFrame({
        "ping_ok": True,
        "latence_ms": rng.uniform(1, 40, n),
        "perte_pct": 0.0,
        "dns_ok": True,
        "dns_temps_ms": rng.uniform(5, 80, n),
        "port_etat": "ouvert",
        "connexion_ms": rng.uniform(1, 60, n),
        "nb_sauts": rng.integers(1, 9, n),
        "dernier_saut_atteint": True,
    })
frames = []
for classe in ["normal", "panne_dns", "hote_injoignable", "port_ferme",
               "port_filtre", "latence_elevee", "perte_paquets"]:
    d = base(N)
    if classe == "panne_dns":
        d["dns_ok"] = False
        d["dns_temps_ms"] = rng.uniform(2000, 5000, N)
    elif classe == "hote_injoignable":
        d["ping_ok"] = False
        d["latence_ms"] = np.nan
        d["perte_pct"] = 100.0
        d["port_etat"] = "filtre"
        d["connexion_ms"] = np.nan
        d["dernier_saut_atteint"] = False
    elif classe == "port_ferme":
        d["port_etat"] = "ferme"
        d["connexion_ms"] = rng.uniform(1, 20, N)
    elif classe == "port_filtre":
        d["port_etat"] = "filtre"
        d["connexion_ms"] = np.nan
    elif classe == "latence_elevee":
        d["latence_ms"] = rng.uniform(50, 500, N)
    elif classe == "perte_paquets":
        d["perte_pct"] = rng.uniform(5, 30, N)
    d["type_panne"] = classe
    frames.append(d)
df = pd.concat(frames, ignore_index=True)
bruit = rng.choice(df.index[df["ping_ok"]], size=int(0.05 * len(df)), replace=False)
df.loc[bruit, "latence_ms"] = rng.uniform(30, 80, len(bruit))
df = df.sample(frac=1, random_state=42).reset_index(drop=True)
df.to_csv("data/netmind_faults_fake.csv", index=False)
print(df.shape)
print(df["type_panne"].value_counts())
