"""Alertes Telegram (envoi seul, optionnel). Le bot n'écoute aucune commande.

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
MAX_LEN = 4000          # limite Telegram : 4096
MAX_RETRY_AFTER_S = 30


class TelegramNotifier:
    def __init__(self, token: str | None, chat_id: str | None, client: httpx.AsyncClient, sleep=asyncio.sleep):
        self.enabled = bool(token and chat_id)
        if self.enabled and not TOKEN_RE.fullmatch(token):
            log.warning("TELEGRAM_BOT_TOKEN mal formé : alertes désactivées")
            self.enabled = False
        self._token, self._chat_id, self._client, self._sleep = token, chat_id, client, sleep
        self._tasks: set[asyncio.Task] = set()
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
        "À vérifier à la main : bundles et clusters (Bubblemaps), non mesurés par le bot.",
        f"https://dexscreener.com/solana/{mint}",
        f"https://rugcheck.xyz/tokens/{mint}",
        "Pas un conseil financier : passer les filtres n'exclut pas un rug.",
    ])


def exit_message(event: dict, live: bool) -> str:
    kind = "Vente partielle" if event["action"] == "SELL_PARTIAL" else "Clôture"
    pnl = event.get("pnl_sol")
    amount = f"PnL {pnl:+.4f} SOL" if pnl is not None else f"{event.get('proceeds_sol') or 0:.4f} SOL encaissés"
    return f"{'💰 RÉEL' if live else '📄 Simulé'} · {kind} #{event['id']} ({event['reason']}) : {amount}\n{event['mint']}"
