"""Surveillance des positions, indépendante du reste : l'analyse de nouveaux jetons (parfois plus d'une
minute) ne retarde plus une vente. PAPER comme LIVE : mêmes décisions qu'avant, seulement plus tôt."""
from __future__ import annotations

import asyncio
import logging
import time

log = logging.getLogger("bot")
BEAT_EVERY_S = 30.0


async def watch_positions(bot, clock=time.monotonic) -> None:
    """Toutes les `fast_check_interval_s` : contrôle rapide ; toutes les `monitor_interval_s` : contrôle complet."""
    next_full = next_beat = 0.0
    while True:
        now = clock()
        try:
            if now >= next_beat:
                bot.incidents.beat()
                next_beat = now + BEAT_EVERY_S
            if now >= next_full:
                next_full = now + bot.s.monitor_interval_s
                await bot.monitor_once()
            else:
                await bot.fast_watch_once()
            bot.check_brakes()
        except Exception:
            log.exception("suivi des positions en échec (nouvel essai au prochain passage)")
        await asyncio.sleep(max(0.01, bot.s.fast_check_interval_s))
