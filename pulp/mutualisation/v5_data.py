import pulp as pl
import pandas as p
import math
import itertools
from pathlib import Path


RACINE_DU_DEPOT = Path(__file__).resolve().parents[2]   # RACINE DU DEPOT : LE SCRIPT EST DANS pulp/<dossier>/
FICHIER_DE_DONNEES = RACINE_DU_DEPOT / "planning.xlsx"   # FICHIER PRODUIT PAR mutualisation.py A LA RACINE DU DEPOT
FEUILLE_DE_DONNEES = "Sheet1" 

# ---- LECTURE DU FICHIER EXCEL ----

data = p.read_excel(FICHIER_DE_DONNEES, sheet_name=FEUILLE_DE_DONNEES, header=0, usecols="A,B,C,D,E,F,G,H", engine="openpyxl")

data.columns = ["planning","depart","second","nb_points","distance_km", "attente_aller", "hrdv1", "hrdv2"]

data = data.set_index("planning")

# ---- PARAMETRES MIS EN PLACE ----

VITESSE_KMH = 50   # ON POSE LA VITESSE MOYENNE DES VEHICULES A 50 KM/H
DUREE_DECHARGEMENT = 20   # ON POSE UNE DUREE GLOBALE DE DECHARGEMENT A 20 MINUTES
AVANCE_MAX = 30   # ON POSE UNE AVANCE MAXIMAL SUR LE PLANNING
RETARD_MAX = 20   # ON POSE UN RETARD MAXIMUM EGALEMENT
OUVERTURE_ENTREPOT = 480   # ON POSE UNE HEURE D'OUVERTURE DE L'ENTREPOT  (7H * 60 = 420 MINUTES)
FERMETURE_ENTREPOT = 1200   # ON POSE UNE HEURE DE FERMETURE DE L'ENTREPOT  (20H * 60 = 1200 MINUTES)
MAX_EN_ATTENTE = 2   # UNIQUEMENT 2 VEHICULES PEUVENT ATTENDRE SIMULTANEMENT
RETARD_REPRO = 500   # LE DECHARGEMENT D'UN VEHICULE PEUT COMMENCER AU MAXIMUM 150 MINUTES APRES SON HEURE D'ARRIVEE
M = 1800   # PLUS PETITE VALEUR NON-ATTEIGNABLE
DEPART_CONDUCTEUR = 480   # ON POSE UNE VARIABLE QUI DEFINT LE DEBUT DES DEPART DES CONDUCTEURS 

# ---- DONNEES POUR LE MODELE ----

data["trajet"] = (data["distance_km"] / VITESSE_KMH * 60).apply(math.ceil).astype(int)     # ON CALCULE LE TEMPS DE TRAJET EN MINUTES DEPUIS LA FORMULE VITTESSE = DISTANCE / TEMPS

vehicules = list(data.index)   # LISTE CONTENANT LES VEHICULES

nb_points = data["nb_points"].to_dict()   # LISTE D'ASSOCIATION DES VEHICULES ET DU NOMBRE DE POINTS

temps_trajet = data["trajet"].to_dict()   # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR TRAJET

attente_aller = data["attente_aller"].to_dict()   # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR ATTENTE AVANT DE PARTIR DE L'ENTREPOT DE CHARGEMENT

# MISE EN PLACE DES HEURES DE RENDEZ VOUS SELON LA TOURNNEE ET DU TEMPS DE DECHARGEMENT

TC_min = {}
TC_max = {}
duree_dechargement = {}
points = {}

for v in vehicules:
    dep= data["depart"].loc[v]
    h1 = int(data["hrdv1"].loc[v])
    points[dep] = (v, h1)
    if nb_points[v] == 1:
        TC_min[v] = h1
        TC_max[v] = h1
    else :
        h2 = int(data["hrdv2"].loc[v])
        second = data["second"].loc[v]
        points[second] = (v,h2)
        TC_min[v] = min(h1,h2)
        TC_max[v] = max(h1,h2)
    duree_dechargement[v] = DUREE_DECHARGEMENT * nb_points[v]

# ---- DECLARATION DE NOTRE PROBLEME A OPTIMISER ----

prob = pl.LpProblem("Optiimisation_multi-critères_sur_données_concrètes_v2.0", pl.LpMinimize)

# ---- MISE EN PLACE DE NOS VARIABLES DE DECISIONS ----

arrivee = {i: prob.add_variable(f"arrivee_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT L'HEURE D'ARRIVEE POUR CHAQUE VEHICULES
depart = {i: prob.add_variable(f"depart_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT L'HEURE DE DEPART POUR CHAQUE VEHICULES
debut_dechargement = {i: prob.add_variable(f"debut_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT L'HEURE DE DEBUT DE DECHARGEMENT POUR CHAQUE VEHICULES
attente = {i: prob.add_variable(f"attente_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT LE TEMPS D'ATTENTE POUR CHAQUE VEHICULES
retard = {i: prob.add_variable(f"retard_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT LE TEMPS DE RETARD PAR RAPPORT A TC_max POUR CHAQUE VEHICULES
repro = {i: prob.add_variable(f"repro_{i}",cat=pl.LpBinary) for i in vehicules}   # VARIABLE BINAIRE REPRESENTANT SI LE RENDEZ EST REPROGRAMME PAR LE SOLVEUR (1 = REPROGRAMME)
ordre = sorted(vehicules, key = lambda v: TC_max[v])   # VARIABLE REPRESENTANT L'ORDRE DE PASSAGE DES VEHICULES
ARRIVEE_REPRO = {i: max(TC_max[i], DEPART_CONDUCTEUR + temps_trajet[i] + attente_aller[i]) for i in vehicules}
retard_point = {i : prob.add_variable(f"retardPoint_{i}", 0, M) for i in points}   # VARIABLE REPRESENTANT LE RETARD PAR RAPPORT A CHAQUE POINTS

# ---- MISE EN PLACE DE NOS CONTRAINTES ----

for i in vehicules:
    prob += (arrivee[i] == depart[i] + temps_trajet[i] + attente_aller[i])   # CALCUL DE L'ARRIVEE DES VEHICULES 
    prob += (arrivee[i] >= TC_min[i] - AVANCE_MAX)   # INTERDICTION D'ARRIVEE PLUS DE AVANCE_MAX MINUTES A L'AVANCE
    prob += (debut_dechargement[i] >= arrivee[i])   # PAS DE DECHARGEMENT AVANT L'ARRIVEE DE NOTRE VEHICULE
    prob += (attente[i] == debut_dechargement[i] - arrivee[i])   # CALCUL DU TEMPS D'ATTENTE
    prob += (arrivee[i] >= OUVERTURE_ENTREPOT)   # AUCUNE ARRIVEE AVANT L'OUVERTURE DE L'ENTREPOT
    prob += (arrivee[i] <= FERMETURE_ENTREPOT)   # AUCUNE ARRIVEE APRES LA FERMETURE DE L'ENTREPOT
    prob += (debut_dechargement[i] - TC_max[i] == retard[i])   # ECART SELON LE PLANNING
    prob += (retard[i] <= RETARD_MAX + (RETARD_REPRO - RETARD_MAX) * repro[i])   # MISE EN PLACE D'UN RETARD MAXIMUM DEPASSABLE UNIQUEMENT SI UNE REPROGRAMMATION A ETE DECIDE
    prob += (arrivee[i] >= TC_min[i] - AVANCE_MAX + (ARRIVEE_REPRO[i] - TC_min[i] + AVANCE_MAX) * repro[i])   # SI REPROGRAMME ALORS ARRIVEE >= ARRIVEE_REPRO
    prob += (arrivee[i] <= ARRIVEE_REPRO[i] + M * (1 - repro[i]))   # SI REPROGRAMME ALORS ARRIVEE <= ARRIVEE_REPRO
    prob += (depart[i] >= DEPART_CONDUCTEUR)   # MISE EN PLACE DE LA CONTRAINTE DE DEPART DES CONDUCTEURS
    
# ---- RETARD DE CHAQUE POINT PAR RAPPORT A SON PROPRE RENDEZ-VOUS ----

for pt, (t, h) in points.items():
    prob += (retard_point[pt] == debut_dechargement[t] - h)   # RETARD DU POINT = DEBUT DU DECHARGEMENT DE SA TOURNEE - SON HRDV

# ---- CONTRAINTE UN VEHICULE DECHARGE A LA FOIS ----

BORNE_INFERIEUR = {i : TC_max[i] for i in vehicules}   # MISE EN PLACE D'UNE ITERVALLE
BORNE_SUPERIEUR = {i : TC_max[i] + RETARD_REPRO for i in vehicules}

for a, b in itertools.combinations(vehicules, 2):   # MISE EN PLACE DE COUPLE DE VEHICULES A ET B PROCHE DANS LA JOURNEE
    if BORNE_SUPERIEUR[a] + duree_dechargement[a] <= BORNE_INFERIEUR[b] or BORNE_SUPERIEUR[b] + duree_dechargement[b] <= BORNE_INFERIEUR[a]: 
        continue
    y = prob.add_variable(f"y_{a}_{b}", cat=pl.LpBinary)   # Y = 1 SI A PASSE AVANT B
    M_ab =BORNE_SUPERIEUR[a] + duree_dechargement[a] - BORNE_INFERIEUR[b]   # MISE EN PLACE DE BIG-M POUR DESACTIVER DES CONSTANTES
    M_ba =BORNE_SUPERIEUR[b] + duree_dechargement[b] - BORNE_INFERIEUR[a]   # MEME CHOSE QUE AU DESSUS
    prob += debut_dechargement[a] + duree_dechargement[a] <= debut_dechargement[b] + M_ab * (1 - y)   # VEHICULE B ATTEND QUE A DECHARGE SI Y = 1 SINON LA CONTRAINTE EST TOUJOURS VRAIE DONC NE BLOQUE RIEN
    prob += debut_dechargement[b] + duree_dechargement[b] <= debut_dechargement[a] + M_ba * y   # VEHICULE A ATTEND QUE B DECHARGE SI Y = 0 SINON LA CONTRAINTE EST TOUJOURS VRAIE DONC NE BLOQUE RIEN

# ---- CONTRAINTE AU PLUS MAX_ATTENTE VEHICULES EN ATTENTE ----

ECART_ARRIVEE = 1   # MISE EN PLACE D'UN ECART D'ARRIVEE MINIMUM ENTRE DEUX VEHICULES
ARRIVEE_MIN = {i : max(OUVERTURE_ENTREPOT, TC_min[i] - AVANCE_MAX) for i in vehicules}   # ARRIVEE AU PLUS TOT DES VEHICULES 
ARRIVEE_MAX = {i : min(FERMETURE_ENTREPOT, TC_max[i] + RETARD_REPRO) for i in vehicules}   # ARRIVEE AU PLUS TARD DES VEHICULES
DECHARGEMENT_MAX = {i : TC_max[i] + RETARD_REPRO for i in vehicules}   # DECHARGEMENT AU PLUS TARD

z = {i : prob.add_variable(f"z_{i}", cat=pl.LpBinary) for i in vehicules}   # MISE EN PLACE D'UNE VARIABLE BINAIRE Z

for i in vehicules:
    prob += attente[i] >= z[i]   # SI IL Y A UNE ATTENTE ALORS Z EST VRAIE
    prob += attente[i] <= M * z[i]   # SI Z EST FAUX ALORS LE VEHICULE N'A PAS D'ATTENTE 
for j in vehicules:
    en_attente = [z[j]]   # MISE EN PLACE D'UNE LISTE DES VEHICULES EN ATTENTE A CET INSTANT
    for i in vehicules:
        if i == j:   # ON PASSE EN REVUE TOUT LES VEHICULES HORMIS J
            continue
        if ARRIVEE_MIN[i] > ARRIVEE_MAX[j] or DECHARGEMENT_MAX[i] <= ARRIVEE_MIN[j]:   # ON FILTRE LES VEHICULES I QUI NE PEUVENT PAS ETRE EN ATTENTE EN MEME TEMPS QUE J
            continue
        a = prob.add_variable(f"a{i}_{j}",cat=pl.LpBinary)   # VARIABLE BINAIRE QUI VAUT 1 SI I EST DEJA ARRIVE
        b = prob.add_variable(f"b{i}_{j}",cat=pl.LpBinary)   # VARIABLE BINAIRE QUI VAUT 1 SI I N'A PAS ENCORE DECHARGE
        w = prob.add_variable(f"w{i}_{j}",cat=pl.LpBinary)   # VARIABLE BINAIRE QUI VAUT 1 SI I ATTEND A CET INSTANT
        prob += arrivee[i] - arrivee[j] >= ECART_ARRIVEE - M * a   # SI A = 0 I ARRIVE STRICTEMENT APRES J SINON LA CONTRAINTE NE BLOQUE RIEN (BIG M)
        prob += debut_dechargement[i] - arrivee[j] <= M * b   # SI B = 0 ALORS I A COMMENCE A DECHARGER SINON NE BLOQUE RIEN
        prob += w >= a + b - 1   # SI A ET B = 1 ALORS W = 1 ET DONC I EST EN ATTENTE
        en_attente.append(w)   # ON AJOUTE W A LA LISTE DES VEHICULES EN ATTENTE
    prob += pl.lpSum(en_attente) <= MAX_EN_ATTENTE   # A L'ARRIVEE DE J AU PLUS DEUX VEHICULES SONT EN ATTENTE J COMPRIS

# ---- OBJECTIFS A ATTEINDRE ----

POIDS_ECART = 0.01

prob += pl.lpSum(attente[i] for i in vehicules) + POIDS_ECART * pl.lpSum(retard_point[pt] for pt in points)

# ---- RESOLUTION DU PROBLEME ----

stats = prob.solve(pl.COIN_CMD(msg=False, timeLimit=120))

# ---- FONCTION QUI PREND EN ENTREE UN ENTIER ET RENVOIE L'EQUIVALENT SOUS LE FORMAT HH:MM ----

def MinutesToHHMM(minutes):
    return f"{int(minutes // 60):02d}h{int(minutes % 60):02d}"

# ---- AFFICHAGE DES RESULTATS ----

print(stats.status_str, "| attente globale :", round(sum(attente[i].value() for i in vehicules)), "min", "| retard sur le planning :", round(sum(retard_point[pt].value() for pt in points)), "min")
for i in sorted(vehicules, key=lambda v: debut_dechargement[v].value()):
    print(i, "TC", MinutesToHHMM(TC_min[i]), MinutesToHHMM(TC_max[i]), "départ", MinutesToHHMM(depart[i].value()), "arrivée", MinutesToHHMM(arrivee[i].value()),
          "début du dechargement", MinutesToHHMM(debut_dechargement[i].value()), "attente", round(attente[i].value()), "retard", round(retard[i].value()), "repro", round(repro[i].value()))
max_attente = max(
    sum(1 for i in vehicules if arrivee[i].value() <= arrivee[j].value() < debut_dechargement[i].value() - 1e-6)
    for j in vehicules)
print("Max de véhicules en attente en même temps :", max_attente, "(limite", MAX_EN_ATTENTE, ")")