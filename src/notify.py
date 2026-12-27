"""Alertes (envoi seul) : issue GitHub, sans configuration, ou Telegram. Le bot n'écoute aucune commande.

Une alerte ne contient que des nombres, le mint et le symbole assaini : jamais de texte
fourni par le créateur du jeton. L'URL de l'API Telegram contient le jeton d'accès : elle ne
doit donc jamais être journalisée (ni par ce module, ni par httpx).
"""
from __future__ import annotations

import asyncio
import logging
import re

import httpx

log = logging.getLogger(__name__)
TOKEN_RE = re.compile(r"\d+:[A-Za-z0-9_-]{20,}")
REPO_RE = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")
MAX_LEN = 4000          # limite Telegram : 4096
MAX_RETRY_AFTER_S = 30


class Notifier:
    """Base : désactivé, n'envoie rien. `verbose` : envoyer aussi les ventes simulées."""
    verbose = True

    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self._tasks: set[asyncio.Task] = set()

    async def start(self) -> None:
        """Préparation au lancement de la boucle."""

    async def send(self, text: str) -> bool:
        return False

    def push(self, text: str) -> None:
        """Envoi en arrière-plan : une alerte lente ne doit jamais retarder une sortie de position."""
        if not self.enabled:
            return
        task = asyncio.create_task(self.send(text))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def flush(self) -> None:
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)


class TelegramNotifier(Notifier):
    def __init__(self, token: str | None, chat_id: str | None, client: httpx.AsyncClient, sleep=asyncio.sleep):
        super().__init__(bool(token and chat_id))
        if self.enabled and not TOKEN_RE.fullmatch(token):
            log.warning("TELEGRAM_BOT_TOKEN mal formé : alertes désactivées")
            self.enabled = False
        self._token, self._chat_id, self._client, self._sleep = token, chat_id, client, sleep
        if self.enabled:
            # httpx journalise l'URL complète (donc le jeton) au niveau INFO, y compris avec --verbose.
            logging.getLogger("httpx").setLevel(logging.WARNING)

    async def send(self, text: str) -> bool:
        """Envoie et indique le succès. Ne lève jamais d'erreur réseau."""
        if not self.enabled:
            return False
        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        body = {"chat_id": self._chat_id, "text": text[:MAX_LEN], "link_preview_options": {"is_disabled": True}}
        for attempt in range(2):
            try:
                r = await self._client.post(url, json=body, timeout=10)
            except httpx.HTTPError as e:
                log.warning("alerte Telegram non envoyée : %s", type(e).__name__)
                return False
            if r.status_code == 200:
                return True
            if r.status_code == 429 and attempt == 0:
                try:
                    wait = float(r.json()["parameters"]["retry_after"])
                except (ValueError, KeyError, TypeError):
                    wait = 5.0
                await self._sleep(min(wait, MAX_RETRY_AFTER_S))
                continue
            log.warning("alerte Telegram refusée : HTTP %d", r.status_code)
            return False
        return False


class GitHubNotifier(Notifier):
    """Commente une issue unique du dépôt : GitHub prévient le propriétaire par mail ou sur son téléphone.
    Dans GitHub Actions, le jeton est fourni automatiquement. Fermer l'issue coupe les alertes."""
    verbose = False                    # une notification par vente simulée serait du bruit
    TITLE = "🔔 Alertes memecoins"
    MAX_COMMENTS = 2000                # GitHub en accepte 2 500 par issue

    def __init__(self, token: str | None, repo: str | None, client: httpx.AsyncClient):
        super().__init__(bool(token and repo and REPO_RE.fullmatch(repo)))
        self._token, self._repo, self._client = token, repo, client
        self._lock = asyncio.Lock()    # deux alertes simultanées ne doivent pas créer deux issues

    async def _call(self, method: str, path: str, **kw):
        r = await self._client.request(method, f"https://api.github.com/repos/{self._repo}/{path}", timeout=15,
                                       headers={"Authorization": f"Bearer {self._token}",
                                                "Accept": "application/vnd.github+json"}, **kw)
        r.raise_for_status()
        return r.json()

    async def _issue(self) -> int | None:
        """Numéro de l'issue d'alertes (créée au besoin), ou None si l'utilisateur l'a fermée."""
        found = await self._call("GET", "issues", params={"creator": "github-actions[bot]", "state": "all",
                                                           "sort": "created", "direction": "desc", "per_page": 100})
        last = next((i for i in found if i.get("title") == self.TITLE and "pull_request" not in i), None)
        if last is not None and last["state"] != "open":
            return None
        if last is not None and last["comments"] < self.MAX_COMMENTS:
            return last["number"]
        owner = self._repo.split("/")[0]
        body = (f"@{owner} Le bot écrira ici quand un jeton passe tous ses filtres, et quand il a manqué une forte "
                "hausse. Il n'achète rien : tout est simulé.\n\nPour arrêter les alertes, fermez cette issue. "
                "Pour les reprendre, rouvrez-la.\n\nPas un conseil financier.")
        return (await self._call("POST", "issues", json={"title": self.TITLE, "body": body}))["number"]

    async def start(self) -> None:
        """Crée l'issue dès le lancement : la recevoir prouve que les alertes fonctionnent."""
        if self.enabled:
            await self._guard(self._issue)

    async def send(self, text: str) -> bool:
        async def post():
            number = await self._issue()
            if number is not None:
                await self._call("POST", f"issues/{number}/comments", json={"body": text[:MAX_LEN]})
            return number is not None
        return self.enabled and bool(await self._guard(post))

    async def _guard(self, fn):
        async with self._lock:
            try:
                return await fn()
            except httpx.HTTPStatusError as e:
                log.warning("alerte GitHub refusée : HTTP %d", e.response.status_code)
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
                log.warning("alerte GitHub non envoyée : %s", type(e).__name__)
        return None


def build_notifier(settings, client: httpx.AsyncClient) -> Notifier:
    """Telegram s'il est configuré, sinon GitHub si le jeton est fourni, sinon rien."""
    tg = TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id, client)
    return tg if tg.enabled else GitHubNotifier(settings.alerts_github_token, settings.alerts_github_repo, client)


INTERFACE = "https://raw.githack.com/rakizano/codex/bot-data/index.html"


def learning_message(change: dict) -> str:
    title = {"TESTING": "Nouvelle règle à l'essai", "PROMOTED": "Règle adoptée par le bot (sans argent réel)",
             "RETIRED": "Règle abandonnée"}[change["status"]]
    social = {"fresh": " Annonce de moins de 15 min.", "community": " Groupe Telegram de 200 membres ou plus.",
              "clean": " Comptes sociaux jamais réutilisés."}.get(change["params"].get("social"), "")
    st, p = change["stats"], change["params"]
    lines = [f"🧠 {title} (n° {change['id']})", change["note"] or "",
             f"Jetons de {p['min_age']:g} min à {p['max_age'] / 60:g} h, stop -{p['stop']:g} %, objectif +{p['tp']:g} %, "
             f"{p['hold']:g} min au plus.{social}"]
    if st.get("n"):
        lines.append(f"Sur {st['n']} jetons nouveaux : {st['avg_pct']:+.1f} % par achat, coûts déduits.")
    return "\n".join([*lines, INTERFACE])


def _num(v, fmt: str, suffix: str = "") -> str:
    return f"{v:{fmt}}{suffix}" if isinstance(v, (int, float)) else "inconnu"


def entry_message(mint: str, symbol: str | None, final: str, source: str, metrics, obs: dict,
                  size: dict | None) -> str:
    if final.startswith("LIVE_"):
        head = f"ACHAT RÉEL ({final})"
    elif size:
        head = f"Filtres passés, achat SIMULÉ de {size['size_sol']} SOL"
    else:
        head = f"Filtres passés, aucune position ({final.partition(':')[2] or final})"
    return "\n".join([
        f"🔎 {symbol or 'Jeton'} · {head}",
        mint,
        f"Moteur : {source}",
        f"Âge {_num(obs.get('pair_age_min'), '.0f', ' min')} · capi {_num(obs.get('mcap_usd'), ',.0f', ' $')}"
        f" · liquidité {_num(metrics.liquidity_usd, ',.0f', ' $')}",
        f"1 h : prix {_num(obs.get('price_change_h1'), '+.0f', ' %')} · volume {_num(obs.get('volume_h1_usd'), ',.0f', ' $')}",
        f"Top 10 {_num(metrics.top10_holders_pct, '.1f', ' %')} · LP verrouillée {_num(metrics.lp_locked_pct, '.0f', ' %')}"
        f" · score RugCheck {_num(obs.get('rugcheck_score_normalised'), '.0f', '/100')} (bas = mieux)",
        f"Voir et vérifier : {INTERFACE}#{mint}",
        "À vérifier à la main : bundles et clusters (Bubblemaps), non mesurés par le bot.",
        *([f"https://pump.fun/coin/{mint}"] if mint.endswith("pump") else []),
        f"https://dexscreener.com/solana/{mint}",
        f"https://gmgn.ai/sol/token/{mint}",
        f"https://rugcheck.xyz/tokens/{mint}",
        "Pas un conseil financier : passer les filtres n'exclut pas un rug.",
    ])


def exit_message(event: dict, live: bool) -> str:
    kind = "Vente partielle" if event["action"] == "SELL_PARTIAL" else "Clôture"
    pnl = event.get("pnl_sol")
    amount = f"PnL {pnl:+.4f} SOL" if pnl is not None else f"{event.get('proceeds_sol') or 0:.4f} SOL encaissés"
    return f"{'💰 RÉEL' if live else '📄 Simulé'} · {kind} #{event['id']} ({event['reason']}) : {amount}\n{event['mint']}"
