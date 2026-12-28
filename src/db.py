"""Connexion SQLite commune à tous les modules du bot.

Mode WAL : une longue lecture (copie de la base pour l'interface, apprentissage) ne bloque plus les
écritures du bot. En mode classique, une copie de plus de 5 s le faisait planter (« database is locked »).
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

BUSY_TIMEOUT_S = 30.0


def connect(path: str | Path, **kw) -> sqlite3.Connection:
    db = sqlite3.connect(str(path), timeout=BUSY_TIMEOUT_S, **kw)
    if str(path) != ":memory:":
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=NORMAL")
    return db
