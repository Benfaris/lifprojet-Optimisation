# LIFProjet — Optimisation dirigée par les données et les contraintes : cas du transport

Projet de Licence 3 Informatique (Université Claude Bernard Lyon 1).

Le projet planifie les déchargements de camions sur un entrepôt : heures de départ, d'arrivée et de déchargement
de chaque véhicule, en respectant les rendez-vous, l'avance et le retard autorisés, les horaires de l'entrepôt,
un quai unique et une file d'attente limitée à 2 véhicules. Une étape de mutualisation regroupe ensuite
deux points de collecte proches dans une même tournée.

Deux méthodes exactes sont comparées :

- **PLNE** avec PuLP et le solveur CBC (Anas Benfaris) ;
- **programmation par contraintes** avec CP-SAT d'OR-Tools (Oumar Souleymane).

Ce dépôt contient la partie **PuLP**. Les codes **CP-SAT** sont dans le dépôt d'Oumar :
[S-oumar/Optimisation-de-transport](https://github.com/S-oumar/Optimisation-de-transport).

Le détail des modèles et des résultats est dans le rapport (`docs/rapport/Rapport_de_Projet.odt`).

## Organisation du dépôt

```
.
├── DATA_V1.xlsx                  données réelles (feuille « Feuille 1 ») et matrice des distances
│                                 entre points (feuille « distance_inter_points »)
├── requirements.txt
├── pulp/
│   ├── jeu_de_test/              versions 1 et 2 sur le jeu de test (15 véhicules écrits dans le code)
│   ├── donnees_reelles/          versions 1 à 4 sur les données réelles du 26 mai
│   └── mutualisation/            calcul des distances, choix des paires (PLNE) et planification (version 5)
└── docs/
    ├── rapport/                  rapport de projet
    ├── traductions_algorithmiques/   pseudo-code des scripts PuLP
    └── contraintes/              liste des contraintes de chaque version PuLP
```

## Installation

Python 3.10 ou plus récent.

```bash
pip install -r requirements.txt
```

PuLP 4 utilise le solveur CBC. Si `pl.COIN_CMD` ne trouve pas CBC, installez-le avec le gestionnaire de paquets
du système (`coinor-cbc`) ou avec `pip install cbcbox`.

## Exécution

Les scripts trouvent leurs fichiers à partir de leur propre emplacement dans le dépôt
(`DATA_V1.xlsx` et `planning.xlsx` à la racine) : ils peuvent être lancés depuis n'importe quel dossier.
Les commandes ci-dessous sont écrites depuis la racine du dépôt.

### PuLP sans mutualisation

```bash
python pulp/jeu_de_test/v1.py
python pulp/jeu_de_test/v2.py
python pulp/donnees_reelles/v1_data.py      # ... jusqu'à v4_data.py
```

### PuLP avec mutualisation (trois étapes, dans cet ordre)

```bash
python pulp/mutualisation/calcul_distance.py   # 1. géocode les communes (API geo.api.gouv.fr, accès Internet)
                                               #    et écrit la feuille distance_inter_points de DATA_V1.xlsx
python pulp/mutualisation/mutualisation.py     # 2. choisit les paires de points et écrit planning.xlsx à la racine
python pulp/mutualisation/v5_data.py           # 3. planifie les tournées de planning.xlsx
```

L'étape 1 est facultative : la feuille `distance_inter_points` est déjà présente dans `DATA_V1.xlsx`.

## Résultats principaux (données du 26 mai, 16 points)

| Version | Statut | Tournées | Distance | Attente globale | Retard |
|---|---|---|---|---|---|
| PuLP version 4 (sans mutualisation) | Optimal | 16 | 150,0 km | 160 min | 266 min |
| PuLP version 5 (mutualisation, S = 8 km) | Optimal | 12 | 122,9 km | 130 min | 386 min (par point) |
| CP-SAT mutualisation (S = 8 km), [dépôt d'Oumar](https://github.com/S-oumar/Optimisation-de-transport) | OPTIMAL | 12 | 122,9 km | 0 min | 170 min (par tournée), 350 min (par point) |

Les deux solveurs choisissent les mêmes quatre paires (p3 → p11, p13 → p10, p4 → p6, p8 → p15).
Les écarts d'attente et de retard viennent des paramètres propres à chaque programme
(vitesse, horaires, départ minimal des conducteurs, reprogrammation, fonction objectif) :
voir la partie 4.5 du rapport.

Avec S = 8 km, `mutualisation.py` affiche le statut `GapLimit` : CBC indique
« Optimal solution found (within gap tolerance) » avec un écart nul à la borne, que PuLP 4 traduit par ce statut.
La solution est optimale.

## Auteurs

- Anas Benfaris — modèles PuLP, calcul des distances, mutualisation PLNE
- Oumar Souleymane — modèles CP-SAT ([S-oumar/Optimisation-de-transport](https://github.com/S-oumar/Optimisation-de-transport))
