import pulp as pl
import pandas as p
import math
from pathlib import Path

# ---- LECTURE DU FICHIER EXCEL ----

RACINE_DU_DEPOT = Path(__file__).resolve().parents[2]   # RACINE DU DEPOT : LE SCRIPT EST DANS pulp/<dossier>/
FICHIER_DE_DONNEES = RACINE_DU_DEPOT / "DATA_V1.xlsx"   # FICHIER DE DONNEES A LA RACINE DU DEPOT

data = p.read_excel(FICHIER_DE_DONNEES, sheet_name="Feuille 1", header=2, usecols="A,C,D,G", engine="openpyxl")

data.columns = ["vehicule", "hrdv", "attente_aller", "distance_km"]

data = data.set_index("vehicule")

# ---- PARAMETRES MIS EN PLACE ----

VITESSE_KMH = 50    # ON POSE LA VITESSE MOYENNE DES VEHICULES A 50 KM/H
DUREE_DECHARGEMENT = 20 # ON POSE UNE DUREE GLOBALE DE DECHARGEMENT A 20 MINUTES
AVANCE_MAX = 30 # ON POSE UNE AVANCE MAXIMAL SUR LE PLANNING
RETARD_MAX = 60 # ON POSE UN RETARD MAXIMUM EGALEMENT
OUVERTURE_ENTREPOT = 420 # ON POSE UNE HEURE D'OUVERTURE DE L'ENTREPOT  (7H * 60 = 420 MINUTES)
FERMETURE_ENTREPOT = 1200 # ON POSE UNE HEURE DE FERMETURE DE L'ENTREPOT  (20H * 60 = 1200 MINUTES)
MAX_EN_ATTENTE = 2  # UNIQUEMENT 2 VEHICULES PEUVENT ATTENDRE SIMULTANEMENT

M = 1800    # PLUS PETITE VALEUR NON-ATTEIGNABLE

# ---- CHOIX DU JOUR SUR LEQUEL ON TRAVAIL  ----
# ---- Les données utilisées présentes des rendez vous sur deux jours différents donc sur cette version j'ai
#      décidé de travailler uniquement sur un seul jour ----

JOUR = p.Timestamp("2026-05-26")    # ON INDIQUE LE JOUR QUE NOUS VOULONS
data = data[data["hrdv"].dt.normalize() == JOUR]    # ON PREND EN COMPTE UNIQUEMENT LES VEHICULES QUI DECHARGENT LE JOUR INDIQUES CI-DESSUS 

# ---- CONVERSION EN MINUTES DEPUIS MINUIT ----

data["rdv"] = ((data["hrdv"] - JOUR).dt.total_seconds() // 60).astype(int)     # ON PASSE L'HEURE DE RENDEZ-VOUS EN MINUTES DEPUIS MINUIT 
data["trajet"] = (data["distance_km"] / VITESSE_KMH * 60).apply(math.ceil).astype(int)     # ON CALCULE LE TEMPS DE TRAJET EN MINUTES DEPUIS LA FORMULE VITTESSE = DISTANCE / TEMPS

# ---- DONNEES POUR LE MODELE ----

vehicules = list(data.index)    # LISTE CONTENANT LES VEHICULES
TC = data["rdv"].to_dict()    # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR HEURE DE RENDEZ-VOUS
temps_trajet = data["trajet"].to_dict()     # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR TRAJET
attente_aller = data["attente_aller"].to_dict()    # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR ATTENTE AVANT DE PARTIR DE L'ENTREPOT DE CHARGEMENT

# ---- DECLARATION DE NOTRE PROBLEME A OPTIMISER ----

prob = pl.LpProblem("Optiimisation_multi-critères_sur_données_concrètes_v1.0", pl.LpMinimize)

# ---- MISE EN PLACE DE NOS VARIABLES DE DECISIONS ----

arrivee = {i: prob.add_variable(f"arrivee_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT L'HEURE D'ARRIVEE POUR CHAQUE VEHICULES
depart = {i: prob.add_variable(f"depart_{i}", 0, M) for i in vehicules}    # VARIABLE REPRESENTANT L'HEURE DE DEPART POUR CHAQUE VEHICULES
debut_dechargement = {i: prob.add_variable(f"debut_{i}", 0, M) for i in vehicules}    # VARIABLE REPRESENTANT L'HEURE DE DEBUT DE DECHARGEMENT POUR CHAQUE VEHICULES
attente = {i: prob.add_variable(f"attente_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT LE TEMPS D'ATTENTE POUR CHAQUE VEHICULES
retard = {i: prob.add_variable(f"retard_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT LE TEMPS DE RETARD PAR RAPPORT AU PLANNING POUR CHAQUE VEHICULES
ordre = sorted(vehicules, key = lambda v: TC[v])   # VARIABLE REPRESENTANT L'ORDRE DE PASSAGE DES VEHICULES

# ---- MISE EN PLACE DE NOS CONTRAINTES ----

for i in vehicules:
    prob += (arrivee[i] == depart[i] + temps_trajet[i] + attente_aller[i])  # CALCUL DE L'ARRIVEE DES VEHICULES 
    prob += (arrivee[i] >= TC[i] - AVANCE_MAX)  # INTERDICTION D'ARRIVEE PLUS DE AVANCE_MAX MINUTES A L'AVANCE
    prob += (debut_dechargement[i] >= arrivee[i])   # PAS DE DECHARGEMENT AVANT L'ARRIVEE DE NOTRE VEHICULE
    prob += (debut_dechargement[i] >= TC[i])    # PAS DE DECHARGEMENT AVANT L'HEURE PLANIFIEE  
    prob += (attente[i] == debut_dechargement[i] - arrivee[i])   # CALCUL DU TEMPS D'ATTENTE
    prob += (retard[i] == debut_dechargement[i] - TC[i])    # CALCUL DU TEMPS DE RETARD PRIS SUR LE PLANNING
    prob += (retard[i] <= RETARD_MAX)   # MISE EN PLACE D'UN RETARD MAXIMUM
    prob += (arrivee[i] >= OUVERTURE_ENTREPOT)   # AUCUNE ARRIVEE AVANT L'OUVERTURE DE L'ENTREPOT
    prob += (arrivee[i] <= FERMETURE_ENTREPOT)   # AUCUNE ARRIVEE APRES LA FERMETURE DE L'ENTREPOT

for prec,suiv in zip(ordre, ordre[1:]):
    prob+= debut_dechargement[suiv] >= debut_dechargement[prec] + DUREE_DECHARGEMENT

for k in range(2, len(ordre)):
    prob += arrivee[ordre[k]] >= debut_dechargement[ordre[k - 2]]

# ---- OBJECTIFS A ATTEINDRE ----

prob += pl.lpSum(
    attente[i] + retard[i]
    for i in vehicules
)

# ---- RESOLUTION DU PROBLEME ----

stats = prob.solve()


# ---- FONCTION QUI PREND EN ENTREE UN ENTIER ET RENVOIE L'EQUIVALENT SOUS LE FORMAT HH:MM ----

def MinutesToHHMM(minutes):
    return f"{int(minutes // 60):02d}h{int(minutes % 60):02d}"


# ---- AFFICHAGE DU RESULTATS ----

print(stats.status_str, stats.objective)
for i in ordre:
    print(i, "TC", MinutesToHHMM(TC[i]), "départ", MinutesToHHMM(depart[i].value()), "arrivée", MinutesToHHMM(arrivee[i].value()),
          "début", MinutesToHHMM(debut_dechargement[i].value()), "attente", attente[i].value(), "retard", retard[i].value())