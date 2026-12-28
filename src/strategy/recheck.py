"""File de réexamen : un jeton SAIN écarté pour une raison passagère (trop récent, volume en pause…)
est revu chaque minute pendant 6 h, au lieu d'être oublié après un seul regard.

Aucun filtre n'est assoupli : les mêmes règles s'appliquent au moment du réexamen, puis l'audit de
sécurité COMPLET est refait avant toute entrée. Le relevé vient d'un appel DexScreener groupé.
"""
from __future__ import annotations

import json
import time

from db import connect

TTL_S = 6 * 3600
AUDIT_COOLDOWN_S = 15 * 60
TICK_EVERY_S = 300
SCHEMA = """
CREATE TABLE IF NOT EXISTS recheck (
  mint TEXT PRIMARY KEY, added REAL NOT NULL, reasons TEXT NOT NULL,
  audited REAL NOT NULL DEFAULT 0, ticked REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ticks (ts REAL NOT NULL, mint TEXT NOT NULL, features TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ticks_mint ON ticks(mint, ts);
"""
# Une paire trop vieille ne rajeunit pas ; un ratio liquidité/capitalisation anormal est structurel.
PERMANENT = ("PAIR_TOO_OLD", "ABNORMAL_LIQ_MCAP_RATIO")


class RecheckQueue:
    def __init__(self, db_path: str = ":memory:", max_size: int = 90, clock=time.time):
        self.db = connect(str(db_path))
        self.db.executescript(SCHEMA)
        self.max_size, self.clock = max_size, clock

    def add(self, mint: str, reasons: list[str]) -> bool:
        """Conserve la date du premier rejet : un jeton ne reste jamais plus de 6 h dans la file."""
        if not reasons or any(r.startswith(PERMANENT) for r in reasons):
            return False
        self.db.execute("INSERT OR IGNORE INTO recheck (mint, added, reasons) VALUES (?,?,?)",
                        (mint, self.clock(), json.dumps(reasons)))
        self.db.execute("DELETE FROM recheck WHERE mint NOT IN "
                        "(SELECT mint FROM recheck ORDER BY added DESC LIMIT ?)", (self.max_size,))
        self.db.commit()
        return True

    def waiting(self) -> list[str]:
        self.db.execute("DELETE FROM recheck WHERE added<?", (self.clock() - TTL_S,))
        self.db.commit()
        return [r[0] for r in self.db.execute("SELECT mint FROM recheck ORDER BY added DESC")]

    def claim_audit(self, mint: str) -> bool:
        """Au plus un audit complet par quart d'heure et par jeton (quotas RugCheck et Jupiter)."""
        cur = self.db.execute("UPDATE recheck SET audited=? WHERE mint=? AND audited<=?",
                              (self.clock(), mint, self.clock() - AUDIT_COOLDOWN_S))
        self.db.commit()
        return cur.rowcount == 1

    def tick(self, mint: str, features: dict) -> None:
        """Garde l'évolution des indicateurs (toutes les 5 min) pour apprendre sur les entrées différées."""
        now = self.clock()
        if self.db.execute("UPDATE recheck SET ticked=? WHERE mint=? AND ticked<=?",
                           (now, mint, now - TICK_EVERY_S)).rowcount:
            self.db.execute("INSERT INTO ticks VALUES (?,?,?)", (now, mint, json.dumps(features)))
        self.db.commit()

    def remove(self, mint: str) -> None:
        self.db.execute("DELETE FROM recheck WHERE mint=?", (mint,))
        self.db.commit()

    def close(self) -> None:
        self.db.close()
