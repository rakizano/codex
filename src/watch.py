"""Surveillance des positions, indépendante du reste : l'analyse de nouveaux jetons (parfois plus d'une
minute) ne retarde plus une vente. PAPER comme LIVE : mêmes décisions qu'avant, seulement plus tôt."""
from __future__ import annotations

import asyncio
import logging
import sqlite3
import sys
import threading
import time
from pathlib import Path

log = logging.getLogger("bot")
BEAT_EVERY_S = 30.0
SRC = Path(__file__).resolve().parent


class FreezeDetector:
    """Un calcul trop long fige tout le bot, ventes comprises. Ce fil séparé le voit et note quel code
    en est la cause, avec la durée du blocage."""

    def __init__(self, book, limit_s: float = 10.0, every_s: float = 1.0):
        self.book, self.limit_s, self.every_s = book, limit_s, every_s
        self._alive, self._main, self._stop = time.monotonic(), threading.get_ident(), threading.Event()
        threading.Thread(target=self._watch, daemon=True).start()

    async def pulse(self) -> None:
        while True:
            self._alive = time.monotonic()
            await asyncio.sleep(self.every_s)

    def _where(self) -> str:
        frame = sys._current_frames().get(self._main)
        while frame is not None:                           # la fonction du bot la plus profonde
            path = Path(frame.f_code.co_filename)
            if SRC in path.parents:
                return f"{path.name} {frame.f_code.co_name}"
            frame = frame.f_back
        return "inconnu"

    def _watch(self) -> None:
        where, since = None, 0.0
        while not self._stop.wait(self.every_s):
            late = time.monotonic() - self._alive
            if late >= self.limit_s:
                where, since = where or self._where(), max(since, late)
            elif where:
                try:
                    self.book.add("BLOCAGE", where, round(since, 1))
                except sqlite3.Error:
                    pass
                where, since = None, 0.0

    def stop(self) -> None:
        self._stop.set()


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
