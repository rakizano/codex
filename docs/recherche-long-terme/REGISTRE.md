# Registre des expériences

Toutes les idées testées, y compris les échecs. Règles et chiffres complets : `PROTOCOLE.md` et `resultats/`.
Plus on essaie d'idées, plus l'une d'elles paraîtra bonne par hasard : chaque réussite doit être confirmée sur des jetons à venir.

| N° | Idée | Résultat | Raison de l'échec ou leçon | Suite donnée |
|---|---|---|---|---|
| 1 | Trois stratégies classiques | Échec | Aucun avantage à l'examen | Autres familles d'idées |
| 2 | Portage neutre comptant/perpétuel | Échec, +0,9 %/an | Rendement trop faible | H4 |
| 3 | Trier tous les jetons sortis de Pump.fun | Échec, +3,3 % (hasard possible) | Trop peu d'achats pour conclure | H5 |
| 4 | Perpétuels neutres au marché | Réussi, puis échec sur KuCoin | N'a pas résisté à une autre source | Abandon |
| 5 | H3 sur un autre mois | Échec de peu | Dépend de 5 jetons | Abandon : le tri perd avec les données gratuites |
| 6, 6b, 6c | Acheter le rebond après une chute | Échec | Perd même sans frais | Trois versions, abandon |
| 7, 8 | Mentions sociales, canaux d'alertes | Échec | Trop peu de mentions avant l'audit | Mesure conservée dans le bot |
| 9 | Qui est derrière le jeton | Échec, +1,3 % puis −5,3 % sans les 5 meilleurs | Dépend de 5 jetons | H10 |
| 10 | Alarme gros porteurs | **En cours** | – | Verdict à 100 jetons |
| 11 | Quatre façons de vendre | **En cours** | – | Verdict à 100 jetons |
| 12 | Deuxième chance sur nouveau sommet | Échec, −13,9 % | On achète après la hausse | H17 |
| 13 | Score de hausse à l'audit | Échec, −6,3 % | L'état à l'audit ne suffit pas | H17 |
| 14 | Base et BNB | **En cours** | – | Verdict à 100 jetons par blockchain |
| 15 | Météo quotidienne | Éteinte ; aucun lien sur le passé | Voir 16 et 18 | H16 |
| 16 | Météo dynamique : 5 horizons, 8 mesures | Échec, P corrigé 95 % | Presque aucun mouvement commun entre jetons | Abandon de la météo comme signal |
| 17 | Apprendre le bon moment (activité toutes les 5 min) | **Pas jugeable** : 27 jetons sur 200 | Collecte trop récente (27/12) | Calcul unique à 300 jetons |
| 18 | Rattraper les jetons rejetés sans données | Échec, −12,1 % | Ces jetons doublent deux fois moins | Prototype retiré, suivi simple des rejets |
| 20 | Le phénomène culturel avant le jeton (Bluesky, 604 jetons) | Échec, −5,8 % (−26,4 % sans les 5 meilleurs) | Rare, noyé dans 700 sujets par jour, et ne dit pas quel jeton du thème gagnera | Même calcul sur 30 nouveaux cas |
| 21 | Prix de vente atteignable, retard de vente, jetons écartés par copy.top | Diagnostic : aucune de ces causes n'explique les pertes | Le bot vend déjà au devis Jupiter ; un retard de 60 s ne change pas la moyenne ; les écartés de copy.top perdent 11,7 % | Pas de collecte par transaction, pas de filtre levé |
| 21 bis | Écart de 66 % et délais jeton par jeton | Expliqué : effondrement en moins d'une minute, prix affiché en retard | Délai médian sans effet, mais pire cas -74 points dès 15 s ; 24 jetons, pas de conclusion | Journal des devis (`src/devis.py`), mesure seule, règles gelées |

## Outils d'apprentissage étudiés

- **River** : retenu pour H17, car il apprend jeton après jeton. Testé hors du bot ; pas de dépendance ajoutée au bot tant qu'il ne prouve rien.
- **Optuna** : écarté pour l'instant. Il essaie des centaines de réglages ; avec si peu de jetons, il trouverait surtout des coups de chance.
- **MLflow** : écarté. Il demande un serveur ; ce registre et l'historique Git gardent déjà versions, réglages et résultats, et permettent de revenir en arrière.
- **Serveur MCP local** : écarté. La base est sur GitHub et se lit déjà à la demande ; il n'apporterait aucune donnée de plus.
