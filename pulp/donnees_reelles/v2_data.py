import pulp as pl
import pandas as p
import math
import itertools
from pathlib import Path

# ---- LECTURE DU FICHIER EXCEL ----

RACINE_DU_DEPOT = Path(__file__).resolve().parents[2]   # RACINE DU DEPOT : LE SCRIPT EST DANS pulp/<dossier>/
FICHIER_DE_DONNEES = RACINE_DU_DEPOT / "DATA_V1.xlsx"   # FICHIER DE DONNEES A LA RACINE DU DEPOT

data = p.read_excel(FICHIER_DE_DONNEES, sheet_name="Feuille 1", header=2, usecols="A,C,D,G", engine="openpyxl")

data.columns = ["vehicule", "hrdv", "attente_aller", "distance_km"]

data = data.set_index("vehicule")

# ---- PARAMETRES MIS EN PLACE ----


VITESSE_KMH = 50   # ON POSE LA VITESSE MOYENNE DES VEHICULES A 50 KM/H
DUREE_DECHARGEMENT = 20   # ON POSE UNE DUREE GLOBALE DE DECHARGEMENT A 20 MINUTES
AVANCE_MAX = 10   # ON POSE UNE AVANCE MAXIMAL SUR LE PLANNING
RETARD_MAX = 20   # ON POSE UN RETARD MAXIMUM EGALEMENT
OUVERTURE_ENTREPOT = 420   # ON POSE UNE HEURE D'OUVERTURE DE L'ENTREPOT  (7H * 60 = 420 MINUTES)
FERMETURE_ENTREPOT = 1200   # ON POSE UNE HEURE DE FERMETURE DE L'ENTREPOT  (20H * 60 = 1200 MINUTES)
MAX_EN_ATTENTE = 2   # UNIQUEMENT 2 VEHICULES PEUVENT ATTENDRE SIMULTANEMENT
RETARD_REPRO = 150   # LE DECHARGEMENT D'UN VEHICULE PEUT COMMENCER AU MAXIMUM 150 MINUTES APRES SON HEURE D'ARRIVEE
M = 1800   # PLUS PETITE VALEUR NON-ATTEIGNABLE

# ---- CHOIX DU JOUR SUR LEQUEL ON TRAVAIL  ----
# ---- Les données utilisées présentes des rendez vous sur deux jours différents donc sur cette version j'ai
#      décidé de travailler uniquement sur un seul jour ----


JOUR = p.Timestamp("2026-05-26")   # ON INDIQUE LE JOUR QUE NOUS VOULONS
data = data[data["hrdv"].dt.normalize() == JOUR]   # ON PREND EN COMPTE UNIQUEMENT LES VEHICULES QUI DECHARGENT LE JOUR INDIQUES CI-DESSUS 

# ---- CONVERSION EN MINUTES DEPUIS MINUIT ----


data["rdv"] = ((data["hrdv"] - JOUR).dt.total_seconds() // 60).astype(int)     # ON PASSE L'HEURE DE RENDEZ-VOUS EN MINUTES DEPUIS MINUIT 
data["trajet"] = (data["distance_km"] / VITESSE_KMH * 60).apply(math.ceil).astype(int)     # ON CALCULE LE TEMPS DE TRAJET EN MINUTES DEPUIS LA FORMULE VITTESSE = DISTANCE / TEMPS

# ---- DONNEES POUR LE MODELE ----


vehicules = list(data.index)   # LISTE CONTENANT LES VEHICULES
TC = data["rdv"].to_dict()   # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR HEURE DE RENDEZ-VOUS
temps_trajet = data["trajet"].to_dict()   # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR TRAJET
attente_aller = data["attente_aller"].to_dict()   # LISTE D'ASSOCIATION DES VEHICULES ET DE LEUR ATTENTE AVANT DE PARTIR DE L'ENTREPOT DE CHARGEMENT

# ---- DECLARATION DE NOTRE PROBLEME A OPTIMISER ----


prob = pl.LpProblem("Optiimisation_multi-critères_sur_données_concrètes_v2.0", pl.LpMinimize)

# ---- MISE EN PLACE DE NOS VARIABLES DE DECISIONS ----


arrivee = {i: prob.add_variable(f"arrivee_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT L'HEURE D'ARRIVEE POUR CHAQUE VEHICULES
depart = {i: prob.add_variable(f"depart_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT L'HEURE DE DEPART POUR CHAQUE VEHICULES
debut_dechargement = {i: prob.add_variable(f"debut_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT L'HEURE DE DEBUT DE DECHARGEMENT POUR CHAQUE VEHICULES
attente = {i: prob.add_variable(f"attente_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT LE TEMPS D'ATTENTE POUR CHAQUE VEHICULES
retard = {i: prob.add_variable(f"retard_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT LE TEMPS DE RETARD PAR RAPPORT AU PLANNING POUR CHAQUE VEHICULES
avance = {i: prob.add_variable(f"avance_{i}", 0, M) for i in vehicules}   # VARIABLE REPRESENTANT LE TEMPS D'AVANCE PAR RAPPORT AU PLANNING POUR CHAQUE VEHICULES
repro = {i: prob.add_variable(f"repro_{i}",cat=pl.LpBinary) for i in vehicules}   # VARIABLE BINAIRE REPRESENTANT SI LE RENDEZ EST REPROGRAMME PAR LE SOLVEUR (1 = REPROGRAMME)
ordre = sorted(vehicules, key = lambda v: TC[v])   # VARIABLE REPRESENTANT L'ORDRE DE PASSAGE DES VEHICULES

# ---- MISE EN PLACE DE NOS CONTRAINTES ----


for i in vehicules:
    prob += (arrivee[i] == depart[i] + temps_trajet[i] + attente_aller[i])   # CALCUL DE L'ARRIVEE DES VEHICULES 
    prob += (arrivee[i] >= TC[i] - AVANCE_MAX)   # INTERDICTION D'ARRIVEE PLUS DE AVANCE_MAX MINUTES A L'AVANCE
    prob += (debut_dechargement[i] >= arrivee[i])   # PAS DE DECHARGEMENT AVANT L'ARRIVEE DE NOTRE VEHICULE
    prob += (attente[i] == debut_dechargement[i] - arrivee[i])   # CALCUL DU TEMPS D'ATTENTE
    prob += (arrivee[i] >= OUVERTURE_ENTREPOT)   # AUCUNE ARRIVEE AVANT L'OUVERTURE DE L'ENTREPOT
    prob += (arrivee[i] <= FERMETURE_ENTREPOT)   # AUCUNE ARRIVEE APRES LA FERMETURE DE L'ENTREPOT
    prob += (debut_dechargement[i] - TC[i] == retard[i] - avance[i])   # ECART SELON LE PLANNING SI NEGATIF ALORS AVANCE > 0 ET SI POSITIF RETARD > 0
    prob += (retard[i] <= RETARD_MAX + (RETARD_REPRO - RETARD_MAX) * repro[i])   # MISE EN PLACE D'UN RETARD MAXIMUM DEPASSABLE UNIQUEMENT SI UNE REPROGRAMMATION A ETE DECIDE
    prob += (arrivee[i] >=  TC[i] - AVANCE_MAX * (1 - repro[i]))   # SI REPROGRAMME ALORS ARRIVE + HEURE_PLANIFIE
    prob += (arrivee[i] <= TC[i] + M * (1 - repro[i]))   # COMPLETE CELUI AU DESSUS
    prob += (avance[i] <= AVANCE_MAX * (1- repro[i]))   # UN RENDEZ-VOUS EST UNIQUEMENT REPORTE JAMAIS AVANCE

# ---- CONTRAINTE UN VEHICULE DECHARGE A LA FOIS ----


BORNE_INFERIEUR = {i : TC[i] - AVANCE_MAX for i in vehicules}   # MISE EN PLACE D'UNE ITERVALLE
BORNE_SUPERIEUR = {i : TC[i] + RETARD_REPRO for i in vehicules}

for a, b in itertools.combinations(vehicules, 2):   # MISE EN PLACE DE COUPLE DE VEHICULES A ET B PROCHE DANS LA JOURNEE
    if BORNE_SUPERIEUR[a] + DUREE_DECHARGEMENT <= BORNE_INFERIEUR[b] or BORNE_SUPERIEUR[b] + DUREE_DECHARGEMENT <= BORNE_INFERIEUR[a]: 
        continue
    y = prob.add_variable(f"y_{a}_{b}", cat=pl.LpBinary)   # Y = 1 SI A PASSE AVANT B
    M_ab =BORNE_SUPERIEUR[a] + DUREE_DECHARGEMENT - BORNE_INFERIEUR[b]   # MISE EN PLACE DE BIG-M POUR DESACTIVER DES CONSTANTES
    M_ba =BORNE_SUPERIEUR[b] + DUREE_DECHARGEMENT - BORNE_INFERIEUR[a]   # MEME CHOSE QUE AU DESSUS
    prob += debut_dechargement[a] + DUREE_DECHARGEMENT <= debut_dechargement[b] + M_ab * (1 - y)   # VEHICULE B ATTEND QUE A DECHARGE SI Y = 1 SINON LA CONTRAINTE EST TOUJOURS VRAIE DONC NE BLOQUE RIEN
    prob += debut_dechargement[b] + DUREE_DECHARGEMENT <= debut_dechargement[a] + M_ba * y   # VEHICULE A ATTEND QUE B DECHARGE SI Y = 0 SINON LA CONTRAINTE EST TOUJOURS VRAIE DONC NE BLOQUE RIEN

# ---- CONTRAINTE AU PLUS MAX_ATTENTE VEHICULES EN ATTENTE ----


ECART_ARRIVEE = 1   # MISE EN PLACE D'UN ECART D'ARRIVEE MINIMUM ENTRE DEUX VEHICULES
ARRIVEE_MIN = {i : max(OUVERTURE_ENTREPOT, TC[i] - AVANCE_MAX) for i in vehicules}   # ARRIVEE AU PLUS TOT DES VEHICULES 
ARRIVEE_MAX = {i : min(FERMETURE_ENTREPOT, TC[i] + RETARD_REPRO) for i in vehicules}   # ARRIVEE AU PLUS TARD DES VEHICULES
DECHARGEMENT_MAX = {i : TC[i] + RETARD_REPRO for i in vehicules}   # DECHARGEMENT AU PLUS TARD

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

prob += pl.lpSum(
    attente[i] + POIDS_ECART * (retard[i] + avance[i])
    for i in vehicules
)

# ---- RESOLUTION DU PROBLEME ----


stats = prob.solve(pl.COIN_CMD(msg=False, timeLimit=120))


# ---- FONCTION QUI PREND EN ENTREE UN ENTIER ET RENVOIE L'EQUIVALENT SOUS LE FORMAT HH:MM ----


def MinutesToHHMM(minutes):
    return f"{int(minutes // 60):02d}h{int(minutes % 60):02d}"


# ---- AFFICHAGE DES RESULTATS ----


print(stats.status_str, "| attente globale :", round(sum(attente[i].value() for i in vehicules)), "min", "| retard sur le planning :", round(sum(retard[i].value() for i in vehicules)), "min", "| avance sur le planning :", round(sum(avance[i].value() for i in vehicules)), "min")
for i in sorted(vehicules, key=lambda v: debut_dechargement[v].value()):
    print(i, "TC", MinutesToHHMM(TC[i]), "départ", MinutesToHHMM(depart[i].value()), "arrivée", MinutesToHHMM(arrivee[i].value()),
          "début du dechargement", MinutesToHHMM(debut_dechargement[i].value()), "attente", round(attente[i].value()), "avance", round(avance[i].value()), "retard", round(retard[i].value()))
max_attente = max(
    sum(1 for i in vehicules if arrivee[i].value() <= arrivee[j].value() < debut_dechargement[i].value() - 1e-6)
    for j in vehicules)
print("Max de véhicules en attente en même temps :", max_attente, "(limite", MAX_EN_ATTENTE, ")")