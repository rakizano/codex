# Météo du marché : rapport du 30 décembre 2026

**L'indice est construit et testé, mais il n'est pas prouvé.** Sur les 38 jours passés, la météo de la veille n'annonçait pas les résultats du lendemain. Il ne doit donc bloquer aucun achat. Le vrai test, sur des jours à venir, n'a pas commencé : il démarre à la mise en service.

## Mesuré : les données (base réelle, 30 décembre, 11 h UTC)

| Vérification | Résultat |
|---|---|
| Jetons sains suivis depuis le 22 novembre | 604 |
| Prix disponible deux heures après la détection | 595 (98,5 %), avec 104 s de retard au plus |
| Fréquence réelle des prix | Un relevé par minute environ ; plus long trou sur 2 h : 106 s en médiane, 9 min au pire |
| Arrêts de collecte de plus de 10 min | 3 (4 h 24, 8 h 27 et 10 h) |
| Impact estimé connu | 570 jetons sur 604 ; sinon 1 % est supposé |
| Aller-retour réellement coté | 23 jetons seulement, mesure récente |
| Signaux d'achat admissibles | **42 en 38 jours, dont 17 les deux premiers** |

Les données suffisent pour calculer l'indice : 33 jours de référence sur 38 sont exploitables, et 5 sont « inconnus ». **Elles ne suffisent pas pour juger vite les achats** : au rythme observé, 100 nouveaux signaux demandent environ 2 mois et demi à 5 mois, pas six semaines.

## Construit

- **L'indice** (`src/meteo.py`) est arrêté chaque jour à minuit UTC. Il porte sur les jetons détectés pendant les 24 h finissant à 21 h 50, pour que leur prix à deux heures soit déjà connu.
- **La note** est la moyenne de deux rangs, comparés aux jours de référence : la part de jetons gagnants et le résultat du jeton médian. Rouge jusqu'à 43/100, vert à partir de 59/100, orange entre les deux.
- **Inconnu** si moins de 8 jetons sont exploitables, ou moins de 80 % des jetons détectés. Jamais vert par défaut.
- **Les frais** : 1 % de commission, plus au moins 2,25 % de glissement ou le double de l'impact estimé, par côté. C'est plus sévère que le minimum demandé.
- **A et B** sont deux portefeuilles séparés : 0,05 SOL par position, 5 positions au plus, règles de vente et limites du bot. B refuse seulement les nouvelles entrées des jours rouges et ne ferme jamais une position à cause de la météo.
- **Les seuils** sont dans `src/meteo_seuils.json`. Un test échoue si quelqu'un les modifie.
- **Page web** : une rubrique « Météo du marché » dans l'onglet Leçons.

Les filtres de sécurité, les stratégies et le portefeuille du bot sont inchangés. Le module n'a accès à aucun wallet et n'envoie aucun ordre.

## Mesuré : le passé (descriptif, ce n'est pas le test)

Les règles étaient écrites et publiées avant ce calcul. Je n'ai rien retouché ensuite.

| | Seuils de toute la période (avantageux) | Seuils des seuls jours précédents |
|---|---|---|
| Jours verts / rouges | 11 / 12 | 6 / 7 |
| Résultat moyen, jours verts | −27,3 % | −30,0 % |
| Résultat moyen, jours rouges | −28,1 % | −28,7 % |
| Écart | +0,8 point | −1,2 point |
| Probabilité d'un tel écart par hasard | 47 % | 53 % |
| A, stratégie actuelle | −0,021 SOL (32 ventes) | +0,059 SOL (18 ventes) |
| B, sans les jours rouges | −0,045 SOL (22 ventes) | +0,020 SOL (10 ventes) |
| A sans ses 5 meilleures ventes | −0,247 SOL | −0,144 SOL |
| B sans ses 5 meilleures ventes | −0,155 SOL | −0,058 SOL |
| Plus forte baisse (drawdown), A / B | −0,094 / −0,065 SOL | −0,087 / −0,045 SOL |

- **Aucune distinction visible entre jours verts et rouges.** B perd un peu moins sans ses meilleures ventes surtout parce qu'il achète moins.
- **Hausses manquées** : 59 des 193 jetons des jours rouges (31 %) ont doublé, contre 74 sur 209 (35 %) les jours verts. Un feu rouge fait donc rater presque autant de hausses.
- Ces totaux ne se comparent pas au résultat affiché du bot (+0,138 SOL sur 35 ventes pour la même période) : le rejeu utilise des frais plus durs, des prix à la minute et des limites réappliquées.

## Hypothèses et limites

- L'idée qu'un mauvais marché dure jusqu'au lendemain reste une hypothèse. Le passé ne la soutient pas.
- **Le test peut difficilement réussir.** Avec 12 jours par couleur, le hasard seul crée des écarts d'environ 30 points. Seul un effet énorme passerait ; un échec ne prouvera pas l'absence de petit effet.
- Les seuils (tiers, 8 jetons, 80 %, 5 points, 12 jours) sont des choix, pas des découvertes.
- Non reproduits dans A et B : les ventes déclenchées par copy.top, la réduction à 2 positions quand SOL chute et l'arrêt des mises si l'avantage mesuré est négatif.
- J'avais vu les moyennes par jour jusqu'au 28 décembre avant d'écrire les règles, mais pas le lien d'un jour au suivant.

## Le verdict

Il est rendu une seule fois, quand sont réunis 42 jours, 12 jours verts, 12 jours rouges et 100 signaux jugés. Les six conditions, dans `PROTOCOLE.md` (hypothèse 15), reprennent tes critères d'abandon. S'il en manque une, cette version est abandonnée. Si l'indice limite les pertes sans rendre le bot gagnant, il n'est pas proposé non plus.

## Vérifications

355 tests automatiques réussis, dont 26 nouveaux. Un mois a été rejoué en accéléré : chaque passage prend 0,03 s au plus. Cet essai a révélé un défaut (signal reçu juste à minuit), corrigé et couvert par un test. **Pas encore vérifié : le fonctionnement dans le vrai bot**, puisque rien n'est mis en service.
