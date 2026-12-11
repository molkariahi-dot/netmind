# NetMind-ML

Classification intelligente des pannes réseau.
Projet de fin de matière « Apprentissage automatique », réalisé en binôme (Molka, Menyar).

## Présentation

NetMind-ML est un agent local qui diagnostique les pannes d'un réseau informatique :

1. L'utilisateur décrit son problème dans l'interface Streamlit (ex. : « Je n'arrive pas à joindre 192.168.56.101 sur le port 80 »).
2. Ollama (modèle local `llama3.2:3b`) extrait l'hôte et le port de la demande.
3. Le collector Python exécute les tests réseau (ping, DNS, port, traceroute) et renvoie des mesures en JSON.
4. Un modèle de machine learning (Random Forest, fichier `joblib`) prédit le type de panne à partir de ces mesures.
5. Ollama rédige un diagnostic et des pistes de résolution à partir des mesures réelles.

Règles de conception :
- Le modèle ML décide du type de panne ; le LLM ne décide jamais.
- Le LLM n'exécute aucune commande : seul le collector lance des tests, avec une liste blanche d'outils.
- L'application diagnostique et recommande, mais ne modifie jamais la configuration réseau.

## Les 7 classes de pannes

| Classe | Signification |
|---|---|
| `normal` | Réseau sain |
| `panne_dns` | Le nom ne se résout pas, la connectivité par IP fonctionne |
| `hote_injoignable` | La machine cible ne répond à aucun test |
| `port_ferme` | L'hôte répond, le port refuse la connexion |
| `port_filtre` | L'hôte répond, le port ne répond pas (timeout, pare-feu) |
| `latence_elevee` | Le ping réussit avec un délai anormal |
| `perte_paquets` | Le ping réussit avec une perte importante |

## Variables du modèle

`ping_ok`, `latence_ms`, `perte_pct`, `dns_ok`, `dns_temps_ms`, `port_etat` (`ouvert` / `ferme` / `filtre`, sans accent), `connexion_ms`, `nb_sauts`, `dernier_saut_atteint`.
Variable cible : `type_panne`.

## Structure du dépôt

```
netmind/
├── app.py                 # Interface Streamlit
├── agent/
│   ├── classifier.py      # predire() et mesures_depuis_collector()
│   └── interpreter.py     # Ollama : extraire_cible() et expliquer()
├── collector/             # Tests réseau (ping, DNS, port, traceroute, validation)
├── notebook/
│   └── netmind.ipynb      # Notebook ML (6 étapes)
├── data/                  # CSV factice, puis vraie base netmind_faults.csv
├── scripts/
│   └── generate_fake_csv.py
├── models/
│   └── netmind_model.joblib
├── tests/                 # Tests pytest
├── CONTRAT_JSON.md        # Format JSON des échanges collector / modèle
└── requirements.txt
```

## Installation (Windows, PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Si PowerShell bloque l'activation :
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Vérifier la version de scikit-learn (le fichier `.joblib` en dépend) :
```powershell
python -c "import sklearn; print(sklearn.__version__)"
```
Résultat attendu : `1.10.0`.

## Ollama

1. Installer Ollama (https://ollama.com).
2. Télécharger le modèle :
   ```powershell
   ollama pull llama3.2:3b
   ```
3. Vérifier :
   ```powershell
   ollama list
   ```
Le modèle sélectionné doit être `llama3.2:3b` (local), pas un modèle `:cloud`.
Ollama doit être lancé avant l'application.

## Lancer l'application

```powershell
python -m streamlit run app.py
```
L'interface s'ouvre sur http://localhost:8501.

- Mode **Simulé** : les mesures viennent de scénarios prédéfinis (aucun test réseau). Utile pour tester le flux.
- Mode **Réel** : les mesures viennent du collector (en cours d'intégration).

## Lancer les tests

```powershell
python -m pytest tests/
```

## Notebook

Le notebook `notebook/netmind.ipynb` suit les six étapes de l'énoncé : présentation des données, exploration, prétraitement, modélisation (baseline, Random Forest, SVM avec GridSearchCV), évaluation, prédiction (`joblib` et `predire`).
Il s'exécute de bout en bout avec « Exécuter tout ». Le chemin du CSV est détecté automatiquement (VS Code ou Colab).

## Données

- `data/netmind_faults_fake.csv` : base factice (490 lignes, 7 classes × 70), générée par `scripts/generate_fake_csv.py`.
- `data/netmind_faults.csv` : vraie base, collectée sur des VMs Linux (VirtualBox) pendant que des pannes sont provoquées volontairement.

## État d'avancement

| Élément | État |
|---|---|
| Notebook étapes 1 à 6 (sur base factice) | Terminé |
| Modèle `joblib`, `classifier.py`, tests | Terminé |
| `interpreter.py` (Ollama) | Terminé |
| Interface Streamlit | Mode simulé fonctionnel |
| Collector (Menyar) | Intégration en cours |
| Vraie base `netmind_faults.csv` | En cours de collecte |
| Réentraînement sur la vraie base, rapport, soutenance | À faire |

## Limites connues

- Les résultats actuels (F1 macro CV : baseline 0,967 / Random Forest 0,982 / SVM 0,977) portent sur une base factice et sont optimistes. Ils seront remplacés par ceux de la vraie base.
- La base est petite et construite par l'équipe.
- Le modèle doit être entraîné avec des mesures collectées par le même collector et la même machine que ceux utilisés pour la démo.

## Perspectives

- Agrandir et diversifier la base (autres topologies, autres pannes).
- Importance des variables et historique des diagnostics.
- Correction automatique des pannes, avec confirmation explicite de l'utilisateur.

## Équipe

- Molka (Membre 1) : données, notebook ML, modèle, `classifier.py`, `interpreter.py`, `app.py`
- Menyar (Membre 2) : VMs, collector, collecte de la vraie base