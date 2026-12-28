"""Carnet d'erreurs : pannes, trous de surveillance, ventes tardives et pauses, gardés 30 jours et affichés
sur le site. On n'enregistre que le texte fixe du message et le type d'erreur : jamais d'URL ni de secret."""
from __future__ import annotations

import logging
import sqlite3
import threading
import time

from db import connect

KEEP_S = 30 * 86400
GAP_S = 90.0                  # plus de 90 s sans battement = trou de surveillance
LATE_STOP_POINTS = 10.0       # vente au stop 10 points sous le seuil prévu ou pire
REPEAT, REPEAT_WINDOW_S, ALERT_COOLDOWN_S = 3, 3600.0, 6 * 3600.0
SCHEMA = """
CREATE TABLE IF NOT EXISTS incidents (ts REAL NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL, value REAL);
CREATE INDEX IF NOT EXISTS incidents_ts ON incidents(ts);
CREATE TABLE IF NOT EXISTS heartbeat (id INTEGER PRIMARY KEY CHECK (id=1), ts REAL NOT NULL);
"""


class IncidentLog:
    def __init__(self, db_path: str = ":memory:", clock=time.time, on_repeat=None):
        self.db = connect(str(db_path), check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.clock, self.on_repeat = clock, on_repeat
        self._lock = threading.Lock()
        self._alerted: dict[tuple[str, str], float] = {}

    def add(self, kind: str, detail: str, value: float | None = None) -> None:
        now, detail = self.clock(), detail[:120]
        with self._lock:
            self.db.execute("INSERT INTO incidents VALUES (?,?,?,?)", (now, kind, detail, value))
            self.db.execute("DELETE FROM incidents WHERE ts<?", (now - KEEP_S,))
            self.db.commit()
            n = self.db.execute("SELECT COUNT(*) FROM incidents WHERE kind=? AND detail=? AND ts>=?",
                                (kind, detail, now - REPEAT_WINDOW_S)).fetchone()[0]
        key = (kind, detail)
        if (kind == "PANNE" and n >= REPEAT and self.on_repeat is not None
                and now - self._alerted.get(key, -1e18) >= ALERT_COOLDOWN_S):
            self._alerted[key] = now
            self.on_repeat(detail, n)

    def beat(self) -> float | None:
        """Battement de la surveillance. Retourne la durée du trou s'il y en a eu un."""
        now = self.clock()
        with self._lock:
            row = self.db.execute("SELECT ts FROM heartbeat WHERE id=1").fetchone()
            self.db.execute("INSERT OR REPLACE INTO heartbeat VALUES (1,?)", (now,))
            self.db.commit()
        gap = now - row[0] if row else 0.0
        if gap <= GAP_S:
            return None
        self.add("TROU", "Surveillance interrompue", round(gap, 1))
        return gap

    def report(self, days: float = 7.0) -> dict:
        since = self.clock() - days * 86400
        rows = self.db.execute("SELECT kind, detail, COUNT(*), MAX(ts), AVG(value), MAX(value) FROM incidents WHERE ts>=? "
                               "GROUP BY kind, detail ORDER BY MAX(ts) DESC LIMIT 20", (since,)).fetchall()
        return {"days": days, "items": [dict(zip(("kind", "detail", "n", "last", "avg", "max"), r)) for r in rows]}

    def close(self) -> None:
        self.db.close()


class IncidentHandler(logging.Handler):
    """Range chaque erreur journalisée dans le carnet, sans jamais faire échouer le bot."""

    def __init__(self, book: IncidentLog):
        super().__init__(logging.ERROR)
        self.book = book

    def emit(self, record: logging.LogRecord) -> None:
        try:
            kind = record.exc_info[0].__name__ if record.exc_info and record.exc_info[0] else ""
            text = str(record.msg).replace("%s", "un jeton").replace(" (ignoré)", "").replace(" (ignorée)", "").replace(" (ignorés)", "")
            self.book.add("PANNE", f"{text} [{kind}]" if kind else text)
        except (sqlite3.Error, ValueError):
            pass
