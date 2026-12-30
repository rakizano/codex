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

HYPOTHESE 6 (méthode vidéo fournie par l'utilisateur, règles fixées avant calcul) : premier rebond après -80/-90 % depuis le sommet, jetons Pump.fun migrés, 4 premières heures.
Sommet = plus haut de clôture minute depuis la migration, connu à la minute précédente. Ordre limite à sommet x (1-chute), un seul achat par jeton,
rempli si le 5e centile des prix de la minute passe 3 % sous la limite. Sortie : ordre limite à +objectif (rempli si 95e centile 3 % au-dessus),
stop vendu au prix moyen de la minute suivante, sinon vente à 30 min. Jamais de 2e rebond. Coût 2,25 % par côté, stress 4 %.
36 réglages : chute 80/85/90 ; objectif 15/30/50 % ; stop -20 % ou aucun ; attention exigée (>= 10 acheteurs distincts sur 5 min avant) ou non.
CHOIX sur août (>= 200 achats, meilleure moyenne) ; EXAMEN septembre-octobre une fois. Réussite : moyenne > 0, P(<=0) < 1 % par jour, positive au stress et sans 5 meilleurs.
Non testable ici : insiders, DEX payé, livestream, X, wallets connus. Limite : ces mois ont déjà servi à H3/H5 (autre stratégie).
Rapport annexe (sans choix) : même réglage sur les jetons dont le sommet dépasse 5 fois le prix de migration ; et gros jetons Binance, 1er passage à -85 % du sommet, 7/30 j.

RESULTAT 6 : EXAMEN ECHOUE (-67,5 %/achat, n=21 559). Contrôle du calcul, puis variante H6b fixée avant calcul : ne pas acheter le couteau qui tombe.
Achat au prix moyen de la minute suivante quand le prix est resté S minutes (5/15) entre -80 et -93 % du sommet, n'a pas fait de nouveau plus bas de plus de 5 %
sur ces S minutes, avec >= 10 ou >= 30 acheteurs distincts et >= 5 SOL échangés dessus. Objectif 15/30/50 %, stop -20 %, 30 min. 12 réglages ; choix sur août (>= 100 achats), sept.-oct. une fois.

RESULTAT 6b : ECHEC (sept.-oct. -11,4 %/achat, n=2 056 ; négatif même sans frais). 60 % des passages à -80 % se font en une minute. Annexe Binance : 30 j après -85 %, moyenne -3 %, médiane -10 %.

FAISABILITE EN DIRECT DU TRI : mêmes règles que H3 (15 min, +100 %, stop -25 %, 30 min) avec les seules mesures données par DexScreener
(volume 5 min et depuis la migration, variation 5/10 min et depuis la migration, prix). Entraîné sur un mois, jugé sur l'autre, dans les deux sens. Mois déjà vus : indicatif.

RESULTAT FAISABILITE : le tri perd avec les données DexScreener (-4,7 % août, -15,1 % sept.-oct.). Non mis en ligne.

H6c (fixée avant calcul, un seul réglage, aucun choix) : règle H6b retenue (prix resté 15 min entre -80 et -93 % du sommet suivi, sans nouveau plus bas de plus de 5 %,
objectif +50 %, stop -20 %, 30 min) sur les jetons jugés SAINS par le bot (nov.-déc. 2026, relevés de prix sur 24 h). Coût mesuré : 9 % aller-retour ; aussi 4,5 % et 0 %.
Rapportée aussi pour les zones -50/-80 % et pour les jetons à profil DexScreener payé. Indicatif : ces jetons ont déjà servi à d'autres essais.

RESULTAT H6c : ECHEC. Jetons sains du bot, n=174 : -4,3 %/achat sans frais (IC95 -7,7..-1,4), -12,9 % aux frais mesurés ; DEX payé : pas mieux (-3,6 % sans frais).
Non testés faute de données : X, wallets connus, livestreams, jugement humain sur le catalyseur.

HYPOTHESE 7 (fixée avant toute mesure) : une mention publique ANTERIEURE à l'audit, sur une source gratuite, distingue-t-elle les bons jetons ?
570 jetons sains du bot, recherche par adresse exacte (jamais par nom) sur Bluesky, Farcaster, 4chan (archive), StockTwits exclu (pas de recherche par adresse).
Mesures : part des jetons mentionnés avant l'audit ; puis achat 1 relevé après l'audit, +100 % / -25 % / 3 h, frais 9 % et 4,5 %, mentionnés contre non mentionnés.
Utile si >= 30 jetons mentionnés et écart de moyenne avec P < 1 % (rééchantillonnage). Limite : messages supprimés depuis invisibles.

HYPOTHESE 8 (fixée avant calcul) : suivre un canal public d'alertes (Smurfetc/solana-memecoin-calls, CC0, 16 937 alertes datées, perdants compris).
a) Alertes tombées pendant nos 4 h de prix réels (août-oct.) : achat 1 minute après, H3 (+100 % / -25 % / 30 min) et variante 120 min, coût 2,25 % par côté, stress 4 %.
b) Toutes les alertes, vente à x K : K x P(pic >= K), perdants comptés à 0 puis à -50 % ; aller-retour 4,5 %. K = 1,5 / 2 / 3 / 5 / 10. Réussite : a) moyenne > 0 avec P < 1 %, stress > 0.

RESULTATS H7/H8 (resultats/h7.txt, h8.txt) : aucun critère de réussite atteint. Mentions par adresse avant audit : Bluesky 27/570, Farcaster 2, 4chan 1 (seuil de 30 non atteint).
Canal d'alertes : +0,2 %/achat (IC95 -17,6..+18,2, n=115), négatif au stress ; vendre à x2 perd même si les perdants gardent la moitié de leur valeur.
Sources gratuites joignables depuis GitHub Actions : Bluesky, Farcaster, StockTwits, 4chan, Telegram public, lives Pump.fun. Refusées : Reddit.

HYPOTHESE 9 (fixée le 28/12/2026 avant toute extraction) : QUI est derrière le jeton (dev, bundle, wallets), phases 1-2 de la 2e méthode vidéo.
Données : tables create, trade (courbe) et swap (4 h après migration), 10 août -> 8 oct. 2026. Notes des devs et wallets recalculées chaque jour à 0 h UTC,
avec les seuls jetons dont création + courbe + 4 h après migration sont terminées avant ce jour. Relevé des positions : dernière tranche complète de 15 min avant la décision.
Découpage : août = historique seul ; REGLAGE 1er-20 sept. ; EXAMEN 23 sept. -> 8 oct., ouvert une fois. Deux essais, donc seuil P < 0,5 %.
Mesures : dev = lancements passés, part migrée, sort médian de ses jetons migrés à 4 h, mise au bloc de création, part déjà vendue ;
bundle = part de l'offre achetée dans le bloc de création et les 2 suivants (dev compris), part déjà vendue, part de montants non ronds, plus longue suite de montants identiques ;
wallets = nombre et part d'achats des « bons », des « farmers », des « dormants » ; combien sont entrés, combien ont vendu >= 50 %.
Wallet BON : >= 10 jetons clos, >= 40 % gagnants, gain réalisé >= 5 SOL, encore positif sans son meilleur jeton, <= 50 jetons/jour. FARMER : > 100 jetons/jour actif.
DORMANT : déjà vu, sans achat depuis >= 14 jours. Gain réalisé = ventes - achats, reste compté à 0.
H9a : tri H3 à l'identique (15 min, +100 %, stop -25 %, 30 min, même modèle), sans puis avec ces mesures ; seuil = 5 % mieux notés, estimé hors échantillon
(5 blocs) sur le réglage. H9b : entrée H6b (15 min entre -80 et -93 % du sommet, sans nouveau plus bas de plus de 5 %, >= 10 acheteurs, >= 5 SOL, objectif +50 %, stop -20 %, 30 min)
ET dev correct (<= 5 lancements passés, ou >= 20 % migrés) ET dev ayant vendu >= 95 % ET bundle ayant vendu >= 80 % ET bundle <= 20/30 % de l'offre ET >= 1/2 bons wallets entrés.
4 réglages, choix sur le réglage (>= 50 achats, meilleure moyenne).
Réussite : >= 100 achats, moyenne > 0 à 2,25 % par côté, P(<=0) < 0,5 % (rééchantillonnage par jour), positive à 4 % par côté et sans ses 5 meilleurs achats ;
H9a doit aussi battre le tri sans mesures. Contrôles : effacement du futur, mélange des devs/wallets entre jetons. Limite : période d'examen déjà utilisée par H3/H6.
Echec = arrêt des recherches sur cette base.
Précision H9 (avant tout calcul de gain) : à la date des notes, un jeton est « clos » s'il a migré depuis plus de 4 h, ou s'il a été créé depuis plus de 24 h sans avoir migré à cette date ;
les gains d'un wallet ne comptent que les échanges antérieurs à cette date. La 1re version mettait en attente les jetons qui migraient ensuite, ce qui utilisait un peu le futur.
Décision avant examen H9 : H9a seuils du réglage (sans/avec) ; H9b = bundle <= 30 %, >= 1 bon wallet (réglage négatif : -14,4 %, n=76).

RESULTAT 9 : EXAMEN ECHOUE (resultats/h9_*.txt). H9a avec mesures : +1,3 %/achat (n=211, IC95 -8,8..+11,1, P 41 %), -2,3 % au stress, -5,3 % sans ses 5 meilleurs ;
sans mesures : +3,1 % (n=256) : les mesures n'apportent rien. H9b (méthode vidéo complète) : -9,9 %/achat (n=186), contre -9,0 % sans filtrer (n=1 137).
Limites : wallets notés sur 3 à 8 semaines seulement ; transferts entre wallets non suivis ; catalyseur (tweet, live) absent.
Conformément au protocole : arrêt des recherches sur cette base.

HYPOTHESE 10 (fixée le 28/12/2026 avant toute donnée) : ALARME GROS PORTEURS, jugée uniquement sur des jetons à venir.
Suivi : chaque jeton sain dès son audit, pendant 3 h, une lecture de la blockchain toutes les 5 s (10 premiers vrais détenteurs, créateur, réserves du pool).
Alarme : ventes de ces comptes >= 20 % de leur total en 2 min. Une baisse de solde ne compte que dans la limite des jetons arrivés au même moment dans la réserve du pool.
Prix : (SOL de la réserve + SOL virtuels) / jetons ; SOL virtuels étalonnés sur un devis Jupiter aller-retour à la 1re lecture, puis contrôlés 10 min après : écart > 3 % = jeton non jugé.
Comparaison par jeton, même achat et mêmes frais (ceux de l'apprentissage) : règles de vente actuelles, contre les mêmes règles avec vente totale à la 1re lecture qui suit l'alarme.
Cas jugé : alarme pendant la détention simulée, sans trou de lecture de plus de 5 min avant la sortie. Une alarme après la sortie ne change rien et n'est pas comptée.
Réussite, sur les 100 premiers cas jugés, un seul examen : écart moyen > 0 avec P(<=0) < 1 % (rééchantillonnage), et encore > 0 sans les 5 meilleurs écarts.
Précision H10, avant toute donnée : verser 20 % des avoirs des gros porteurs dans le pool fait déjà baisser le prix de 15 à 30 % par simple mécanique, donc l'alarme
peut sonner avec le stop. Deux seuils sont suivis, 10 % et 20 %, jugés séparément sur leurs 100 premiers cas : la réussite exige alors P < 0,5 % pour chacun.
Avant ce résultat l'alarme ne déclenche aucune vente. Après, elle ne serait activée qu'avec l'accord de l'utilisateur, en simulation.

HYPOTHESE 11 (fixée le 28/12/2026 avant tout résultat) : QUATRE FAÇONS DE VENDRE, sur les mêmes jetons à venir et les mêmes prix que H10 (blockchain, 5 s).
Jetons : tous les jetons sains suivis par la vigie, achetés ou non, dont le suivi se termine après la mise en ligne. Achat au 1er prix lu, mêmes frais pour les quatre.
Actuelle = règles du bot. Serrée = tout vendre à la 1re lecture 10 % sous le plus haut depuis l'achat (prix brut), 120 min au plus, aucune autre règle.
Mise récupérée = règles du bot, mais la vente partielle a lieu à +100 % net et porte sur la moitié. Rapide = règles du bot, stagnation jugée à 10 min au lieu de 20.
Jeton retenu seulement si le prix est vérifié (H10) et si les quatre ventes tombent sans trou de lecture de plus de 5 min : la comparaison reste appariée.
Réussite d'une variante, sur les 100 premiers jetons, un seul examen : écart moyen avec l'actuelle > 0 avec P(<=0) < 0,3 % (trois essais), et encore > 0 sans les 5 meilleurs écarts.
« Mieux que l'actuelle » ne veut pas dire rentable : la moyenne par achat de chaque méthode est toujours affichée. Aucune règle de vente ne change sans l'accord de l'utilisateur.

HYPOTHESE 12 (fixée le 28/12/2026 avant calcul) : DEUXIEME CHANCE, acheter un jeton sain écarté quand il repart plus tard.
Constat préalable (descriptif) : 170 des 562 jetons sains suivis 24 h ont doublé, 90 des 170 pics arrivent plus de 2 h après l'audit, 122 des 170 finissent sous la moitié du prix initial.
Signal : au moins W min après l'audit (60/120/240), le prix dépasse son plus haut depuis l'audit, plus haut vieux d'au moins C min (30/60), liquidité >= 15 000 $.
Achat au relevé suivant (1 min), une fois par jeton. Vente au relevé qui suit le déclenchement. Relevés sous 1 000 $ de liquidité = perte totale. Trou > 5 min autour de l'achat = pas d'achat.
Sorties : A = stop -25 %, objectif +100 %, 2 h ; B = stop -25 %, suiveur 35 % sous le plus haut, sans objectif, 12 h ; C = stop -25 %, moitié à +100 %, reste suiveur 35 %, 12 h.
18 réglages. Découpe dans le temps : 60 % CHOIX (>= 30 achats, meilleure moyenne), 40 % EXAMEN une fois, purge 24 h. Coût 2,25 % par côté, stress 4,41 %.
Réussite à l'examen : moyenne > 0 avec P(<=0) < 0,5 % (rééchantillonnage par jour), positive au stress et sans ses 5 meilleurs achats, >= 30 achats.
Limite : ces jetons ont déjà servi à d'autres essais ; une réussite devrait encore être confirmée sur des jetons à venir.
Rapport annexe, sans choix : part de gagnants nécessaire pour être rentable si on achète tout à l'audit.

RESULTAT 12 : EXAMEN ECHOUE (resultats/h12.txt). Réglage retenu 60/60/A, déjà négatif au choix (-10,7 %) : -13,9 %/achat à l'examen (n=70), -9,9 % même sans frais.
Annexe : tout acheter à l'audit (sortie A) demande 37 % de jetons qui doublent, il y en a 30 %.

HYPOTHESE 13 (fixée avant calcul, un seul réglage, aucun choix) : SCORE DE HAUSSE. Classer les jetons sains à l'audit avec toutes les mesures déjà connues à cet instant
(marché, âge, volatilité, impact, social ; absent = médiane du passé + indicateur), remplacées par leur rang dans le passé.
Modèle : régression ridge (alpha 30) du résultat net de la sortie A (stop -25 %, +100 %, 2 h, 2,25 % par côté). Réentraîné chaque jour sur les seuls jetons audités plus de 24 h avant.
Départ quand 200 jetons sont disponibles. Achat si la note dépasse le 80e centile des notes du passé, calculées hors échantillon (5 blocs de temps).
Réussite : >= 40 achats, moyenne > 0 avec P(<=0) < 0,5 % par jour, positive à 4,41 % par côté et sans ses 5 meilleurs achats, et mieux que tout acheter sur la même période.
Contrôle : même calcul avec résultats mélangés entre jetons (20 tirages). Limite : j'ai déjà vu, sur ces jetons, quelles mesures distinguent les hausses ; aucune n'est donc choisie à la main.

RESULTAT 13 : EXAMEN ECHOUE (resultats/h13.txt). Score : -6,3 %/achat (n=66, P(<=0) 87 %), -10,4 % au stress ; tout acheter : -7,6 % (n=331).
Les jetons choisis doublent à 27 %, contre 30 % sans tri : les mesures connues à l'audit ne reconnaissent pas les hausses à venir.

ETUDE DES HAUSSES MANQUEES (28/12/2026, descriptif). 170 jetons sains sur 562 ont doublé en 24 h. Achetés à l'audit (stop -25 %, +100 %, 2 h) : 118 gagnants, 52 perdants
(49 passent sous -25 % avant de doubler). 122 sur 170 finissent sous la moitié du prix initial. Pour 170 hausses, 392 jetons ne doublent pas (-31 % en moyenne).
Jetons jamais vus (resultats/jamais_vus.txt, classements GeckoTerminal du jour, donc biais du survivant) : 29 dépassent 1 M$ avec moins de 14 jours, 28 jamais vus, dont la plupart
montrent des signes d'activité fabriquée : mêmes noms sous plusieurs adresses, milliards affichés pour quelques M$ de liquidité, jusqu'à 68 215 achats pour 17 ventes, 99,6 % chez un détenteur.
Indices forts, pas une preuve pour chacun. Le seul autre cas crédible vérifié, MEOWZILLA, avait bien été vu et écarté.
CONCLUSION : aucune règle testée ne permet de prendre ces hausses sans perdre davantage sur les autres. Aucun filtre n'est modifié.

HYPOTHESE 14 (fixée le 29/12/2026 avant toute donnée de prix) : BASE ET BNB, mesure seule, aucun achat même fictif.
Jetons : nouvelles paires GeckoTerminal (relevées toutes les 5 min) et annonces DexScreener. Examen à 30 min d'âge, puis 60, 120 et 240 min si la liquidité manque ou si une donnée est inconnue.
Retenu si : 1re paire du jeton âgée de 30 min à 7 jours, liquidité >= 15 000 $, contrat publié, revente simulée possible (Honeypot.is), taxes <= 5 %, ni création de jetons, ni pause,
ni liste noire, ni taxe modifiable, ni propriétaire caché (GoPlus), 10 premiers détenteurs (hors pool, brûlés, verrouillés) sous le même plafond que sur Solana.
Donnée absente = pas retenu. Exception assumée : le verrouillage de la liquidité n'est pas lisible pour les pools v3/v4 ; ces jetons sont suivis, et comptés à part.
Mesure : prix de la même paire chaque minute pendant 24 h. Achat simulé au prix de l'examen, vente à +100 %, -25 % ou 2 h, 2,25 % de frais par côté plus la taxe du jeton. Liquidité < 1 000 $ = chute.
Trou de lecture > 10 min avant la vente, ou suivi arrêté avant 23 h = jeton non jugé, compté à part. Comparaison : jetons sains de Solana de >= 30 min, sur la même période et avec le même calcul.
Verdict par blockchain sur ses 100 premiers jetons jugés, une seule fois : moyenne > 0 avec P(<=0) < 0,25 % (deux blockchains), et encore > 0 sans les 5 meilleurs.
Limites : la source n'est pas la même que sur Solana, frais de réseau non comptés, prix affiché et non exécuté. Une réussite serait à confirmer avant toute activation, avec l'accord de l'utilisateur.
Précisions H14, après essais des contrôles et avant tout résultat de prix : les tendances GeckoTerminal des deux blockchains sont ajoutées aux sources ; il faut aussi >= 30 échanges sur 1 h, dont >= 5 ventes
(16 candidats de Base sur 16 étaient des copies en série nommées « 2027 », presque sans ventes). Les pools v4 que Honeypot.is ne sait pas lire restent non retenus : Base sera donc sous-représentée.

HYPOTHESE 15 (règles fixées le 30/12/2026, avant tout calcul de seuil) : METEO DU MARCHE, mesure seule, aucune décision du bot n'en dépend.
Idée : les achats faits les lendemains de mauvais marché perdent plus ; ne pas ouvrir ces jours-là éviterait des pertes. Ce filtre ne rattrape aucune hausse manquée.
Indice du jour J, arrêté à 0 h UTC : jetons sains (1re observation) détectés pendant les 24 h finissant à 21 h 50 la veille. Prix = 1er relevé entre 2 h et 2 h 10 après la détection, donc toujours connu avant 0 h.
Net = achat puis vente avec, par côté, 1 % de frais plus le plus grand de 2,25 % et de 2 x l'impact estimé (1 % si inconnu), pour 0,05 SOL, pourboire compris. C'est plus sévère que le minimum de 2,25 %.
Liquidité < 1 000 $, ou au moins 3 relevés vides et aucun prix : perte totale. Aucun relevé : jeton inexploitable. Mesures : part de nets positifs, net médian, nombre exploitable, complétude (exploitables / détectés).
Note du jour = moyenne de deux rangs (part positive, médiane) parmi les jours de référence. Rouge : note <= 1er tiers des notes de référence ; vert : note >= 2e tiers ; sinon orange.
Moins de 8 jetons exploitables ou complétude < 80 % : INCONNU, jamais vert. La version B n'interdit que le rouge : un jour inconnu y est traité comme dans A et n'entre dans aucun groupe.
Référence : jours d'indice du 23/11 au 30/12/2026. Valeurs figées dans src/meteo_seuils.json, protégées par un test. Le test commence au 1er minuit UTC suivant la mise en service ; rien d'antérieur n'est jugé.
Signal admissible : décision d'achat du bot (audits.verdict = WATCHLIST_PAPER), avant les limites du portefeuille.
A = tous les signaux ; B = les mêmes sans ceux des jours rouges. Portefeuilles indépendants, 0,05 SOL, 5 positions au plus, mêmes limites que le bot (jeton déjà ouvert, attente de 24 h après une perte, frein journalier,
pause d'un moteur), vente par les règles actuelles rejouées sur les relevés d'une minute, mêmes coûts que l'indice. Une position ouverte n'est jamais fermée à cause de la météo.
Non reproduits : sorties copy.top, réduction à 2 positions quand SOL chute, arrêt de mise si l'avantage mesuré est négatif. Trou > 10 min avant la vente = signal non jugé, retiré de A et de B.
Test du marché : tous les jetons sains du jour J, net à 2 h, moyenne par jour, jours verts contre rouges.
Examen unique quand sont réunis : >= 42 jours, >= 12 jours verts et >= 12 rouges, >= 100 signaux admissibles jugés. Sinon on prolonge. Avant, les chiffres affichés sont provisoires et ne changent rien.
Avantage reconnu si TOUT est vrai : (1) verts - rouges >= 5 points et P < 1 % en mélangeant les couleurs entre jours ; (2) verts > rouges sans les 5 meilleurs jetons de chaque groupe ;
(3) B > A en SOL, avec toutes les ventes et sans les 5 meilleures de chacun ; (4) part des hausses x2 en 24 h refusées <= part des signaux refusés ; (5) B - A reste > 0 sans ses 3 meilleures journées ;
(6) >= 80 % de jours connus et >= 90 % de signaux jugés. Une seule condition manquante = version abandonnée, sans retouche ni variante sur les mêmes jours.
« Moins de pertes » n'est pas « rentable » : B doit aussi gagner, avec et sans ses 5 meilleures ventes, pour proposer une activation, toujours avec l'accord de l'utilisateur.
Seuils arbitraires : 8 jetons, 80 %, tiers, 5 points, 1 %, 12 jours, 3 journées. Aveu : j'ai vu les moyennes par jour jusqu'au 28/12 avant d'écrire ces règles, mais pas le lien entre un jour et le suivant.
Audit préalable (base du 30/12, 11 h UTC) : 604 jetons sains, 595 prix à 2 h, retard maximal 104 s, 3 arrêts de collecte de plus de 10 min ; 42 signaux admissibles en 38 jours, dont 17 les deux premiers.
Regard sur le passé 15 (resultats/meteo_passe.txt), fait APRES les règles et sans rien en changer. Ce n'est pas le test. Seuils de toute la période, donc avantageux : 11 jours verts à -27,3 % par jeton,
12 rouges à -28,1 %, écart 0,8 point, P = 47 %. Seuils des seuls jours précédents : écart -1,2 point, P = 53 %. Aucun lien visible entre un jour et le suivant.
Les jours rouges avaient autant de hausses x2 (59 sur 193) que l'ensemble. A -0,021 SOL (32 ventes), B -0,045 SOL (22) : refuser les jours rouges aurait fait un peu pire.
Ces ventes rejouées comptent des coûts plus durs que le portefeuille affiché du bot (+0,138 SOL sur 35 ventes, même période) : ne comparer A qu'à B.
Puissance : avec 12 jours par couleur, le hasard seul donne des écarts de plusieurs dizaines de points. Une absence de réussite ne prouvera donc pas l'absence d'effet, et seul un très gros effet peut réussir.

ENTONNOIR (30/12/2026, descriptif, aucun choix) : de chaque jeton analysé à l'achat. Motifs classés SECURITE, CRITERES, DONNEES ; devenir des jetons sains écartés à 5, 15, 30, 60, 120 min, 6 h, 24 h ;
moment où un jeton écarté remplit plus tard les critères normaux, et résultat net à partir de là. Les jetons refusés pour la sécurité n'ont jamais été suivis : leur devenir est inconnu.

HYPOTHESE 16 (fixée le 30/12/2026 avant calcul) : METEO DYNAMIQUE. La météo quotidienne échoue peut-être parce qu'elle est trop lente. L'originale (H15) reste inchangée et sert de référence.
A l'heure t de détection de chaque jeton sain, on observe les AUTRES jetons sains détectés dans les 24 h, ayant un prix à moins de 5 min avant t et avant t-W. Au moins 8 jetons, sinon inconnu.
Horizons W : 15, 30, 60, 120, 240 min. Huit mesures : LARGEUR (part en hausse), NETTE (part en hausse après frais), MEDIANE, DISPERSION (écart interquartile), CONCENTRATION (part des gains due aux 5 plus gros),
TRANSITION (largeur maintenant moins largeur une fenêtre plus tôt), JEUNES (largeur des jetons détectés depuis moins de 6 h, au moins 5), ACHETEURS (médiane de la part d'achats sur 5 min, relevés des W dernières minutes).
Cible unique : résultat net des règles de vente actuelles pour un achat à la détection, mêmes coûts que H15. Lien mesuré par la corrélation de rangs, dans les deux sens (poursuite ou retournement).
CHOIX = premiers 60 % des jetons ; EXAMEN = 40 % suivants. 40 essais : le hasard est estimé en décalant les résultats dans le temps et en gardant à chaque fois le plus fort des 40.
Réussite si : lien le plus fort du CHOIX avec P < 5 % corrigé des 40 essais ; même sens à l'EXAMEN avec P < 1 % ; à l'EXAMEN, le tiers favorable (seuil du CHOIX) gagne en moyenne, avec et sans ses 5 meilleurs jetons.
Annexe : classer au lieu de bloquer n'a d'effet que si plus de signaux que de places arrivent ensemble ; on compte combien de fois c'est arrivé.

HYPOTHESE 17 (fixée le 30/12/2026 avant calcul) : APPRENDRE LE BON MOMENT. H13 notait un jeton une seule fois, à l'audit ; H12 n'attendait qu'un nouveau sommet. Ici, chaque relevé de 5 min d'un jeton sain écarté est noté.
Mesures connues à cet instant : les 11 critères du bot, leur évolution depuis le relevé précédent, rendement sur 15/30/60 min et depuis l'audit, recul depuis le plus haut, temps depuis l'audit, météo 60 min (LARGEUR, MEDIANE, TRANSITION).
Achat au 1er prix suivant (3 min au plus), liquidité >= 15 000 $, une fois par jeton, vente par les règles actuelles. Limite : l'audit complet n'a pas été refait à chaque relevé ; en réel, il le serait.
Deux modèles simples, réentraînés chaque jour sur les seuls jetons audités plus de 30 h avant : RIDGE (rangs, alpha 100) et ENLIGNE (régression apprise au fil de l'eau avec River). Départ à 200 jetons connus.
Chaque jeton pèse autant, quel que soit son nombre de relevés. Seuil : 80e centile des meilleures notes par jeton du passé, calculées hors échantillon (5 blocs de temps) pour RIDGE, au fil de l'eau pour ENLIGNE.
Réussite par modèle : >= 40 achats, moyenne > 0 avec P(<=0) < 0,25 % par jour, positive à 4,41 % de glissement par côté, sans les 5 meilleurs achats, et mieux que tout acheter à l'audit et que des instants tirés au hasard.
Limite commune à H16 et H17 : ces jetons ont déjà servi. Une réussite ne vaudrait que comme candidate à un test sur jetons à venir. Un échec ferme cette formulation, pas l'idée d'apprendre.
Changement de H17 AVANT tout calcul sur les vrais relevés : essayée avec un signal caché exprès (relevés d'activité inventés, prix réels de l'export), la version RIDGE ne le retrouvait pas, même énorme. Cause : seuls 3 %
des instants mènent à un gros gain, donc prévoir le gain moyen noie le signal. Les deux modèles estiment désormais la probabilité d'un net >= +40 % : LOGIT (régression logistique, C = 0,1) remplace RIDGE, ENLIGNE reste avec River.
Sensibilité mesurée : signal retrouvé à partir de 2 écarts-types ; à 1 écart-type il passe inaperçu. Un échec n'exclura donc pas un effet faible. Seuil, critères et découpe inchangés.

RESULTAT 16 : ECHEC (resultats/h16.txt). Lien le plus fort des essais : 0,09, alors que le hasard seul atteint 0,21 (P corrigé 95 %). A l'examen le lien s'inverse (-0,20) ; le tiers « favorable » perd 19 %.
Seuls 18 essais sur 33 gardent le même sens entre les deux périodes : c'est pile ou face. ACHETEURS n'a pas pu être jugé (relevés d'activité depuis le 27/12 seulement).
RESULTAT 17 : NON JUGE (resultats/h17.txt). 27 jetons utilisables, il en faut 200. Il faut d'abord collecter.
DIAGNOSTIC 18 (30/12/2026, descriptif, décidé après l'échec de H16) : (a) les résultats de jetons détectés au même moment se ressemblent-ils ? Sinon aucune météo, même parfaite, ne peut aider ;
(b) écart entre ventes réelles du bot fictif et ventes rejouées ; (c) jetons rejetés faute de liquidité connue (encore sur la courbe de lancement) : combien ont obtenu un vrai pool après, revus ou non par le bot,
et que rapportait un achat 30 min après la création du pool, tirage au sort de 90 pools (graine 18), bougies d'une minute GeckoTerminal, règles de vente et coûts habituels, SANS contrôle de sécurité (impossible après coup).
RESULTAT DU DIAGNOSTIC 18 (resultats/diag18.txt, diag18b.txt). (a) Deux jetons détectés à moins de 15 min d'écart n'ont pas de résultats qui se ressemblent (lien -0,09) ; seul 15-60 min dépasse le hasard (+0,12, P 3 %, donc
rien de net après correction pour 4 tests). Il n'y a presque pas de facteur commun à prévoir : c'est la cause de l'échec de la météo, quel que soit l'horizon. (b) Sur 40 ventes, le rejeu donne -4,2 % contre +4,7 % pour le bot,
écart médian 1,5 point : la moyenne vient surtout de la vente 20 (+229 % contre -55 %), fermée une minute avant une chute de 98 %. (c) 2 416 jetons rejetés faute de données : 255 ont eu un vrai pool ensuite, 129 jamais revus.
Achetés 30 min après le pool, sans contrôle de sécurité : -12,1 % en moyenne (63 lisibles sur 90), 16 % doublent. L'idée de les rattraper (prototype écrit, puis retiré) aurait donc aggravé les pertes.
(d) Coûts : -8,1 % par jeton sain avec les coûts habituels, -5,2 % à 2,25 % par côté tout compris, -0,3 % sans aucun frais. Avant frais, acheter un jeton sain ne rapporte ni ne coûte ; il faut trouver plus de 5 points d'avantage.
SUITE : H17 sera calculée telle quelle, une seule fois, quand 300 jetons auront des relevés d'activité (200 pour apprendre, 100 pour juger). ACHETEURS (H16) sera jugé en même temps. Rien d'autre n'est réessayé sur les jetons déjà vus.

HYPOTHESE 20 (fixée le 30/12/2026 avant toute lecture de messages) : LE PHENOMENE AVANT LE JETON. Un nom qui circule déjà sur Bluesky avant que le bot voie le jeton annonce-t-il un meilleur résultat ?
Différence avec H7 : H7 cherchait l'adresse du jeton (27 mentions sur 570) ; ici on cherche le NOM comme sujet culturel, sans supposer que l'auteur parle du jeton.
Nom exact du jeton (RugCheck, donc aussi pour les jetons morts), au moins 4 lettres ou chiffres, cherché comme expression. Messages parlant de crypto (solana, pump, memecoin, token, $NOM, adresse…) exclus : c'est de la promotion.
Auteurs distincts par heure pendant les 6 h avant la détection, contre les 48 h précédentes. EMERGENT = au moins 5 auteurs et un rythme au moins 3 fois plus fort (référence d'au moins 1 auteur en 48 h).
(a) Visibilité : part d'EMERGENTS à la vraie date contre la même mesure 7 jours plus tôt pour les mêmes noms. (b) Résultat : net des règles de vente actuelles, coûts habituels, EMERGENTS contre les autres.
Réussite de (b) : >= 30 emergents, écart avec P < 1 % (tirage de jours entiers), moyenne > 0, encore > 0 sans les 5 meilleurs. Sinon, le signal social ne sert pas à acheter.
(c) Radar, descriptif : relecture des 36 dernières heures de Bluesky (anglais, hors réponses). Sujet émergent = mot ou couple de mots avec >= 15 auteurs dans l'heure et >= 5 fois la moyenne des 12 h d'avant.
On compte les sujets par jour, puis ceux qui portent le nom d'un jeton vu par le bot APRES, et par comparaison AVANT, le sujet. Si « après » ne dépasse pas « avant », les sujets n'annoncent pas les jetons.
Aucun texte ni auteur n'est conservé : seuls des compteurs et des noms de sujets sont affichés.
RESULTAT 20 : ECHEC (resultats/h20.txt). (a) 21 noms émergents sur 580 à la vraie date, 20 sept jours plus tôt : pas plus que le hasard. 442 noms sur 580 n'ont aucun auteur dans les 6 h.
(b) 21 émergents (30 demandés) : -5,8 %/achat, -26,4 % sans les 5 meilleurs ; les autres -8,4 % ; écart P 45 %. Même événement, sorts opposés : « warren buffet » +60 %, « rip warren buffett » -55 %.
(c) 676 sujets émergents en 23 h pour 870 954 messages (35 h lues). 9 jetons sur 496 portent un sujet apparu avant eux (0 après eux), mais cela vient de 2 sujets, et aucun de ces jetons n'est sain.
Le phénomène précède donc parfois le jeton, mais c'est rare sur Bluesky, noyé dans le bruit, et il ne dit pas quel jeton gagnera.
Sources joignables sans clé depuis GitHub : Bluesky en direct et relecture de 36 h (450 fois le temps réel environ), GDELT (fichiers de 15 min), tendances Mastodon, Google Trends (flux), Wikipedia. YouTube demande une clé, non essayé.
SUITE : même calcul, mêmes règles, une seule fois, quand 30 NOUVEAUX jetons sains émergents seront disponibles (environ 2 mois au rythme de 21 en 38 jours). La recherche par date suffit : aucun collecteur permanent nécessaire.

DIAGNOSTIC 21 (30/12/2026, descriptif, aucun choix, écrit avant calcul) : LE PRIX EST-IL ATTEIGNABLE, ET COPY.TOP CACHE-T-IL DE BONS JETONS ?
Constat dans le code : le bot fictif ferme déjà ses ventes sur un devis Jupiter pour la quantité exacte détenue, pas sur un prix affiché. Reste inconnu : l'effet d'un délai entre la décision et la vente.
(a) Écart enregistré entre devis de vente et prix DexScreener sur les ventes réelles du bot fictif. (b) Mêmes règles, vente au prix de l'instant ou retardée : 0/5/15/30/60 s sur les jetons suivis toutes les 5 s, un relevé (1 min) sur tous les sains.
(c) Jetons vus UNIQUEMENT par un signal copy.top insuffisant : 900 tirés au sort (graine 21), part ayant un vrai pool ; pour ceux-ci, achat au plus tard du rejet et de pool + 30 min (24 h d'écart au plus), bougies d'une minute, règles et coûts
habituels, SANS contrôle de sécurité. À comparer aux jetons sains (-8,1 %) et aux oubliés (-12,1 %).
RESULTAT DU DIAGNOSTIC 21 (resultats/diag21.txt). (a) 26 ventes avec écart enregistré : devis Jupiter sous le prix affiché de 8,4 % en médiane, 66 % au pire. L'affichage DexScreener retarde pendant une chute : ce n'est pas un pur coût,
mais il confirme qu'un prix affiché est trop optimiste. Le résultat du bot utilise déjà le devis. Vente 20 : devis égal au prix affiché, donc atteignable à cet instant, mais une minute plus tard il ne restait que 2 % du prix d'entrée.
(b) Vendre avec un retard ne change pas la moyenne : 24 jetons suivis toutes les 5 s, -8,0 % sans retard, -8,0 % à 60 s, entre les deux jusqu'à -9,6 % ; 603 jetons à la minute, -7,9 % puis -7,5 % un relevé plus tard. Par jeton, l'écart va de -73 à +103 points.
La vitesse de relevé n'est donc pas la cause des pertes. (c) copy.top n'est pas la seule entrée : 570 des 604 jetons sains viennent du scan général. Sur 900 jetons vus seulement par copy.top, 114 ont encore un vrai pool, 100 achetables, 67 lisibles :
-11,7 % par achat, 18 % doublent. Ce filtre écarte des jetons moins bons que les jetons sains.
Décision de l'utilisateur (30/12/2026) : suivi des rejets mis en service, météo éteinte (H15 ne démarre pas). Précisions H20 : 580 noms utilisables, mais une vente n'a pas pu être rejouée faute de relevés, d'où 21 + 558 = 579.

DIAGNOSTIC 21, SUITE (écrit avant calcul, descriptif) : ventes aux plus gros écarts devis / prix affiché, avec prix et liquidité autour de la vente ; effet de chaque délai (5, 15, 30, 60 s) jeton par jeton : moyenne, médiane, pire, non terminés.
Ces délais viennent des prix du pool, pas de devis Jupiter : les vrais devis retardés seront enregistrés par `src/devis.py`.
RESULTAT (resultats/diag21b.txt). Écart de 66 % = vente 39 : le prix affiché était encore à 119 % du prix d'achat 6 s avant la vente, puis 24 % une minute après, la liquidité passant de 66 774 à 29 400 $. Ces deux baisses vont ensemble quand des ventes
massives frappent le pool : le prix affiché était en retard, le devis avait déjà vu la chute. Les autres gros écarts arrivent aussi pendant des baisses. L'écart moyen mêle donc retard d'affichage, frais d'achat (inclus dans le calcul) et impact ;
il ne mesure pas l'impact seul. Délais : médiane proche de 0 pour 5, 15, 30 et 60 s, mais pire cas -23 points à 5 s et -74 dès 15 s. 24 jetons : pas de conclusion sur la vitesse de vente, le risque extrême existe.

PERIODE DE VALIDATION CONTROLEE (à partir du 30/12/2026, demandée par l'utilisateur) : règles d'entrée, de sortie, de sélection et de sécurité gelées. Seuls des ajouts de mesure sont permis. H11 à 100 jetons, H17 à 300, H20 à 30 nouveaux cas,
rejets et devis en observation. Météo éteinte. Deux notions à ne pas confondre : REPRODUCTIBILITÉ (mêmes données, même résultat : vérifiée) et FIDÉLITÉ à une vraie exécution (non démontrée en argent fictif : un devis n'est pas une transaction incluse).
Limite sur copy.top : l'échantillon est tiré au hasard, mais 67 jetons seulement sont lisibles, tous parmi ceux ayant encore un pool. Il n'exclut pas de bons jetons dans les 6 881 ; le filtre ne change pas.

EXCEPTION AU GEL (30/12/2026, décision de l'utilisateur) : liste noire définitive (`src/liste_noire.py`) et contrôle des extensions Token-2022. Règle plus stricte uniquement. Effet sur l'historique : 18 jetons sur 15 045, aucun jugé sain ensuite, aucun acheté :
les résultats en cours (H11, H17, H20) restent comparables. Les extensions n'étaient pas enregistrées avant : leur effet passé est inconnu. Sur 25 jetons sains tirés au sort, aucune extension grave ; 18 avaient une alerte RugCheck « danger » : « Low Liquidity ».
Le journal des devis est inclus mais éteint (`DEVIS_ENABLED=false`) en attendant l'accord de l'utilisateur.

JOURNAL DES DEVIS ALLUMÉ (30/12/2026, accord de l'utilisateur). Mesure seule, règles inchangées. Lecture prévue UNE FOIS à 30 ventes complètes. Cause de chaque vente perdante, dans cet ordre, fixée d'avance : (1) devis indisponible au moment de la vente ;
(2) marché trop rapide : prix affiché en baisse de 20 % ou plus dans la minute qui suit, ou devis à 5 s inférieur de 5 % ou plus au devis de vente ; (3) impact annoncé de 5 % ou plus ; (4) liquidité affichée sous 15 000 $ ; (5) aucune : perte due au choix du jeton.
« signal_ms » part du moment où le prix affiché approche d'un seuil, ou du début du contrôle, et finit à la réponse de Jupiter. En argent fictif, la vente se fait sur ce même devis. Ajout au plus : 10 ventes suivies par heure, 4 devis chacune, un seul essai.
