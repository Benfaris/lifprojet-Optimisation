import pulp as pl
import pandas as p
import math as m
import itertools
from pathlib import Path

# ---- PARAMETRES ----

RACINE_DU_DEPOT = Path(__file__).resolve().parents[2]   # RACINE DU DEPOT : LE SCRIPT EST DANS pulp/<dossier>/
FICHIER_DE_DONNEES = RACINE_DU_DEPOT / "DATA_V1.xlsx"   # FICHIER DE DONNEES A LA RACINE DU DEPOT
FICHIER_DU_PLANNING = RACINE_DU_DEPOT / "planning.xlsx"   # FICHIER DES TOURNEES ECRIT A LA RACINE DU DEPOT
FEUILLE_DE_DONNEES = "distance_inter_points" 
JOUR = p.Timestamp("2026-05-26")   # ON INDIQUE LE JOUR QUE NOUS VOULONS
AVANCE_MAX = 30
RETARD_MAX = 20
SEUIL_KM = 8
LAMBDA = 0.1

# ---- LECTURE DU FICHIER ----

data = p.read_excel(FICHIER_DE_DONNEES, sheet_name="Feuille 1", header=2, usecols="A,B,C,D,G", engine="openpyxl")

data.columns = ["vehicule", "adresse", "hrdv", "attente_aller", "distance_entrepot"]

data = data.set_index("vehicule")

data = data[data["hrdv"].dt.normalize() == JOUR]

data["rdv"] = ((data["hrdv"] - JOUR).dt.total_seconds() // 60).astype(int) 

distance = p.read_excel(FICHIER_DE_DONNEES, sheet_name=FEUILLE_DE_DONNEES, index_col=0)

# ---- CALCUL DES TOURNEES CANDIDATES ---- 

vehicules = list(data.index)   # LISTE CONTENANT LES VEHICULES
TC = data["rdv"].to_dict()   # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR HEURE DE RENDEZ-VOUS
distanceToEntrepot = data["distance_entrepot"]
paires = {}   # DICTIONNAIRE DES PAIRES CANDIDATES


for i, j in itertools.combinations(vehicules, 2) :   # MISE NE PLACE DE PAIRES DE VEHICULES
    ecartRdv = abs(TC[i] - TC[j])   # CALCUL DE L'ECART EN MINUTES ENTRE LES RDV
    dij = distance.loc[i,j]
    if ecartRdv <= AVANCE_MAX + RETARD_MAX and dij <= SEUIL_KM : 
        # ON PART DU POINT LE PLUS ELOIGNE DE L'ENTREPOT
        if distanceToEntrepot[i] >= distanceToEntrepot[j]:
            depart, arrivee = i, j
        else :
            depart, arrivee = j, i
        gain = distanceToEntrepot[depart] - dij
        paires[(i, j)] = {
            "depart" : depart,
            "arrivee": arrivee,
            "distance": dij,
            "ecartRdv": ecartRdv,
            "gain": gain,
            "poids": gain - LAMBDA * ecartRdv,
        }

# ---- MODELE PULP DE MUTUALISATION ----

prob = pl.LpProblem("Mutualisation", pl.LpMaximize)

x = {c: prob.add_variable(f"x_{c[0]}_{c[1]}", cat=pl.LpBinary) for c in paires}   # x = 1 SI LES DEUX VEHICULES SONT REGROUPES

prob += pl.lpSum(paires[c]["poids"] * x[c] for c in paires)   # OBJECTIF : MAXIMISER LA SOMME DES POIDS

for v in vehicules:   # CHAQUE VEHICULE EST DANS AU PLUS UNE PAIRE
    prob += pl.lpSum(x[c] for c in paires if v in c) <= 1, f"une_paire_max_{v}"

if paires:   # ON NE RESOUT QUE S'IL Y A AU MOINS UNE PAIRE CANDIDATE (SINON LE MODELE EST VIDE ET CBC PLANTE)
    stats = prob.solve(pl.COIN_CMD(msg=False))
    print("Statut :", stats.status_str)
    print("Objectif :", round(prob.objective.value(), 2))
    pairesChoisies = [c for c in paires if x[c].value() > 0.5]
else:
    pairesChoisies = []

pairesChoisies = [c for c in paires if x[c].value() > 0.5]   # > 0.5 PLUTOT QUE == 1 (ARRONDIS DU SOLVEUR)
for c in pairesChoisies:
    t = paires[c]
    print(f"{t['depart']} -> {t['arrivee']} : gain {t['gain']:.1f} km, écart RDV {t['ecartRdv']} min, poids {t['poids']:.1f}")


regroupes = [v for c in pairesChoisies for v in c]
assert len(regroupes) == len(set(regroupes)), "Un véhicule est dans deux paires"
seuls = [v for v in vehicules if v not in regroupes]
print("Véhicules seuls :", seuls)

# ---- CONSTRUCTION DU TABLEAU DU PLANNING ----

attenteAller = data["attente_aller"].to_dict()
planning = []

for v in pairesChoisies :
    t = paires[v]
    dep, sec = t["depart"], t["arrivee"]
    planning.append(
        {
            "planning" : f"{dep}+{sec}",
            "depart" : dep,
            "second" : sec,
            "nb_points" : 2,
            "distance_km" : t["distance"] + distanceToEntrepot[sec],   # LA DISTANCE EST DESORMAIS L'ADDITION DE LA DISTANCE ENTRE LES DEUX POINTS ET L'ENTREPOT
            "attente_aller" : attenteAller[dep] + attenteAller[sec],   # L'ATTENTE ALLER EST DESORMAIS L'ADDITION DES DEUX ATTENTE ALLER DES DEUX POINTS
            "hrdv1" : TC[dep],
            "hrdv2" : TC[sec],
        }
)

for v in seuls :
    planning.append(
            {
                "planning" : v,
                "depart" : v,
                "second" : None,
                "nb_points" : 1,
                "distance_km" : distanceToEntrepot[v],
                "attente_aller" : attenteAller[v],
                "hrdv1" : TC[v],
                "hrdv2" : None,
            }
)

planning = p.DataFrame(planning)
print (planning)

# ---- CONTROLES DU TABLEAU AVANT ECRITURE ----

assert planning["planning"].is_unique, "Deux tournées ont le même identifiant"

points = list(planning["depart"]) + list(planning["second"].dropna())
assert sorted(points) == sorted(vehicules), "Un véhicule manque ou apparaît plusieurs fois"

assert planning["nb_points"].sum() == len(vehicules), "Le nombre total de points est faux"

economie = distanceToEntrepot.sum() - planning["distance_km"].sum()
gainTotal = sum(paires[c]["gain"] for c in pairesChoisies)
assert abs(economie - gainTotal) < 1e-6, "L'économie de km ne correspond pas aux gains"

print(f"{len(planning)} tournées dont {len(pairesChoisies)} paires, {economie:.1f} km économisés")

# ---- CREATION DU NOUVEAU FICHIER POST MUTUALISATION ----

planning.to_excel(FICHIER_DU_PLANNING, index=False)