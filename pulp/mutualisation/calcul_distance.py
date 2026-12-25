import requests
import pandas as p
import math as m
from pathlib import Path

# ---- PARAMETRES ----

RACINE_DU_DEPOT = Path(__file__).resolve().parents[2]   # RACINE DU DEPOT : LE SCRIPT EST DANS pulp/<dossier>/
FICHIER_DES_DONNEES = RACINE_DU_DEPOT / "DATA_V1.xlsx"   # FICHIER DE DONNEES A LA RACINE DU DEPOT
FEUILLE_DE_DONNEES = "Feuille 1"
COEFFICIENT_DE_DETOUR = 1.3
R = 6371   # RAYON DE LA TERRE 
JOUR = p.Timestamp("2026-05-26")   # ON INDIQUE LE JOUR QUE NOUS VOULONS

# ---- RECUPERATION DES DONNEES ---- 

data = p.read_excel(FICHIER_DES_DONNEES, sheet_name=FEUILLE_DE_DONNEES, header=2, usecols="A,B,C,G", engine="openpyxl")

data.columns = ["vehicule", "adresse","hrdv","distance_entrepot"]

data = data.set_index("vehicule")

data = data[data["hrdv"].dt.normalize() == JOUR]   

data["rdv"] = ((data["hrdv"] - JOUR).dt.total_seconds() // 60).astype(int) 

adresse = data["adresse"]

vehicules = list(data.index)

distanceToEntrepot = data["distance_entrepot"]

url = 'https://geo.api.gouv.fr/communes'

# ---- ETABLISSEMENT DU DICTIONNAIRE DES VILLES / COORDONNEES ----

coords = {}
for i in vehicules:
    if adresse[i] not in coords:
        params = {
            'nom' : adresse[i],
            'fields' : 'nom,centre',
            'boost' : 'population',
            'limit' : '1'
        }

        reponse = requests.get(url,params=params)

        if reponse.status_code == 200 :
            resultats = reponse.json()
            if resultats == []:
                print('Error with adresse = ' + adresse[i])
            else : 
                commune = resultats[0]
                lon,lat = commune['centre']['coordinates']
                coords[commune['nom']] = lat,lon
        else : 
            print ('Error with adresse = ' + adresse[i])

# ---- MISE EN PLACE DE LA MATRICE DES DISTANCES INTER-VILLES ----

def distanceGpsHiversine (a, b):
    """
    Calcule la distance en km à vol d'oiseau entre deux couples de coordonnées gps grâce à la formule d'Hiversine

    Args:
        a : Coordonnées gps du point a
        b : Coordonnées gps du point b
    
    Returns :
        La distance entre les deux coordonnées Gps
    """
    lat1 = a[0] * m.pi / 180   # PASSAGE DES COORDONNEES EN RADIANS
    lat2 = b[0] * m.pi / 180
    lon1 = a[1] * m.pi / 180
    lon2 = b[1] * m.pi / 180
    result = m.sin((lat2 - lat1) / 2)**2 + m.cos(lat2) * m.cos(lat1) * (m.sin((lon2 - lon1) / 2)**2)
    distance = 2 * R * m.asin(m.sqrt(result)) 
    return distance

"""
    Jeu de test pour la fonction distanceGpsHiversine
 print (distanceGpsHiversine(coords['Vénissieux'],coords['Vénissieux'])) # -> 0.0
 print (distanceGpsHiversine(coords['Vénissieux'],coords['Feyzin'])) # -> environ 3.5km
 print (distanceGpsHiversine(coords['Feyzin'],coords['Vénissieux'])) # = celui d'avant
 print (distanceGpsHiversine(coords['Heyrieux'],coords['Vénissieux'])) # ->
"""

D = p.DataFrame(0.0,index=vehicules,columns=vehicules)

for i in vehicules : 
    for j in vehicules : 
        a = coords[adresse[i]]
        b = coords[adresse[j]]
        if i != j: 
            borneBasse = abs(distanceToEntrepot[i] - distanceToEntrepot[j])
            borneHaute = distanceToEntrepot[i] + distanceToEntrepot[j]
            distance = distanceGpsHiversine(a,b) * COEFFICIENT_DE_DETOUR
            if distance < borneBasse : 
                distance = borneBasse
            if distance > borneHaute : 
                distance = borneHaute
            D.loc[i,j] = distance
        else :
            D.loc[i,j] = 0.0

with p.ExcelWriter(FICHIER_DES_DONNEES, engine="openpyxl", mode="a",if_sheet_exists="replace") as ecrivain :
    D.to_excel(ecrivain, sheet_name="distance_inter_points")