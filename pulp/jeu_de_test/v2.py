import pulp as pl

# DONNEES (heures en minutes 0 = 00h et 1439 = 23h59)

vehicules = ["V1", "V2", "V3", "V4", "V5",
    "V6", "V7", "V8", "V9", "V10",
    "V11", "V12", "V13", "V14", "V15"]

#  Heure planifié de déchargement
TC= {
    "V1": 480, # 08h00
    "V2": 488, # 08h08
    "V3": 495, # 08h15
    "V4": 503, # 08h23
    "V5": 510, # 08h30
    "V6": 518, # 08h38
    "V7": 525, # 08h45
    "V8": 533, # 08h53
    "V9": 540, # 09h00
    "V10": 548, # 09h08
    "V11": 555, # 09h15
    "V12": 563, # 09h23
    "V13": 570, # 09h30
    "V14": 578, # 09h38
    "V15": 585 # 09h45
}


temps_trajet= {
    "V1": 45,
    "V2": 35,
    "V3": 50,
    "V4": 30,
    "V5": 40,
    "V6": 25,
    "V7": 55,
    "V8": 42,
    "V9": 33,
    "V10": 48,
    "V11": 37,
    "V12": 60,
    "V13": 28,
    "V14": 52,
    "V15": 43
}

DUREE_DECHARGEMENT = 20

M = 1440 # la plus petite valeur non atteignable

prob = pl.LpProblem("Optimisation_multi-critères_v2.0",pl.LpMinimize)

# VARIABLE DE DECISION

arrivee = {i: prob.add_variable(f"arrivee_{i}", 0, M) for i in vehicules}
depart = {i: prob.add_variable(f"depart_{i}", 0, M) for i in vehicules}
debut_dechargement = {i: prob.add_variable(f"debut_{i}", 0, M) for i in vehicules}
attente = {i: prob.add_variable(f"attente_{i}", 0, M) for i in vehicules}
retard = {i: prob.add_variable(f"retard_{i}", 0, M) for i in vehicules}
ordre = sorted(vehicules, key = lambda v: TC[v])

# Contraintes

for i in vehicules:
    prob += (arrivee[i] == depart[i] + temps_trajet[i]) # calcul automatique de l'heure d'arrivée 
    prob += (arrivee[i] >= TC[i] - 30) # interdiction d'arrivée 30 minutes avant l'heure planifiée
    prob += (debut_dechargement[i] >= arrivee[i]) # Pas de dechargement avant l'arrivée
    prob += (debut_dechargement[i] >= TC[i]) # Pas de dechargement avant l'heure planifiée
    prob += (attente[i] == debut_dechargement[i] - arrivee[i]) # calcul du temps d'attente
    prob += (retard[i] == debut_dechargement[i] - TC[i]) # calcul du retard pris dans le planning

for prec,suiv in zip(ordre, ordre[1:]):
    prob+= debut_dechargement[suiv] >= debut_dechargement[prec] + DUREE_DECHARGEMENT

for k in range(2, len(ordre)):
    prob += arrivee[ordre[k]] >= debut_dechargement[ordre[k - 2]]

# Objectifs

prob += pl.lpSum(
    attente[i] + retard[i]
    for i in vehicules
)

# Résolution

stats = prob.solve()

# Affichage du résultat

def MinutesToHHMM(minutes):
    return f"{int(minutes // 60):02d}h{int(minutes % 60):02d}"


print(stats.status_str, stats.objective)
for i in ordre:
    print(i, "TC", MinutesToHHMM(TC[i]), "départ", MinutesToHHMM(depart[i].value()), "arrivée", MinutesToHHMM(arrivee[i].value()),
          "début", MinutesToHHMM(debut_dechargement[i].value()), "attente", attente[i].value(), "retard", retard[i].value())


