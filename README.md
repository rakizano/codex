# Audit & paper-trading meme coins Solana (sans abonnement)

**[Ouvrir l'interface](https://raw.githack.com/rakizano/codex/bot-data/index.html)** : résultats, prix en direct, analyse d'un jeton.

Bot modulaire de **filtrage défensif, simulation et aide à la décision** pour meme coins
Solana, reposant uniquement sur des APIs gratuites. Il fonctionne en **paper trading par
défaut** ; un mode d'exécution réelle existe mais exige une triple activation manuelle,
un wallet dédié et passe par des garde-fous non contournables (voir « Mode LIVE »).
Le plan détaillé des modules est dans [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

> Avertissement : la grande majorité des meme coins finissent en rug pull ou pump-and-dump,
> et une latence REST/WebSocket gratuite ne permet pas de rivaliser avec les bots
> professionnels. Rien ici n'est un conseil financier ; aucune rentabilité n'est démontrée.

## Architecture

```
découverte DexScreener (profils + boosts Solana)
   └─> RugDetector (asyncio.gather)
         ├─ DexScreener   liquidité, volume, achats/ventes        300 req/min
         ├─ RugCheck      autorités, LP, détenteurs, risques       30 req/min (prudence)
         ├─ GeckoTerminal validation croisée du prix, cache 60 s   10 req/min
         ├─ Jupiter       devis aller-retour SOL->jeton->SOL       /quote uniquement
         └─ RPC Solana    autorités mint/freeze on-chain           Helius 10 RPS -> Chainstack 25 RPS
   └─> filtres déterministes fail-closed (memecoin/filters.py) ── REJECT
   └─> signaux sociaux : liens déclarés, boosts payés, Reddit, X (optionnel) ── SOCIAL_REJECT
   └─> [optionnel] LLM local Ollama + Prompt 2 : ne peut qu'abaisser le verdict
   └─> PaperTrader SQLite : entrée simulée, suivi via devis de sortie, SL/TP/temps, coupe-circuit
```

| Chemin | Rôle |
|---|---|
| `src/config.py` | Réglages depuis l'environnement ; PAPER par défaut, slippage plafonné à 300 bps, URLs RPC masquées dans les logs |
| `src/fetchers/` | Clients `httpx` asynchrones : token bucket + backoff exponentiel (429/5xx, `Retry-After`) |
| `src/fetchers/rpc.py` | JSON-RPC en liste blanche de méthodes de lecture ; bascule automatique Helius → Chainstack |
| `src/filters/rug_detector.py` | Audit multi-sources ; lecture on-chain la plus pessimiste des autorités ; divergence de prix > 20 % signalée |
| `src/memecoin/filters.py` | Unique autorité de rejet (donnée inconnue = REJECT) + détection/confinement d'injection |
| `src/paper_trader.py` | Positions SQLite, ~1 % de frais par côté en plus des devis Jupiter, SL/TP/time-stop, coupe-circuit 24 h |
| `src/tx_builder.py` | **Inactif en PAPER.** Garde-fous communs : coupe-circuit, slippage ≤ 300 bps, mints valides, contrôle du résultat de simulation |
| `src/live/executor.py` | **Mode LIVE uniquement.** Devis → instructions Jupiter → pourboire Jito + `jitodontfront…` → signature → `simulateTransaction` → envoi Jito → confirmation |
| `src/social/` | Signaux sociaux : liens X/Telegram/site déclarés, boosts DexScreener, mentions Reddit (gratuit) et X (clé API optionnelle). Compteurs uniquement, jamais le texte des posts |
| `src/notify.py` | Alertes par issue GitHub ou Telegram (envoi seul, jeton d'accès jamais journalisé) |
| `src/strategy/postmortem.py` | Opportunités manquées : état à T0 contre résultat, taux par motif |
| `src/analyzer.py` | Analyseur Ollama (Prompt 2) ; JSON invalide ou injection détectée = pas d'entrée |
| `src/bot.py`, `scripts/run_bot.py` | Boucle principale et CLI |
| `scripts/fetch_token_audit.py` | Audit ponctuel sans dépendance (stdlib), utilisé par la Skill |
| `.claude/skills/memecoin-scanner/` | Skill `/memecoin-scanner <mint>`, invocation manuelle uniquement |
| `.claude/settings.json`, `.claude/hooks/guard-trading.sh` | Hook `PreToolUse` déterministe : bloque secrets et toute signature/envoi, fail-closed |
| `prompts/` | Prompt 1 (architecture), Prompt 2 (analyse CoT anti-injection) et Prompt 3 (prompt maître pour Claude) |

## Installation et utilisation

```bash
pip install -r requirements.txt            # httpx, solders (LIVE), pytest
# copiez env.example vers votre fichier d'environnement local, puis chargez-le dans le shell

python3 scripts/run_bot.py audit <MINT>    # audit + entrée simulée si tout passe
python3 scripts/run_bot.py scan            # un cycle de découverte sur les derniers profils/boosts
python3 scripts/run_bot.py monitor         # réévalue les positions ouvertes
python3 scripts/run_bot.py run             # boucle continue (scan + suivi + collecte de prix)
python3 scripts/run_bot.py report          # bilan : PnL net, taux de réussite, données collectées
python3 scripts/run_bot.py backtest        # rejoue vos réglages sur les prix collectés
python3 scripts/run_bot.py optimize        # meilleurs réglages, validés hors échantillon
python3 -m pytest -q                       # tous hors-ligne (APIs simulées)
```

Dans Claude Code : `/memecoin-scanner <MINT>`. Avec un autre agent (OpenCode, Cline, Aider…),
le corps du `SKILL.md` sert de procédure ; le hook est spécifique à Claude Code.

## Variables d'environnement

Toutes optionnelles ; gabarit commenté dans [`env.example`](env.example). Placez vos
valeurs dans votre environnement local, jamais dans le dépôt.

| Variable | Défaut | Effet |
|---|---|---|
| `EXECUTION_MODE` | `PAPER` | `LIVE` active l'exécution réelle si les deux variables suivantes sont aussi fournies |
| `LIVE_TRADING_CONFIRM` | — | Doit valoir exactement `I_UNDERSTAND_REAL_FUNDS_AT_RISK` |
| `SOLANA_KEYPAIR_PATH` | — | Keypair JSON (format `solana-keygen`) d'un wallet **dédié** |
| `LIVE_MAX_POSITION_SOL` | `0.05` | Taille maximale réelle par position (prime sur `POSITION_SIZE_SOL`) |
| `JITO_URL` | block engine mainnet | Point d'envoi des transactions |
| `HELIUS_RPC_URL`, `CHAINSTACK_RPC_URL` | — | Active la vérification on-chain des autorités (sinon RugCheck seul) |
| `BOT_DB_PATH` | `data/bot.sqlite3` | Journal SQLite (+ `_cache.sqlite3`) |
| `POSITION_SIZE_SOL` | `0.05` | Taille des positions simulées (identique au réel pour des frais réalistes) |
| `AUDIT_SIZE_SOL` | `0.5` | Taille du devis de test d'impact prix / honeypot |
| `JITO_TIP_LAMPORTS` | `100000` | Pourboire Jito par transaction (0,0001 SOL), borné 1 000 – 5 000 000 |
| Sorties : `STOP_LOSS_PCT`, `TP1_PCT`, `TP1_FRACTION`, `BREAKEVEN_AFTER_TP1`, `TRAIL_ACTIVATION_PCT`, `TRAILING_STOP_PCT`, `TAKE_PROFIT_PCT`, `MAX_HOLD_MINUTES` | −25, 40, 0,5, true, 40, 25, 300, 240 | Voir « Stratégie » ; `off` désactive TP1 ou le stop suiveur |
| Entrées : `MIN_PAIR_AGE_MIN`, `MAX_PAIR_AGE_MIN`, `MIN_PRICE_CHANGE_H1`, `MAX_PRICE_CHANGE_H1`, `MIN_BUY_SELL_RATIO_H1`, `MIN_TXNS_H1`, `MIN_VOLUME_LIQUIDITY_H1` | 30, 10080, −20, 300, 1,0, 30, 0 | Filtres de momentum après la sécurité |
| `SIZING_MODE`, `KELLY_MULTIPLIER`, `MAX_POSITION_SOL`, `PAPER_BANKROLL_SOL`, `MIN_TRADES_FOR_SIZING` | fixed, 0,25, 0,2, 1,0, 30 | Taille de position ; pause automatique si l'avantage mesuré est négatif |
| `REENTRY_COOLDOWN_H` | `24` | Délai avant de racheter un jeton clôturé en perte |
| `MONITOR_INTERVAL_S`, `TRACK_INTERVAL_S`, `TRACK_WINDOW_H` | 15, 60, 24 | Fréquence de suivi des positions et de collecte des prix |
| `DAILY_MAX_LOSS_SOL` | `0.10` | Coupe-circuit sur 24 h glissantes (10 % du capital simulé) |
| `SOURCE_CB_MAX_LOSSES` | `25` | Un moteur dont les 25 dernières ventes perdent au total est mis en pause 7 jours |
| `AUTRES_ENABLED` | `true` | Mesure des memecoins de Base et BNB (`src/autres.py`) : suivi des prix sur 24 h, aucun achat |
| `METEO_ENABLED` | `false` | Météo du marché (`src/meteo.py`) : jour vert, orange, rouge ou inconnu, et comparaison avec/sans achats les jours rouges. Mesure seule, aucun achat bloqué |
| `DEVIS_ENABLED` | `true` | Journal des devis Jupiter (`src/devis.py`) : heures, montants, prix affiché, slippage, impact, route, erreurs et délai depuis le signal, puis même devis 5, 15, 30 et 60 s après chaque vente. Mesure seule |
| `REJETS_ENABLED` | `true` | Suivi de tous les jetons écartés (`src/rejets.py`) : motifs, mesures et prix à 5 min, 15 min, 30 min, 1 h, 2 h, 6 h et 24 h. Mesure seule, aucun achat |
| `VIGIE_ENABLED` | `true` | Alarme gros porteurs (`src/vigie.py`) : lecture de la blockchain toutes les 5 s, mesure seule, ne vend jamais |
| `MAX_OPEN_POSITIONS` | `5` | Positions simultanées |
| `MIN_LIQUIDITY_USD`, `MIN_LP_LOCKED_PCT`, `MAX_TOP10_PCT`, `MAX_PRICE_IMPACT_PCT`, `MAX_ROUNDTRIP_LOSS_PCT` | 15000, 90, 25, 5, 10 | Seuils éliminatoires |
| `SOCIAL_ENABLED`, `REQUIRE_SOCIAL_LINK` | `true`, `true` | Active les signaux sociaux ; exige au moins un lien déclaré |
| `MAX_BOOSTS_ACTIVE` | `500` | Au-delà : hype achetée → rejet |
| `X_BEARER_TOKEN` | — | Active X (API officielle v2 ; la recherche exige en pratique un accès payant) |
| `MIN_X_MENTIONS_6H`, `MIN_X_UNIQUE_AUTHORS_RATIO` | `5`, `0.4` | Mentions minimales ; ratio comptes uniques / posts sous lequel on suspecte du shill |
| `OLLAMA_URL`, `OLLAMA_MODEL` | —, `qwen2.5:7b` | Active l'analyseur LLM local |
| `REQUIRE_LLM` | `false` | Si `true`, pas d'entrée sans avis LLM valide |

## Refonte quantitative (23/11/2026)

Entrées par vélocité (M5, accélération du volume, liquidité/capitalisation), sorties adaptatives ATR
(TP1 30 %, plancher +3 % net, stagnation, 120 min), moteur copy.top avec file de migration Pump.fun,
anti-rug renforcé (Top 10 réel, réseaux d'insiders), Shadow Ledger, coupe-circuits par moteur, filtre
macro SOL, backtest pessimiste et Walk-Forward ancré à 4 plis. Détails, état réel de chaque fonction et
limites : **[docs/REFONTE.md](docs/REFONTE.md)**. Les paramètres décrits plus bas sont ceux de la version
précédente (conservés en mode LIVE via `decide_legacy`).

## Stratégie : maximiser le gain, mesurer au lieu de deviner

### Sorties (laisser courir les gagnants, couper vite les perdants)
Les rendements des meme coins sont extrêmes : la plupart chutent, quelques-uns font ×3, ×10.
Un take-profit fixe à +60 % coupait justement ces rares gros gagnants. Désormais :

1. **Stop-loss** à −25 % (net de frais).
2. **TP1** : à +40 %, on vend 50 % — le trade est quasi remboursé.
3. **Stop au prix d'entrée** sur le reste : un gagnant ne peut plus redevenir perdant.
4. **Stop suiveur** : on sort si la valeur recule de 25 % depuis son plus haut.
5. **Take-profit final** à +300 %, **sortie temporelle** à 4 h.

Un essai réel a montré un stop à −25 % exécuté à −29 % : sur ces jetons le prix saute.
D'où une **surveillance rapide** : toutes les 5 s, une seule requête DexScreener couvre toutes
les positions ; celles qui approchent d'un seuil (stop, TP1, stop suiveur, TP final, à 5 points
près) sont aussitôt réévaluées par devis Jupiter, les autres toutes les 15 s. En LIVE, la vente partielle
porte sur la fraction correspondante du solde réel lu on-chain.

### Liste noire définitive (`src/liste_noire.py`)
Une adresse refusée pour un risque grave n'est plus jamais analysée ni achetée, même si le risque disparaît ensuite. Aucun réglage ne l'éteint.

| Risque | Décision |
|---|---|
| Autorité mint ou freeze active | Définitif |
| Token-2022 : délégué permanent, hook actif, non transférable, comptes gelés par défaut, mise en pause possible | Définitif |
| RugCheck « rugged » **et** pool sous 1 000 $ | Définitif |
| Token-2022 : taxe présente ou modifiable, hook ajoutable, extensions illisibles | Refus temporaire |
| Autre alerte RugCheck, liquidité ou volume insuffisant, jeton trop récent | Refus temporaire |

Chaque ligne garde l'adresse, la date, le motif, la source, les mesures, puis la preuve lue sur la blockchain.

### Entrées (après la sécurité)
Paire d'au moins 30 min (les premières minutes appartiennent aux snipers et bundlers),
pas de jeton déjà parabolique (> +300 %/h) ni en chute (< −20 %/h), plus d'achats que de
ventes sur 1 h, au moins 30 transactions/h. Pas de rachat d'un perdant pendant 24 h.

### Taille de position et arrêt automatique
`SIZING_MODE=kelly` ajuste la mise selon l'avantage mesuré (¼ de Kelly, plafonné). Quel que
soit le mode, après 30 trades, **un avantage négatif met les entrées en pause**
(`PAPER_ENTRY_BLOCKED:NEGATIVE_EDGE`) : le bot arrête de perdre de l'argent tout seul.

### Collecte, backtest, optimisation (le vrai levier)
Pendant `run`, le bot enregistre toutes les minutes le prix et la liquidité de **chaque jeton
sain** observé — y compris ceux qu'il n'a pas achetés. Ensuite :

```bash
python3 scripts/run_bot.py backtest   # vos réglages actuels rejoués sur ces trajectoires réelles
python3 scripts/run_bot.py optimize   # 6 561 combinaisons testées
```

`optimize` choisit les réglages sur les 70 % de jetons les plus anciens puis les **évalue
sur les 30 % les plus récents, jamais vus** — le seul chiffre honnête. Il affiche les lignes
à copier dans votre configuration (`env`) et un statut :
`RENTABLE_HORS_ECHANTILLON` ou `NON_RENTABLE_HORS_ECHANTILLON — ne passez pas en réel`.
Comptez au moins 2 à 3 jours de collecte (`PAS_ASSEZ_DE_DONNEES` avant) ; relancez
l'optimisation chaque semaine, le marché change.

Limites du backtest : prix DexScreener à la minute (pas un devis exécutable), MEV non
modélisé, coûts estimés (frais + pourboires + 2 × impact prix mesuré). Une liquidité sous
1 000 $ est comptée comme une perte totale.

### Méthode recommandée pour gagner le plus (ou perdre le moins)
1. `run` en PAPER 2 à 3 jours → `optimize`.
2. Statut rentable hors échantillon ? Appliquez les réglages proposés, continuez en PAPER
   1 semaine et vérifiez que `report` confirme (≥ 50 trades, PnL > 0).
3. Seulement alors : LIVE à 0,05 SOL. Après 30 trades réels positifs, `SIZING_MODE=kelly`.
4. Ré-optimisez chaque semaine ; si `report` passe en perte, retour en PAPER.

## Moteur 2 : Smart Money (Top Trader Tracker)

Le bot a deux moteurs indépendants, comparés en simulation :

| Moteur | Ce qu'il cherche | Étiquette des positions |
|---|---|---|
| 1 — Scan | nouveaux jetons + momentum (règles d'entrée) | `scan` |
| 2 — Smart Money | jetons achetés par plusieurs wallets rentables | `smart` |
| 2 bis — copy.top | confluence de top traders du classement PnL Pump.fun | `copytop` |
| Analyse croisée | jetons désignés par le scan ET un moteur smart (traités en priorité) | `both` |

**Comment il repère les meilleurs traders (gratuit, sans clé)** : il lit en boucle les 300 derniers
trades des pools en tendance (GeckoTerminal : wallet, achat/vente, montant USD, prix). Pour chaque
wallet il calcule le PnL réalisé par jeton (ventes − coût moyen de la part vendue). Est « smart » un wallet
avec ≥ 3 jetons revendus, ≥ 60 % de gagnants et ≥ 500 USD de gain ; les robots de volume/MEV (> 15 trades sur
un jeton) sont exclus. Vous pouvez ajouter des wallets à la main (`SMART_WALLETS`, ex. classement Pump.fun).

**Entrée** : au moins 2 wallets smart achètent (≥ 100 USD) le même jeton en 30 min, le prix n'a pas déjà pris
plus de +50 % depuis leur achat, puis **les mêmes filtres de sécurité** (fail-closed), le contrôle social et la
gestion des positions s'appliquent. Un achat smart ne force jamais une entrée.

**Suivi** : `python3 scripts/run_bot.py smart` affiche les meilleurs wallets et le « token tracker »
(wallets investis, multiple actuel et maximal depuis leur entrée, dernier achat — `null` si le prix est
indisponible, rien n'est inventé). `report` contient `by_source` : PnL et taux de réussite **par moteur**,
pour savoir lequel est réellement rentable.

**Signaux copy.top** (étiquette `copytop`) : toutes les minutes, le bot lit les alertes de confluence de
copy.top (serveur MCP public, gratuit, lecture seule — il ne passe aucun ordre) : au moins 3 top traders du
classement PnL Pump.fun ont acheté le même jeton, dont au moins 2 sont encore en position, depuis moins de
30 min. Seuls le mint et des nombres sont gardés (noms et textes = données de tiers). Le jeton passe ensuite
par les mêmes filtres de sécurité ; il est refusé s'il a déjà pris plus de +50 % de capitalisation depuis le
signal. Constat sur données réelles : la plupart de ces jetons sont encore sur la courbe de lancement
Pump.fun (pas de pool de liquidité) et sont donc rejetés par les filtres de sécurité.

Limites : l'historique se construit avec le temps (aucun wallet n'est « smart » au premier lancement) ;
seuls les pools interrogés sont visibles, donc un achat d'un wallet smart sur un jeton hors tendance est manqué.

## Signaux sociaux (X, Reddit, liens)

Appliqués seulement aux jetons qui ont passé les filtres on-chain, ils peuvent **empêcher**
une entrée, jamais la déclencher — la hype sociale est l'outil n°1 des pump-and-dump.

| Signal | Source | Coût | Effet |
|---|---|---|---|
| Aucun lien X/Telegram/Discord/site déclaré | DexScreener | gratuit | `NO_SOCIAL_LINKS` → rejet |
| Boosts payés > `MAX_BOOSTS_ACTIVE` | DexScreener | gratuit | `PAID_HYPE` → rejet |
| Lien X vers un post et non un compte | DexScreener | gratuit | `INFO_X_LINK_IS_POST` (information) |
| Beaucoup de posts Reddit par peu d'auteurs (24 h) | Reddit | gratuit | `REDDIT_SHILL_PATTERN` → rejet |
| Moins de `MIN_X_MENTIONS_6H` mentions (6 h) | X | clé API | `LOW_X_MENTIONS` → rejet |
| Ratio auteurs uniques / posts < 0,4 | X | clé API | `X_SHILL_PATTERN` → rejet |

Le texte des posts n'est jamais conservé ni envoyé au LLM : seuls des compteurs le sont
(un post est le vecteur idéal d'injection de prompt). Une source indisponible (quota, réseau,
pas de clé) n'est pas un motif de rejet. Résultats mis en cache 15 min par jeton.

**Activer X** : créez une app sur developer.x.com, copiez son « Bearer Token » dans
`X_BEARER_TOKEN`. Vérifiez le plan : la recherche de posts n'est en pratique pas incluse
dans l'accès gratuit. Le bot se limite à 4 requêtes/min pour ménager le quota.

## Lire le bilan (`report`)

| Champ | Sens |
|---|---|
| `verdict` | `PAS_ASSEZ_DE_DONNEES` sous 30 trades clôturés, puis `RENTABLE_EN_SIMULATION` / `PERDANT_EN_SIMULATION` |
| `win_rate_pct` | Part de trades gagnants |
| `breakeven_win_rate_theoretical_pct` | Taux de réussite minimal avec vos SL/TP (29,4 % pour −25/+60) |
| `breakeven_win_rate_observed_pct` | Même calcul avec vos gains/pertes moyens réels (stops glissés compris) : **le chiffre à battre** |
| `roundtrip_cost_pct` | Coût d'un achat + revente à prix constant (frais + 2 pourboires) : 2,39 % à 0,05 SOL |
| `exit_reasons` | Répartition TAKE_PROFIT / STOP_LOSS / TIME_STOP / NO_EXIT_ROUTE |

Règle simple : passez en réel seulement si `win_rate_pct` dépasse nettement
`breakeven_win_rate_observed_pct` sur au moins 50 trades.

## Filtres éliminatoires

Autorité mint/freeze active (RugCheck **ou** on-chain) · liquidité insuffisante · LP verrouillée
insuffisante · concentration du top 10 hors réserves AMM · aucune route de revente Jupiter
(honeypot) · impact prix excessif · perte aller-retour > seuil (taxe cachée) · risque « danger »
RugCheck · divergence de prix DexScreener/GeckoTerminal > 20 % · injection détectée dans les
métadonnées · toute donnée manquante.

## Essai réel (22/11/2026)

`scan` sur les 40 derniers profils/boosts Solana de DexScreener : 34 `REJECT`
(liquidité faible ou inconnue — jetons encore sur la courbe pump.fun —, risque « danger »
RugCheck, concentration, honeypot/taxe cachée jusqu'à 92 % de perte aller-retour),
6 passent les filtres, 5 positions simulées ouvertes (plafond `MAX_OPEN_POSITIONS`).
BONK est rejeté (LP verrouillée à 22 % pondérée par la liquidité, top 10 à 36 %) :
les seuils visent les jeunes meme coins, pas les jetons établis.

Essai de 25 min de la stratégie v0.3 (`run`) : 47 jetons audités, 40 rejets de sécurité,
5 rejets de momentum (paires de 22 à 89 jours, pression vendeuse), 2 entrées simulées ;
1 stop-loss à −29 % (stop à −25 % glissé de 4 points malgré un suivi à 15 s), 1 position
ouverte à −6 %. 7 jetons sains suivis (146 instantanés) : `backtest` et `optimize`
fonctionnent mais répondent `PAS_ASSEZ_DE_DONNEES` — il faut plusieurs jours de collecte.

## Interface web

https://raw.githack.com/rakizano/codex/bot-data/index.html

Positions et prix en direct, résultats ramenés à 100 € confiés au bot (aucun argent engagé), analyse d'un jeton avec ses annonces
(DexScreener, RugCheck, puis Claude en un clic), gagnants ratés, règles à l'essai. `…/index.html#<adresse>` ouvre
directement un jeton. Sur téléphone : *Partager → Sur l'écran d'accueil*. Rien à installer. Les données viennent de la branche `bot-data`, republiée toutes les 10 min par
`paper-test` et à chaque modification de l'interface par `dashboard` ; elles sont publiques, comme le dépôt.
raw.githack.com est un service tiers gratuit. Pour s'en passer : *Settings → Pages → Deploy from a branch →
`bot-data`*, puis https://rakizano.github.io/codex/.

## Social, réexamen et apprentissage

- **Social** (`src/social/pulse.py`) : pour chaque jeton sain, le bot enregistre les annonces payées et leur date
  (profil, publicité, reprise par la communauté, boosts), la taille, la croissance et l'activité du groupe Telegram, et
  les comptes X/Telegram déjà utilisés par un autre jeton. À la place de X (payant, `X_BEARER_TOKEN`), il compte aussi les
  messages Bluesky citant l'adresse du jeton et note s'il est en direct sur Pump.fun. Ces mesures ne décident d'aucun
  achat ; l'apprentissage peut tester les mentions. Études et échecs : `docs/recherche-long-terme/`.
- **Réexamen** (`src/strategy/recheck.py`) : un jeton sain écarté pour une raison passagère est revu chaque minute
  pendant 6 h, avec les mêmes règles et un audit de sécurité complet avant toute entrée.
- **Apprentissage** (`src/strategy/learner.py`, PAPER seulement) : au plus une règle proposée par semaine, jugée sur des
  jetons apparus après sa création, adoptée seulement si elle gagne sur au moins 50 achats, retirée si elle reperd.
  Les filtres de sécurité n'en font pas partie. État : `python3 scripts/run_bot.py learn`.

Mesuré sur 570 jetons (22 nov.-27 déc. 2026), aller-retour avec coûts : un jeton annoncé depuis moins de 15 min double
bien plus souvent, mais acheter tous ces jetons perd quand même. Les règles choisies sur les 60 % les plus anciens
ont perdu sur la suite, d'où la preuve exigée sur des jetons nouveaux.

## Alertes et post-mortem

**Alertes par GitHub (rien à configurer)** : le workflow `paper-test` crée une issue « 🔔 Alertes memecoins » et la
commente quand un jeton passe tous les filtres ou quand des hausses ont été manquées. GitHub vous notifie par mail
ou dans son application mobile, selon vos réglages. Fermer l'issue coupe les alertes. Dépôt public : issue publique.

**Alertes Telegram (optionnel, remplace GitHub)** : ajoute les ventes simulées. Le bot n'obéit à aucun message reçu.

1. Dans Telegram, écrivez à `@BotFather` → `/newbot`, et gardez le jeton d'accès pour vous.
2. Envoyez un message à votre nouveau bot, puis ouvrez `https://api.telegram.org/bot<JETON>/getUpdates` :
   votre identifiant est `chat.id`.
3. Renseignez `TELEGRAM_BOT_TOKEN` et `TELEGRAM_CHAT_ID` dans votre environnement local, ou comme secrets du
   dépôt pour GitHub Actions (*Settings → Secrets and variables → Actions → Secrets*).
4. Vérifiez avec `python3 scripts/run_bot.py test-alert`.

**Post-mortem** :

```bash
python3 scripts/run_bot.py postmortem          # tous les jetons sains écartés, taux de ratés par motif
python3 scripts/run_bot.py postmortem <MINT>   # pourquoi n'est-on pas entré sur ce jeton ?
```

Chaque fiche sépare `t0` (connu au moment du rejet) de `outcome` (connu après coup). `MANQUE` = le prix a atteint
x2 (`POSTMORTEM_TARGET_X`) en 24 h sans toucher d'abord le stop le plus large ; `MONTEE_APRES_STOP` = le stop aurait
vendu avant. Aucune conclusion n'est donnée sous 30 cas par motif, et aucun seuil n'est modifié automatiquement.
Les rejets de sécurité ne sont pas suivis en prix.

**Prompt maître** : [`prompts/03_prompt_maitre.md`](prompts/03_prompt_maitre.md), à coller dans un Projet Claude
pour l'analyse manuelle (opportunité, avocat du diable, post-mortem).

## Phase de test sans serveur (gratuit)

Pas besoin de louer un VPS pour la phase de test : le bot reste en PAPER (aucun wallet, aucune clé).

**Option 1 — votre ordinateur (recommandé, 0 €, continu)**
- Windows : double-cliquez `scripts\start_paper.bat` (installe tout au premier lancement, redémarre seul).
  Désactivez la mise en veille pendant le test.
- macOS / Linux : `bash scripts/start_paper.sh` (empêche la veille, redémarre seul ; Ctrl+C pour arrêter).
- Bilan à tout moment : `python3 scripts/run_bot.py report` puis `optimize` après 2–3 jours.

**Option 2 — GitHub Actions (0 €, rien à garder allumé)**
Le workflow `.github/workflows/paper-test.yml` lance le bot toutes les 6 h sur les machines de GitHub,
conserve la base de données entre les exécutions et affiche le bilan + l'optimiseur dans
*Actions → paper-test → (exécution) → Summary*. Premier lancement : *Actions → paper-test → Run workflow*.
- Dépôt **privé** : 2 000 min/mois offertes → 4 × 15 min par jour (échantillonnage, données plus lentes à venir).
- Dépôt **public** : minutes illimitées → 4 × 5 h 50 par jour, quasi continu. Le code ne contient aucun secret,
  mais il devient visible de tous.
- Durée forçable via la variable de dépôt `PAPER_RUN_MINUTES` (Settings → Secrets and variables → Actions → Variables).

Le VPS ne devient utile qu'en mode LIVE, quand le bot doit tourner 24 h/24 avec votre wallet.

## Mode LIVE (fonds réels)

À n'activer qu'après plusieurs jours de paper trading dont le bilan (`report`) vous convient.

1. Créez un wallet **dédié** (`solana-keygen new -o ~/wallets/memebot.json`) et
   approvisionnez-le avec une somme que vous acceptez de perdre entièrement.
2. Configurez un RPC (`HELIUS_RPC_URL`) : il est obligatoire en LIVE.
3. Exportez `EXECUTION_MODE=LIVE`, `LIVE_TRADING_CONFIRM=I_UNDERSTAND_REAL_FUNDS_AT_RISK`
   et `SOLANA_KEYPAIR_PATH`, puis lancez `python3 scripts/run_bot.py audit <MINT>` sur un
   jeton liquide pour un premier achat de `LIVE_MAX_POSITION_SOL`.

Garde-fous appliqués à **chaque** transaction : coupe-circuit journalier, slippage ≤ 300 bps,
taille ≤ `LIVE_MAX_POSITION_SOL`, devis de revente obligatoire, `simulateTransaction` sans
erreur avant envoi, pourboire Jito et compte `jitodontfront…` (atténuation du sandwich),
confirmation on-chain suivie. Une vente échouée laisse la position ouverte et est retentée.
La clé privée n'est ni journalisée ni transmise à un LLM ; dans Claude Code, le hook empêche
l'agent de lire le keypair et de fournir lui-même la phrase de confirmation.

## Limites connues

- Les devis Jupiter servent de prix de sortie : c'est réaliste pour la liquidité, mais
  n'inclut ni MEV ni latence d'exécution réelle. Les résultats simulés sont optimistes.
- Les noms de champs RugCheck/DexScreener peuvent évoluer ; un champ disparu provoque
  un rejet (fail-closed), pas une entrée.
- Le mode LIVE est testé de bout en bout contre des APIs simulées (transaction réellement
  signée et vérifiée), mais n'a jamais été exécuté sur mainnet par l'auteur du code :
  commencez avec la taille minimale et surveillez les premières transactions.
- La position comptable en LIVE est estimée à partir du devis Jupiter, pas du montant
  exact reçu ; la vente utilise en revanche le solde réel lu on-chain.
