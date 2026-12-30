"""Journal des devis Jupiter : ce que chaque devis annonçait, et ce qu'il serait devenu 5, 15, 30 et 60 s après une vente.

MESURE SEULE : rien ici ne change une décision, une vente ou un filtre. Les devis sont d'abord gardés en mémoire puis écrits par
une tâche à part, pour qu'une base occupée ne retarde jamais une vente. Un devis reste une estimation, pas une exécution."""
from __future__ import annotations

import asyncio
import json
import logging
import statistics
import time

from db import connect

log = logging.getLogger("bot")
RETARDS_S = (5, 15, 30, 60)
FLUSH_S = 30.0
MAX_ATTENTE = 5000                      # base bloquée longtemps : on perd des mesures, jamais la mémoire du bot
SOL_MINT = "So11111111111111111111111111111111111111112"
SCHEMA = """
CREATE TABLE IF NOT EXISTS devis (
  ts REAL NOT NULL, mint TEXT NOT NULL, sens TEXT NOT NULL, motif TEXT NOT NULL, montant INTEGER NOT NULL, recu INTEGER,
  impact_pct REAL, route TEXT, slot INTEGER, duree_ms INTEGER NOT NULL, vente INTEGER, retard_s INTEGER, ecoule_s REAL
);
CREATE INDEX IF NOT EXISTS devis_mint ON devis(mint, ts);
CREATE INDEX IF NOT EXISTS devis_vente ON devis(vente) WHERE vente IS NOT NULL;
"""


def _nombre(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def resume(q: dict | None) -> tuple:
    """(reçu, impact %, route, slot) d'une réponse Jupiter ; tout est vide si aucun devis n'est arrivé."""
    if not q:
        return None, None, None, None
    route = [{"pool": s.get("ammKey"), "dex": s.get("label"), "part": p.get("percent"), "frais": s.get("feeAmount"), "jeton_frais": s.get("feeMint")}
             for p in q.get("routePlan") or [] if isinstance(p, dict) for s in [p.get("swapInfo") or {}]]
    impact = _nombre(q.get("priceImpactPct"))           # Jupiter donne une fraction : 0,02 = 2 %
    return int(q["outAmount"]), None if impact is None else impact * 100, json.dumps(route), q.get("contextSlot")


class Devis:
    def __init__(self, db_path: str, clock=time.time, sleep=asyncio.sleep):
        self.db = connect(str(db_path))
        self.db.executescript(SCHEMA)
        self.clock, self._sleep = clock, sleep
        self.attente: list[tuple] = []
        self.taches: set[asyncio.Task] = set()

    def note(self, entree: str, sortie: str, montant: int, q: dict | None, duree_s: float, motif: str,
             vente: int | None = None, retard: int | None = None, ecoule: float | None = None) -> None:
        """Appelé à chaque devis. Une erreur ici ne doit jamais gêner une vente."""
        try:
            achat = entree == SOL_MINT
            if len(self.attente) < MAX_ATTENTE:
                self.attente.append((self.clock(), sortie if achat else entree, "ACHAT" if achat else "VENTE", motif, int(montant),
                                     *resume(q), round(duree_s * 1000), vente, retard, ecoule))
        except Exception:
            log.exception("journal des devis en échec (ignoré)")

    def suivre(self, jup, vente: int, mint: str, montant: int, valeur_sol: float | None, slippage_bps: int) -> None:
        """Après une vente complète : redemande le même devis plus tard, sans priorité sur les vraies décisions."""
        try:
            debut = self.clock()
            recu = {"outAmount": round(valeur_sol * 1e9)} if valeur_sol else None
            self.note(mint, SOL_MINT, montant, recu, 0.0, "retard", vente, 0, 0.0)
            for r in RETARDS_S:
                t = asyncio.create_task(self._plus_tard(jup, vente, mint, montant, slippage_bps, debut, r))
                self.taches.add(t)
                t.add_done_callback(self.taches.discard)
        except Exception:
            log.exception("suivi du devis de vente en échec (ignoré)")

    async def _plus_tard(self, jup, vente, mint, montant, slippage_bps, debut, retard) -> None:
        try:
            await self._sleep(retard)
            q = await jup.quote(mint, SOL_MINT, montant, slippage_bps, motif=None)
            ecoule = self.clock() - debut
            self.note(mint, SOL_MINT, montant, q, max(0.0, ecoule - retard), "retard", vente, retard, round(ecoule, 1))
        except Exception:
            log.exception("devis retardé en échec (ignoré)")

    def flush(self) -> int:
        lot = self.attente[:]
        if lot:
            self.db.executemany("INSERT INTO devis VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", lot)
            self.db.commit()
            del self.attente[:len(lot)]
        return len(lot)

    def report(self) -> dict:
        """Par retard : devis indisponibles, puis écart en % avec le devis immédiat de la même vente, pour la même quantité."""
        ventes: dict[int, dict[int, tuple]] = {}
        for v, r, recu, ecoule in self.db.execute("SELECT vente, retard_s, recu, ecoule_s FROM devis WHERE vente IS NOT NULL"):
            ventes.setdefault(v, {})[r] = (recu, ecoule)
        out = []
        for r in RETARDS_S:
            faits = [(d[0][0], *d[r]) for d in ventes.values() if 0 in d and r in d]
            ecarts = sorted((x / base - 1) * 100 for base, x, _ in faits if base and x)
            out.append({"retard_s": r, "demandes": len(faits), "indisponibles": sum(x is None for _, x, _ in faits), "n": len(ecarts),
                        "ecoule_median_s": round(statistics.median(e for *_, e in faits), 1) if faits else None,
                        "moyenne": round(statistics.fmean(ecarts), 1) if ecarts else None,
                        "mediane": round(statistics.median(ecarts), 1) if ecarts else None,
                        "pire": round(ecarts[0], 1) if ecarts else None})
        total, sans = self.db.execute("SELECT COUNT(*), COALESCE(SUM(recu IS NULL),0) FROM devis").fetchone()
        return {"total": total, "sans_reponse": sans, "ventes": len(ventes), "retards": out}

    async def aclose(self) -> None:
        for t in list(self.taches):
            t.cancel()
        await asyncio.gather(*self.taches, return_exceptions=True)
        try:
            self.flush()
        except Exception:
            log.exception("dernière écriture des devis en échec (ignorée)")
        self.db.close()


async def watch_devis(bot) -> None:
    """Tâche indépendante : écrit les devis en attente."""
    while True:
        await asyncio.sleep(FLUSH_S)
        try:
            bot.devis.flush()
        except Exception:
            log.exception("écriture des devis en échec (ignorée)")
