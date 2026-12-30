"""Suivi des rejets : que deviennent TOUS les jetons écartés, y compris ceux refusés pour la sécurité ?

MESURE SEULE. Aucun achat, même fictif, n'en découle et aucun filtre n'est assoupli. Chaque jeton est gardé avec les motifs de
son premier rejet, ses mesures à cet instant, puis son prix à 5, 15, 30, 60, 120 min, 6 h et 24 h."""
from __future__ import annotations

import asyncio
import json
import logging
import statistics
import time
from collections import Counter

from db import connect
from strategy.entry import FEATURES

log = logging.getLogger("bot")
SECURITE, CRITERES, DONNEES = "SECURITE", "CRITERES", "DONNEES"
HORIZONS_MIN = (5, 15, 30, 60, 120, 360, 1440)
TICK_S = 60.0
LATE = 0.2                              # au-delà de 20 % de retard (2 min au moins), le prix est noté « non relevé »
SCHEMA = """
CREATE TABLE IF NOT EXISTS rejets (
  mint TEXT PRIMARY KEY, ts REAL NOT NULL, classe TEXT NOT NULL, motifs TEXT NOT NULL, source TEXT NOT NULL,
  price REAL, features TEXT NOT NULL, prix TEXT NOT NULL DEFAULT '{}', fini INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS rejets_fini ON rejets(fini, ts);
"""


def classify(security_ok: bool, flags: list[str]) -> str:
    """Un seul motif de sécurité suffit pour classer SECURITE ; DONNEES = uniquement des mesures inconnues."""
    if security_ok:
        return CRITERES
    return DONNEES if flags and all(f.startswith("UNKNOWN_") for f in flags) else SECURITE


class Rejets:
    def __init__(self, db_path: str, dex, clock=time.time):
        self.db = connect(str(db_path))
        self.db.executescript(SCHEMA)
        self.dex, self.clock, self.failures = dex, clock, 0

    def close(self) -> None:
        self.db.close()

    def add(self, mint: str, security_ok: bool, flags: list[str], obs: dict, source: str) -> None:
        """Seul le premier rejet compte. Sans prix de départ, le devenir n'est pas mesurable : le jeton est compté, pas relevé."""
        price = obs.get("price_usd")
        price = price if isinstance(price, (int, float)) and price > 0 else None
        self.db.execute("INSERT OR IGNORE INTO rejets (mint, ts, classe, motifs, source, price, features, fini) VALUES (?,?,?,?,?,?,?,?)",
                        (mint, self.clock(), classify(security_ok, flags), json.dumps(flags), source, price,
                         json.dumps({k: obs.get(k) for k in (*FEATURES, "price_change_m5")}), int(price is None)))
        self.db.commit()

    async def tick(self) -> None:
        now, due = self.clock(), {}
        for mint, ts, prix in self.db.execute("SELECT mint, ts, prix FROM rejets WHERE fini=0").fetchall():
            done = json.loads(prix)
            todo = [h for h in HORIZONS_MIN if str(h) not in done and now >= ts + 60 * h]
            if todo:
                due[mint] = (ts, done, todo)
        if not due:
            return
        pairs = await self.dex.pairs_batch(sorted(due))
        if pairs is None:
            return                                           # source en panne : rien n'est inventé, on réessaiera
        now = self.clock()
        for mint, (ts, done, todo) in due.items():
            price = best_price(pairs.get(mint) or [])
            for h in todo:
                if now - ts - 60 * h > max(120.0, LATE * 60 * h):
                    done[str(h)] = None                      # trop tard : jamais le prix d'une autre heure
                elif price is not None:
                    done[str(h)] = price
            self.db.execute("UPDATE rejets SET prix=?, fini=? WHERE mint=?", (json.dumps(done), int(len(done) == len(HORIZONS_MIN)), mint))
        self.db.commit()

    def recovered(self) -> dict[str, list[int]]:
        """Par classe : [jugés sains lors d'une analyse ultérieure, dont achetables]. Lu dans les audits du bot."""
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='audits'").fetchone():
            return {}
        return {c: [sain, achat] for c, sain, achat in self.db.execute(
            "SELECT classe, COUNT(*), SUM(ok) FROM (SELECT r.classe, MAX(a.verdict='WATCHLIST_PAPER') AS ok FROM audits a JOIN rejets r "
            "ON r.mint=a.mint WHERE a.ts>r.ts AND a.verdict NOT IN ('REJECT','COPYTOP_REJECT') GROUP BY r.mint) GROUP BY classe")}

    def report(self) -> dict:
        back = self.recovered()
        rows = [(c, json.loads(m), p, json.loads(x)) for c, m, p, x in self.db.execute("SELECT classe, motifs, price, prix FROM rejets")]
        classes = []
        for c in (SECURITE, CRITERES, DONNEES):
            of = [r for r in rows if r[0] == c]
            hor = {}
            for h in HORIZONS_MIN:
                seen = [x[str(h)] for _, _, p, x in of if p and str(h) in x]
                xs = [100 * (x[str(h)] / p - 1) for _, _, p, x in of if p and x.get(str(h))]
                hor[str(h)] = {"n": len(xs), "sans_prix": len(seen) - len(xs), "doubles": sum(x >= 100 for x in xs),
                               "mediane": round(statistics.median(xs), 1) if xs else None}
            why = Counter(n for _, m, _, _ in of for n in {f.split("(")[0] for f in m})
            classes.append({"classe": c, "n": len(of), "sans_depart": sum(r[2] is None for r in of), "horizons": hor,
                            "motifs": dict(why.most_common(6)),
                            "redevenus_sains": back.get(c, [0, 0])[0], "achetables": back.get(c, [0, 0])[1]})
        return {"classes": classes}


def best_price(pairs: list[dict]) -> float | None:
    """Prix de la paire la plus liquide, comme dans l'audit."""
    try:
        best = max(pairs, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0))
        price = float(best.get("priceUsd"))
    except (TypeError, ValueError):
        return None
    return price if price > 0 else None


async def watch_rejets(bot) -> None:
    """Tâche indépendante : ne retarde ni les analyses ni les ventes."""
    while True:
        try:
            await bot.rejets.tick()
            bot.rejets.failures = 0
        except Exception:
            bot.rejets.failures += 1
            log.exception("suivi des rejets en échec (ignoré)")
            if bot.rejets.failures == 10:
                bot.incidents.add("PANNE", "suivi des rejets indisponible")
        await asyncio.sleep(TICK_S)
