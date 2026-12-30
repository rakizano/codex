# Pourquoi le bot rate des hausses : rapport du 30 décembre 2026

**La météo échoue parce que ces jetons ne bougent presque pas ensemble. Le bot perd surtout à cause des frais, et non parce qu'il oublie des jetons.** Aucune amélioration rentable n'est prouvée. Une piste reste ouverte : apprendre le bon moment d'achat.

## L'entonnoir (22 novembre au 30 décembre)

| Étape | Jetons |
|---|---|
| Analysés | 15 015 |
| Écartés avant analyse complète (signal copy.top insuffisant) | 6 881 |
| Refusés pour la sécurité au premier regard | 5 129 |
| Données absentes, presque toujours pas encore de vrai marché | 2 401 |
| Sains | 604 |
| Achetables | 37 jetons, 42 signaux |

Un jeton refusé au premier regard peut devenir sain plus tard ; les 604 en comprennent.

**Les critères d'achat cachent-ils de bons jetons ?** Résultat net avec les règles de vente actuelles :

| Jetons sains | Nombre | Doublent en 24 h | Net moyen |
|---|---|---|---|
| Tous | 604 | 30 % | −8,1 % |
| Achetables dès le premier regard | 26 | 27 % | +0,8 % (−21 % sans les 5 meilleurs) |
| Écartés : trop jeunes | 285 | 33 % | −11,3 % |
| Écartés : volume qui ralentit | 264 | 30 % | −7,5 % |
| Écartés : hausse déjà trop forte | 106 | 37 % | −2,0 % |
| Écartés : peu d'échanges | 38 | 21 % | −0,2 % |

**Non.** Aucun critère, une fois levé, ne donne un groupe gagnant. Beaucoup de jetons doublent, mais les autres font perdre davantage.

**Le bot revoit-il les jetons qui s'améliorent ?** Oui, depuis le 27 décembre. Sur 28 jetons suivis, 5 ont rempli les critères plus tard : 3 ont été retenus et 2 refusés pour la sécurité.

## Pourquoi la météo échoue

- **Horizon trop long ?** Non. J'ai testé 15, 30, 60, 120 et 240 minutes avec huit mesures : largeur, hausse après frais, médiane, dispersion, concentration, transitions, jetons jeunes, acheteurs. Le lien le plus fort est 0,09, alors que le hasard seul monte à 0,21. Il s'inverse ensuite sur la période d'examen.
- **La cause :** deux jetons repérés à moins de 15 minutes d'écart n'ont pas des résultats semblables. Il n'y a presque pas de météo commune à prévoir.
- **Classer au lieu de bloquer :** peu d'effet possible, car le bot a presque toujours une place libre (42 signaux, 40 achats).
- **Pas jugé :** la mesure des acheteurs et vendeurs, faute de relevés avant le 27 décembre.

## Ce qui fait perdre

| Achat de tous les jetons sains, ventes actuelles | Net moyen |
|---|---|
| Sans aucun frais (théorique) | −0,3 % |
| 2,25 % par côté, tout compris | −5,2 % |
| Coûts prudents de mes essais | −8,1 % |

Avant frais, le jeu est nul. Pour gagner, une méthode doit apporter plus de 5 points par achat. Aucune ne l'a encore fait.

## Fragilité du résultat affiché

Le gain du bot est de +0,094 SOL sur 40 ventes. La vente n° 20 rapporte à elle seule +0,115 SOL. Elle a été fermée **une minute avant une chute de 98 %**. Rejouée sur des prix relevés chaque minute, elle perd 55 %. Sans elle, le bot est en perte.

Pour les autres ventes, le rejeu est proche : écart médian de 1,5 point. Il ne reproduit toujours pas les ventes déclenchées par copy.top, la réduction à 2 positions quand SOL chute, ni l'arrêt des mises.

## Solutions essayées

1. **Météo dynamique :** échec, expliqué ci-dessus.
2. **Rattraper les jetons rejetés faute de données :** 129 ont eu un vrai marché ensuite sans être revus. Un achat 30 minutes après aurait perdu 12,1 % en moyenne (63 jetons lisibles, sans contrôle de sécurité possible). J'avais écrit ce rattrapage ; je l'ai retiré.
3. **Apprendre le bon moment :** la méthode est prête, avec deux modèles simples dont un sous River. Ma première version était défectueuse : elle ne retrouvait pas un signal caché exprès. La version corrigée le retrouve s'il est assez net. Il n'y a que 27 jetons utilisables ; il en faut 300.
4. **Suivre tous les rejets, sécurité comprise :** module écrit et testé (`src/rejets.py`). Aujourd'hui, on ignore ce que deviennent les jetons refusés pour la sécurité. Il ne peut rien acheter.

## Pas fait

- **Nouvelles sources, plateformes et phénomènes viraux.** Élargir ne sert à rien tant qu'aucun tri ne gagne : les jetons ajoutés perdraient aussi. Les mentions sociales ont déjà échoué deux fois (essais 7 et 8).
- **Optuna et MLflow :** étudiés et écartés pour l'instant, raisons dans `REGISTRE.md`.
- **Les études citées :** j'ai retrouvé la référence de [celle de 2022](https://ouci.dntb.gov.ua/works/42oXYwwl), pas son contenu. Je n'ai pas retrouvé celles de 2025 et 2026.

## Hypothèses et limites

- Les prix sont relevés chaque minute : une chute entre deux relevés est mal vue.
- Tous ces jetons ont déjà servi à d'autres essais.
- Un échec n'exclut pas un effet faible, que ces données ne peuvent pas montrer.
- DexScreener ne montre plus certains jetons morts : le nombre de marchés apparus après un rejet est un minimum.
