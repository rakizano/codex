Fixé avant toute lecture des résultats (27/12/2026).
Données : toutes les paires USDT Binance, bougies 1 j, paires retirées comprises. Achat seul, sans levier, gains réinvestis.
Signal à la clôture J, exécution à l'ouverture J+1. Coût par côté : 0,10 % frais + 0,15 % glissement (0,30 % memecoins) ; stress = double.
Paire retirée : sortie avec 10 % de perte supplémentaire.
Périodes : CONSTRUCTION 2018-2022, VALIDATION 2023-01 -> 2024-06, EXAMEN 2024-07 -> 2026-11 (ouvert UNE fois).
Univers : BTCETH ; TOP20 (volume 30 j connu à la date, hors stables) ; MEMES (liste, dès leur cotation).
Signaux : DONCH (moyenne de canaux 10/20/50/100 j, sortie au milieu), SMA50, XS (5 plus fortes hausses 28 j, hebdo, si BTC > SMA100).
Taille : volatilité visée 30 %/an au total, exposition <= 100 %, <= 25 % par jeton (50 % BTCETH).
Choix : meilleur minimum(Sharpe construction, Sharpe validation). Réussite à l'examen : gain annuel net > 0, Sharpe > 0,5, positif avec coûts doublés,
positif sans son meilleur mois, et meilleur Sharpe que garder du BTC.
Décision avant ouverture de l'examen : PRINCIPALE = BTCETH/DONCH (min Sharpe 1,18).
Secondaires, rapportées quoi qu'il arrive : MEMES/XS (1,13) ; MELANGE = moitié-moitié des deux.

RESULTAT 1 : EXAMEN ECHOUE pour les trois (voir examen.txt). Aucune retouche de ces stratégies sur cette période.

HYPOTHESE 2 (fixée avant de télécharger les taux) : portage neutre = achat comptant + vente du perpétuel, même montant ; gain = financement + écart de prix.
Capital : 75 % en positions, 25 % en marge, sans intérêt sur le reste. Coût par côté : comptant 0,10 % + glissement, perpétuel 0,05 % + glissement
(glissement 0,05 % BTC/ETH, 0,15 % autres, 0,30 % memecoins), sur les deux jambes ; rééquilibrage quotidien facturé à moitié ; stress = double.
Univers : BTCETH ; TOP20 (volume comptant 30 j) ; MEMES. Entrée si financement annualisé moyen sur L jours > 10 %, sortie si < 3 %, L = 7 ou 30, contrôle hebdo.
Poids égal, <= 25 % du capital par jeton (37,5 % BTCETH). CONSTRUCTION 2020-2022, VALIDATION 2023-01 -> 2024-06, EXAMEN 2024-07 -> 2026-11.
Choix : meilleur minimum(gain annuel construction, validation). Réussite : gain annuel net > 4 % (mieux qu'un placement sans risque), positif avec coûts doublés,
positif sans son meilleur mois, plus forte baisse < 10 %.

HYPOTHESE 3 (fixée avant lecture des trajectoires) : élargir à TOUS les jetons sortis de Pump.fun (1 sept. -> 8 oct. 2026) et apprendre à les trier.
Décision à m = 5, 15, 30 ou 60 min après la sortie ; seulement des informations des minutes < m ; achat au prix moyen de la minute m+1.
Coût par côté : 1,25 % de frais PumpSwap + 1 % de glissement ; stress : 4 % par côté. Vente au prix moyen de la minute SUIVANT le déclenchement.
Sorties : stop -25 % ; objectif aucun ou +100 % ; durée 30 ou 120 min. Modèle : arbres boostés (une seule configuration), prédit le résultat net borné à [-100 ; +200] %.
On achète les 1 % ou 5 % mieux notés (seuil fixé sur la validation). Découpe temporelle 50 / 20 / 30 %, purge 4 h.
Choix : meilleure moyenne nette en validation avec >= 60 achats. Réussite à l'examen : moyenne nette > 0 avec IC 95 % (rééchantillonnage par jour) > 0,
positive au stress et positive sans ses 5 meilleurs achats.
Décision avant examen H2 : BTCETH/30.

RESULTAT 2 : EXAMEN ECHOUE (H2 BTCETH/30 : +0,9 %/an, seuil 4 % ; voir ex2.txt).

CORRECTION DE DONNEES H3 (avant ouverture de l'examen, vue sur construction+validation) : prix fantômes de réserves vidées (x3700 pour 0,5 SOL).
a) achat seulement si >= 1 SOL échangé dans la minute m-1 ET dans la minute d'achat ; b) hausse d'une minute plafonnée à (1 + achats/R)^2 x 1,05,
R = racine(85 x 206,9 M x prix) = SOL de la réserve (produit constant). Mêmes 16 réglages, même règle de choix.
Décision avant examen H3 : m=15, objectif +100 %, 30 min, 5 % mieux notés.

RESULTAT 3 : EXAMEN ECHOUE (H3 : +3,3 %/achat, IC95 -16..+22, n=106 ; ml_ex.txt).

HYPOTHESE 4 (fixée avant calcul) : neutre au marché sur perpétuels, hebdomadaire. Univers : 50 plus gros volumes comptant 30 j ayant un perpétuel.
Achat du quintile haut, vente du quintile bas, 50 % / 50 %, taille ramenée à 15 % de volatilité (60 j passés, exposition brute <= 200 %).
Signaux : MOM28, MOM7, FUND (achat financement bas 7 j, vente haut), LOWVOL (achat vol 30 j basse), COMBO (moyenne des rangs MOM28+FUND+LOWVOL).
Coût 0,20 % par côté (stress 0,40 %), financement compté. CONSTRUCTION 2020-07 -> 2022, VALIDATION 2023-01 -> 2024-06, EXAMEN 2024-07 -> 2026-11.
Limite connue : cette période d'examen a déjà servi à H1/H2 (autres stratégies). Choix : meilleur min(Sharpe). Réussite : mêmes critères que H1
(gain net > 0, Sharpe > 0,5, positif au stress et sans meilleur mois, mieux que BTC) ET P(gain<=0) < 1 % par rééchantillonnage (5 tentatives).

HYPOTHESE 5 (fixée avant téléchargement d'août) : H3 à l'identique (m=15, +100 %, stop -25 %, 30 min), modèle réentraîné sur sept.-oct. entiers,
seuil = 5 % mieux notés, estimé hors échantillon sur sept.-oct. (5 blocs temporels). EXAMEN = août 2026, jamais vu, ouvert une fois.
Limite connue : août précède l'entraînement. Réussite : moyenne nette > 0 avec P(<=0) < 1 % (rééchantillonnage par jour), positive au stress et sans ses 5 meilleurs achats.
Décision avant examen H4 : FUND.
RESULTAT 4 : FUND passe l'examen (ex4.txt). Suite = tentatives de réfutation, sans changer le réglage.
Forme en direct (décidée pour la robustesse, pas pour le score) : moyenne des 7 derniers portefeuilles quotidiens, exécution avec 1 jour de retard, taux recalculés depuis la prime horaire.

RESULTATS DES CONTROLES H4 (détail : *.txt)
- Examen : +33,4 %/an, P(<=0) 0,4 %. Forme utilisable (étalée 7 j, 1 j de retard) : examen +27 %/an, 2020-2026 +15,8 %/an, pire baisse -23 %, 925 j sous un sommet.
- 30 tirages en retirant 25 % des cryptos : 2020-2026 médiane +12,3 %/an, 30/30 positifs, pire baisse médiane -30 % ; frais doublés +2,1 %/an.
- Très sensible à la précision des taux : avec des taux estimés, examen +3 à +6 %/an seulement. Validation 2023 - mi-2024 médiane -3,5 %/an.
- API Binance refusée depuis GitHub Actions (451) ; OKX, Bitget, Gate et Hyperliquid répondent. Stratégie NON testée sur leurs taux.

RESULTAT 5 : EXAMEN ECHOUE de peu (août, n=405 : +5,6 %/achat, IC95 0..+11,7, P(<=0) 2,5 % pour un seuil de 1 % ; stress +1,8 % ; sans 5 meilleurs au stress -0,3 %).
Un fichier sur 48 illisible (16 août), jetons concernés donc incomplets. Hors échantillon sept.-oct. : -5,7 %/achat.

REPLICATION H4 SUR GATE (fixée avant toute lecture de ses données) : même règle, même forme directe (7 j étalés, 1 j de retard, 15 % de volatilité),
prix, volumes et taux de Gate seulement ; 50 plus gros volumes 30 j. Noms : ceux des perpétuels Binance (retirés compris, si Gate les sert encore).
Période : tout l'historique servi (bougies depuis mi-2021), rapportée en entier et depuis 2024-07. Coût 0,20 % par côté, stress 0,40 %.
Réussite : gain annuel net > 0 sur l'ensemble ET depuis 2024-07, positif au stress sur l'ensemble, et >= 90 % des 30 tirages (25 % des cryptos retirées) positifs.
Biais connu : contrats retirés de Gate peut-être absents ; leur nombre est rapporté.
Règle de données (avant résultats) : hausse > x8 en un jour = changement de jeton, neutralisée et comptée ; les chutes sont gardées.
Changement de plateforme avant tout résultat : Gate limite les taux à 180 jours. Réplication faite sur KuCoin (historique complet, contrats retirés servis),
mêmes règles et mêmes critères ; bougies depuis 2020-06 si servies. Taux demandés seulement pour les 70 plus gros volumes du moment.

RESULTAT DE LA REPLICATION H4 : ECHEC (resultats/kucoin.txt). KuCoin, 421 cryptos dont 95 contrats retirés, taux présents à 99,6 % :
2021-2026 +3,7 %/an (IC95 -10..+16), depuis 2024-07 -7,0 %/an, frais doublés -6,2 %/an, 30 tirages : 50 % positifs (seuil 90 %).
CONCLUSION : H4 n'est pas retenue. Le gain vu sur Binance ne se transpose pas à la plateforme accessible au bot. Aucune des 5 hypothèses n'est validée.
