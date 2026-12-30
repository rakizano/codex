"""Journal des devis Jupiter : ce que chaque devis annonçait, et ce qu'il serait devenu 5, 15, 30 et 60 s après une vente.

MESURE SEULE : rien ici ne change une décision, une vente ou un filtre. Les devis sont d'abord gardés en mémoire puis écrits par
une tâche à part, pour qu'une base occupée ne retarde jamais une vente. Un devis reste une estimation, pas une exécution."""
from __future__ import annotations

import asyncio
import json
import logging
import statistics
import time
from collections import Counter

from db import connect

log = logging.getLogger("bot")
RETARDS_S = (5, 15, 30, 60)
FLUSH_S = 30.0
MAX_ATTENTE = 5000                      # base bloquée longtemps : on perd des mesures, jamais la mémoire du bot
MAX_VENTES_H = 10                       # au plus 40 devis ajoutés par heure, sur environ 3 000 permis
PRIX_MAX_ECART_S = 60.0                 # au-delà, le prix affiché n'est plus « en parallèle » du devis
SOL_MINT = "So11111111111111111111111111111111111111112"
COLS = ("demande", "reponse", "mint", "sens", "motif", "montant", "recu", "slippage_bps", "impact_pct", "route", "slot", "duree_ms",
        "attente_ms", "essais", "erreur", "signal_ms", "prix_usd", "liquidite_usd", "prix_ecart_s", "sol_usd", "vente", "raison", "retard_s", "ecoule_s")
SCHEMA = """
CREATE TABLE IF NOT EXISTS devis (
  demande REAL NOT NULL, reponse REAL NOT NULL, mint TEXT NOT NULL, sens TEXT NOT NULL, motif TEXT NOT NULL, montant INTEGER NOT NULL,
  recu INTEGER, slippage_bps INTEGER, impact_pct REAL, route TEXT, slot INTEGER, duree_ms INTEGER NOT NULL, attente_ms INTEGER,
  essais INTEGER, erreur TEXT, signal_ms INTEGER, prix_usd REAL, liquidite_usd REAL, prix_ecart_s REAL, sol_usd REAL,
  vente INTEGER, raison TEXT, retard_s INTEGER, ecoule_s REAL
);
CREATE INDEX IF NOT EXISTS devis_mint ON devis(mint, demande);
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


def _med(x) -> float | None:
    x = [v for v in x if v is not None]
    return round(statistics.median(x), 1) if x else None


class Devis:
    def __init__(self, db_path: str, clock=time.time, sleep=asyncio.sleep):
        self.db = connect(str(db_path))
        self.db.executescript(SCHEMA)
        self.clock, self._sleep = clock, sleep
        self.attente: list[dict] = []
        self.taches: set[asyncio.Task] = set()
        self.prix: dict[str, list[tuple]] = {}        # jeton -> [(heure, prix, liquidité)] récents
        self.signaux: dict[str, float] = {}
        self.dernier: dict[str, dict] = {}            # dernier devis de chaque position
        self.ventes: list[float] = []

    def voir_prix(self, prix: dict[str, tuple]) -> None:
        """Prix affichés que le bot vient de lire de toute façon : aucun appel ajouté."""
        try:
            now = self.clock()
            for mint, (p, liq) in prix.items():
                if p:
                    self.prix[mint] = [x for x in self.prix.get(mint, []) if now - x[0] < 3 * PRIX_MAX_ECART_S] + [(now, p, liq)]
        except Exception:
            log.exception("prix affiché non noté (ignoré)")

    def signal(self, mint: str) -> None:
        """Début du contrôle qui mène au devis ; le premier signal compte jusqu'au devis suivant."""
        self.signaux.setdefault(mint, self.clock())

    def note(self, entree: str, sortie: str, montant: int, slippage_bps: int, q: dict | None, trace: dict, demande: float, motif: str,
             **suite) -> dict | None:
        """Appelé à chaque devis. Une erreur ici ne doit jamais gêner une vente."""
        try:
            achat = entree == SOL_MINT
            mint, reponse = sortie if achat else entree, trace.get("reponse") or self.clock()
            recu, impact, route, slot = resume(q)
            ligne = {**dict.fromkeys(COLS), "demande": demande, "reponse": reponse, "mint": mint, "sens": "ACHAT" if achat else "VENTE",
                     "motif": motif, "montant": int(montant), "recu": recu, "slippage_bps": slippage_bps, "impact_pct": impact, "route": route,
                     "slot": slot, "duree_ms": max(0, round((reponse - demande) * 1000)),
                     "attente_ms": round(1000 * (trace.get("attente_s") or 0)), "essais": trace.get("essais"),
                     "erreur": None if q else trace.get("erreur") or "SANS_MONTANT", **suite}
            if motif == "position":
                debut = self.signaux.pop(mint, None)
                ligne["signal_ms"] = None if debut is None else max(0, round((reponse - debut) * 1000))
                self.dernier[mint] = ligne
            if len(self.attente) < MAX_ATTENTE:
                self.attente.append(ligne)
            return ligne
        except Exception:
            log.exception("journal des devis en échec (ignoré)")

    def suivre(self, jup, dex, vente: int, mint: str, montant: int, slippage_bps: int, raison: str) -> None:
        """Après une vente complète : redemande le même devis plus tard, en un seul essai et sans priorité sur les vraies décisions."""
        try:
            now, base = self.clock(), self.dernier.pop(mint, None)
            if base is None or base["montant"] != montant:
                return
            self.attente.append({**base, "motif": "retard", "vente": vente, "raison": raison, "retard_s": 0, "ecoule_s": 0.0})
            self.ventes = [t for t in self.ventes if now - t < 3600]
            if len(self.ventes) >= MAX_VENTES_H:
                return
            self.ventes.append(now)
            for r in RETARDS_S:
                t = asyncio.create_task(self._plus_tard(jup, dex, vente, mint, montant, slippage_bps, raison, base["reponse"], r))
                self.taches.add(t)
                t.add_done_callback(self.taches.discard)
        except Exception:
            log.exception("suivi du devis de vente en échec (ignoré)")

    async def _plus_tard(self, jup, dex, vente, mint, montant, slippage_bps, raison, debut, retard) -> None:
        try:
            await self._sleep(retard)
            demande, trace = self.clock(), {}
            q, prix = await asyncio.gather(jup.quote(mint, SOL_MINT, montant, slippage_bps, motif=None, trace=trace, essais=1),
                                           dex.prices([mint, SOL_MINT]), return_exceptions=True)
            if isinstance(prix, dict):
                self.voir_prix(prix)
            if isinstance(q, BaseException):
                q, trace["erreur"] = None, type(q).__name__
            ligne = self.note(mint, SOL_MINT, montant, slippage_bps, q, trace, demande, "retard", vente=vente, raison=raison, retard_s=retard)
            if ligne:
                ligne["ecoule_s"] = round(ligne["reponse"] - debut, 1)
        except Exception:
            log.exception("devis retardé en échec (ignoré)")

    def _proche(self, mint: str, t: float) -> tuple | None:
        x = min(self.prix.get(mint, []), key=lambda p: abs(p[0] - t), default=None)
        return x if x and abs(x[0] - t) <= PRIX_MAX_ECART_S else None

    def flush(self) -> int:
        lot = self.attente[:]
        if lot:
            for x in lot:
                p, sol = self._proche(x["mint"], x["reponse"]), self._proche(SOL_MINT, x["reponse"])
                if p:
                    x.update(prix_usd=p[1], liquidite_usd=p[2], prix_ecart_s=round(p[0] - x["reponse"], 1))
                x["sol_usd"] = sol[1] if sol else None
            self.db.executemany(f"INSERT INTO devis ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})", [[x[c] for c in COLS] for x in lot])
            self.db.commit()
            del self.attente[:len(lot)]
        now = self.clock()
        self.prix = {m: v for m, v in self.prix.items() if now - v[-1][0] < 3 * PRIX_MAX_ECART_S}
        self.signaux = {m: t for m, t in self.signaux.items() if now - t < 600}
        return len(lot)

    def report(self) -> dict:
        """Par retard : devis indisponibles, puis écart en % avec le devis de la vente, pour la même quantité."""
        ventes: dict[int, dict[int, tuple]] = {}
        for v, r, recu, ecoule in self.db.execute("SELECT vente, retard_s, recu, ecoule_s FROM devis WHERE vente IS NOT NULL"):
            ventes.setdefault(v, {})[r] = (recu, ecoule)
        out = []
        for r in RETARDS_S:
            faits = [(d[0][0], *d[r]) for d in ventes.values() if 0 in d and r in d]
            ecarts = sorted((x / base - 1) * 100 for base, x, _ in faits if base and x)
            out.append({"retard_s": r, "demandes": len(faits), "indisponibles": sum(x is None for _, x, _ in faits), "n": len(ecarts),
                        "ecoule_median_s": _med(e for *_, e in faits), "mediane": _med(ecarts),
                        "moyenne": round(statistics.fmean(ecarts), 1) if ecarts else None, "pire": round(ecarts[0], 1) if ecarts else None})
        q = self.db.execute("SELECT motif, recu, duree_ms, erreur, signal_ms, impact_pct, prix_usd FROM devis WHERE vente IS NULL").fetchall()
        pos = [x for x in q if x[0] == "position"]
        return {"total": len(q), "sans_reponse": sum(x[1] is None for x in q), "erreurs": dict(Counter(x[3] for x in q if x[3]).most_common(6)),
                "duree_mediane_ms": _med(x[2] for x in q), "avec_prix": sum(x[6] is not None for x in q),
                "positions": {"n": len(pos), "duree_mediane_ms": _med(x[2] for x in pos), "signal_median_ms": _med(x[4] for x in pos),
                              "impact_median_pct": _med(x[5] for x in pos)},
                "ventes": len(ventes), "retards": out}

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
