"""Météo du marché : les jetons sains de la veille montaient-ils ? Jour vert, orange, rouge ou inconnu.

MESURE SEULE. Aucune décision du bot n'en dépend : ce module lit ce que le bot a enregistré, et écrit dans ses propres
tables. Il compare deux portefeuilles simulés, A (tous les signaux d'achat) et B (sans les jours rouges), selon
l'hypothèse 15 de docs/recherche-long-terme/PROTOCOLE.md. Les seuils sont figés dans meteo_seuils.json."""
from __future__ import annotations

import asyncio
import bisect
import json
import logging
import math
import random
import statistics
import time
from pathlib import Path

from db import connect
from paper_trader import PaperTrader
from strategy.backtest import FEE_PCT, RUG_LIQUIDITY_USD, CostScenario, TokenPath, simulate

log = logging.getLogger("bot")
VERT, ORANGE, ROUGE, INCONNU = "VERT", "ORANGE", "ROUGE", "INCONNU"
DAY_S, HOLD_S, LATE_S = 86400, 7200, 600           # prix à 2 h, 10 min de retard au plus
MIN_TOKENS, MIN_COMPLETE, LOST, EMPTY_READS = 8, 0.80, -100.0, 3
COST = CostScenario("meteo", slip_mult=2.0, slip_floor_pct=2.25, size_sol=0.05)   # + 1 % de frais par côté
MIN_DAYS, MIN_COLOR_DAYS, MIN_SIGNALS = 42, 12, 100
MIN_GAP, ALPHA, BIG_RISE = 5.0, 0.01, 2.0
EVERY_S = 60.0
SEUILS = Path(__file__).with_name("meteo_seuils.json")
SCHEMA = """
CREATE TABLE IF NOT EXISTS meteo_meta (cle TEXT PRIMARY KEY, valeur TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meteo_jours (
  jour INTEGER PRIMARY KEY, etat TEXT NOT NULL, part REAL, mediane REAL, exploitables INTEGER NOT NULL,
  detectes INTEGER NOT NULL, note REAL, raison TEXT NOT NULL, calcule_a REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS meteo_signaux (
  ts REAL NOT NULL, mint TEXT NOT NULL, source TEXT NOT NULL, jour INTEGER NOT NULL, etat TEXT NOT NULL,
  statut TEXT NOT NULL DEFAULT 'SUIVI', pnl_pct REAL, sortie REAL, motif TEXT, max_x REAL, PRIMARY KEY (mint, ts)
);
CREATE TABLE IF NOT EXISTS meteo_bilans (
  jour INTEGER PRIMARY KEY, detectes INTEGER NOT NULL, nets TEXT NOT NULL, doubles INTEGER NOT NULL
);
"""


def impact_of(features: dict) -> float:
    return TokenPath("", 0, 1, 0, features, []).impact_pct


def net_pct(ratio: float, impact: float) -> float:
    """Résultat net, en % de la mise, d'un achat et d'une vente totale, avec les mêmes coûts que `simulate`."""
    slip, fee, tip = COST.slip(impact) / 100, FEE_PCT / 100, COST.tip_sol / COST.size_sol
    value = (1 - fee - tip) / (1 + slip) * ratio * (1 - slip) * (1 - fee) - tip
    return (max(0.0, value) - 1) * 100


def readings(db, mint: str, start: float, end: float) -> list[tuple]:
    return db.execute("SELECT ts, price_usd, liquidity_usd FROM snapshots WHERE mint=? AND ts>=? AND ts<=? ORDER BY ts",
                      (mint, start, end)).fetchall()


def token_net(db, mint: str, t0: float, p0: float | None, features: dict) -> float | None:
    """Net à 2 h. Pool vidé ou jeton disparu : perte totale. Aucun relevé : None, donc inexploitable."""
    if not p0:
        return None
    rows = readings(db, mint, t0 + HOLD_S, t0 + HOLD_S + LATE_S)
    priced = next((r for r in rows if r[1]), None)
    if priced is None:
        return LOST if len(rows) >= EMPTY_READS else None
    if priced[2] is not None and priced[2] < RUG_LIQUIDITY_USD:
        return LOST
    return net_pct(priced[1] / p0, impact_of(features))


def healthy(db, start: float, end: float) -> list[tuple]:
    """Jetons sains dont la PREMIÈRE observation tombe dans [start, end[."""
    rows = db.execute("SELECT mint, MIN(ts) AS t0, price_usd, features FROM observations GROUP BY mint HAVING t0>=? AND t0<? "
                      "ORDER BY t0", (start, end)).fetchall()
    return [(m, t, p, json.loads(f or "{}")) for m, t, p, f in rows]


def day_measure(db, day: int) -> dict:
    """Mesures du jour `day` (minuit UTC). Rien de postérieur à minuit n'est lu."""
    end = day - HOLD_S - LATE_S
    tokens = healthy(db, end - DAY_S, end)
    nets = [n for n in (token_net(db, *t) for t in tokens) if n is not None]
    return {"exploitables": len(nets), "detectes": len(tokens),
            "part": 100 * sum(n > 0 for n in nets) / len(nets) if nets else None,
            "mediane": statistics.median(nets) if nets else None}


def missing_reason(m: dict) -> str | None:
    if m["exploitables"] < MIN_TOKENS:
        return f"{m['exploitables']} jetons exploitables, il en faut {MIN_TOKENS}"
    if m["exploitables"] < MIN_COMPLETE * m["detectes"]:
        return f"{m['exploitables']} jetons exploitables sur {m['detectes']}, il en faut {MIN_COMPLETE:.0%}"
    return None


def rank(ref: list[float], x: float) -> float:
    """Part des valeurs de référence (triées) sous x ; les égalités comptent pour moitié."""
    return (bisect.bisect_left(ref, x) + bisect.bisect_right(ref, x)) / 2 / len(ref)


def score(ref: dict, m: dict) -> float:
    return (rank(ref["parts"], m["part"]) + rank(ref["medianes"], m["mediane"])) / 2


def calibrate(measures: list[dict]) -> dict:
    """Seuils tirés des seuls jours de référence exploitables."""
    ok = [m for m in measures if missing_reason(m) is None]
    # Arrondi ici, une seule fois : les seuils relus du fichier redonnent exactement les mêmes états.
    ref = {"parts": sorted(round(m["part"], 6) for m in ok), "medianes": sorted(round(m["mediane"], 6) for m in ok)}
    red, green = statistics.quantiles([score(ref, m) for m in ok], n=3, method="inclusive")
    return {**ref, "rouge_max": red, "vert_min": green}


def classify(ref: dict, m: dict) -> tuple[str, float | None, str]:
    why = missing_reason(m)
    if why:
        return INCONNU, None, why
    s = score(ref, {"part": round(m["part"], 6), "mediane": round(m["mediane"], 6)})
    state = ROUGE if s <= ref["rouge_max"] else VERT if s >= ref["vert_min"] else ORANGE
    return state, s, (f"{m['part']:.0f} % de jetons gagnants et {m['mediane']:+.0f} % au milieu : "
                      f"note {100 * s:.0f}/100 (rouge jusqu'à {100 * ref['rouge_max']:.0f}, vert dès {100 * ref['vert_min']:.0f})")


def replay(db, mint: str, t0: float, p0: float, features: dict, rules, until: float):
    """Rejoue les règles de vente sur les relevés. Retourne (net %, date de sortie, motif), ou None si non jugeable."""
    snaps, empty, last = [], 0, t0
    for ts, price, liq in readings(db, mint, t0 + 0.001, until):
        if ts - last > LATE_S:
            break                                      # trou : rien de fiable après
        last = ts
        empty = 0 if price else empty + 1
        if empty >= EMPTY_READS or (price and liq is not None and liq < RUG_LIQUIDITY_USD):
            snaps.append((ts, p0 * 1e-9, 0.0))         # disparu ou vidé : perte totale
            break
        if price:
            snaps.append((ts, price, liq))
    if not snaps:
        return None
    res = simulate(TokenPath(mint, t0, p0, 0.0, features, snaps), rules, COST)
    return None if res.censored else (res.pnl_pct, res.t_exit, res.reason)


def portfolio(signals: list[dict], limits: dict, skip_red: bool) -> list[dict]:
    """Ventes d'un portefeuille simulé, avec les limites du vrai moteur fictif (PaperTrader)."""
    now = [0.0]
    trader = PaperTrader(":memory:", clock=lambda: now[0], ref_size_sol=COST.size_sol, **limits)
    opened: list[dict] = []
    done: list[dict] = []

    def settle(until: float) -> None:
        for s in sorted((s for s in opened if s["sortie"] <= until), key=lambda s: s["sortie"]):
            opened.remove(s)
            pnl = COST.size_sol * s["pnl_pct"] / 100
            trader.db.execute("UPDATE positions SET status='CLOSED', closed_at=?, pnl_sol=?, pnl_pct=? WHERE id=?",
                              (s["sortie"], pnl, s["pnl_pct"], s["id"]))
            done.append({**s, "pnl_sol": pnl})
    for s in sorted(signals, key=lambda s: s["ts"]):
        now[0] = s["ts"]
        settle(s["ts"])
        if (skip_red and s["etat"] == ROUGE) or not trader.can_open(s["mint"], s["source"])[0]:
            continue
        cur = trader.db.execute("INSERT INTO positions (mint, opened_at, size_sol, token_amount, source) VALUES (?,?,?,0,?)",
                                (s["mint"], s["ts"], COST.size_sol, s["source"]))
        opened.append({**s, "id": cur.lastrowid})
    settle(math.inf)
    trader.close_db()
    return done


def results(trades: list[dict]) -> dict:
    pnls, pcts = [t["pnl_sol"] for t in trades], [t["pnl_pct"] for t in trades]
    equity = peak = dd = 0.0
    for p in pnls:
        equity += p
        peak = max(peak, equity)
        dd = min(dd, equity - peak)
    by_state = {s: [t["pnl_sol"] for t in trades if t["etat"] == s] for s in (VERT, ORANGE, ROUGE, INCONNU)}
    return {"ventes": len(trades), "total_sol": round(sum(pnls), 6), "sans_5_meilleures_sol": round(sum(sorted(pnls)[:-5]), 6),
            "moyenne_pct": round(statistics.mean(pcts), 2) if pcts else None,
            "mediane_pct": round(statistics.median(pcts), 2) if pcts else None,
            "gagnantes_pct": round(100 * sum(p > 0 for p in pnls) / len(pnls), 1) if pnls else None,
            "drawdown_sol": round(dd, 6),
            "par_etat": {s: {"ventes": len(v), "total_sol": round(sum(v), 6)} for s, v in by_state.items()}}


def day_gap(green: list[list[float]], red: list[list[float]]) -> float | None:
    """Écart des moyennes par jour : un jour chargé ne pèse pas plus qu'un autre."""
    g, r = [statistics.mean(d) for d in green if d], [statistics.mean(d) for d in red if d]
    return statistics.mean(g) - statistics.mean(r) if g and r else None


def shuffled_p(green: list[list[float]], red: list[list[float]], draws: int = 20_000) -> float:
    """Part des mélanges de couleurs entre jours donnant un écart au moins aussi grand."""
    means = [statistics.mean(d) for d in green + red]
    k, rnd = len(green), random.Random(15)
    real = statistics.mean(means[:k]) - statistics.mean(means[k:])
    hits = 0
    for _ in range(draws):
        rnd.shuffle(means)
        hits += statistics.mean(means[:k]) - statistics.mean(means[k:]) >= real - 1e-12
    return (hits + 1) / (draws + 1)


def without_best(days: list[list[float]], n: int = 5) -> list[list[float]]:
    best = sorted(((x, i, j) for i, d in enumerate(days) for j, x in enumerate(d)), reverse=True)[:n]
    drop = {(i, j) for _, i, j in best}
    return [[x for j, x in enumerate(d) if (i, j) not in drop] for i, d in enumerate(days)]


class Meteo:
    def __init__(self, db_path: str, exit_rules, limits: dict, clock=time.time, ref: dict | None = None):
        self.db = connect(str(db_path), isolation_level=None)      # aucune transaction ouverte entre deux écritures
        self.db.executescript(SCHEMA)
        self.rules, self.limits, self.clock = exit_rules, limits, clock
        self.ref = ref or json.loads(SEUILS.read_text(encoding="utf-8"))

    def _meta(self, key: str):
        row = self.db.execute("SELECT valeur FROM meteo_meta WHERE cle=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def _set(self, key: str, value) -> None:               # écrit une fois, jamais modifié
        self.db.execute("INSERT OR IGNORE INTO meteo_meta VALUES (?,?)", (key, json.dumps(value)))

    # --- suivi ----------------------------------------------------------------------
    def tick(self) -> None:
        now = self.clock()
        today = int(now // DAY_S) * DAY_S
        if self._meta("debut") is None:
            self._set("debut", today + DAY_S)               # rien d'antérieur au prochain minuit n'est jugé
            self._set("seuils", self.ref)                   # copie des seuils en vigueur au départ
        start, ref = self._meta("debut"), self._meta("seuils")
        self._state(today, ref, now)                        # affiché dès le premier jour
        for day in range(start, today, DAY_S):
            self._state(day, ref, now)
            if now >= day + 2 * DAY_S + LATE_S:
                self._day_result(day)
        self._record(start, now)
        self._judge(now)
        if self._meta("verdict") is None:
            v = self.verdict()
            if v:
                self._set("verdict", {**v, "date": now})

    def _state(self, day: int, ref: dict, now: float) -> None:
        if self.db.execute("SELECT 1 FROM meteo_jours WHERE jour=?", (day,)).fetchone():
            return
        m = day_measure(self.db, day)
        state, note, why = classify(ref, m)
        self.db.execute("INSERT OR IGNORE INTO meteo_jours VALUES (?,?,?,?,?,?,?,?,?)",
                        (day, state, m["part"], m["mediane"], m["exploitables"], m["detectes"], note, why, now))
        log.info("météo du marché : %s (%s), mesure seule", state, why)

    def _record(self, start: int, now: float) -> None:
        since = self.db.execute("SELECT MAX(ts) FROM meteo_signaux").fetchone()[0] or start
        for ts, mint in self.db.execute("SELECT ts, mint FROM audits WHERE verdict='WATCHLIST_PAPER' AND ts>=? AND ts<=? ORDER BY ts",
                                        (since, now)).fetchall():
            day = int(ts // DAY_S) * DAY_S
            state = self.db.execute("SELECT etat FROM meteo_jours WHERE jour=?", (day,)).fetchone()
            obs = self._observation(mint, ts)
            source = (obs[2].get("source") if obs else None) or "scan"
            self.db.execute("INSERT OR IGNORE INTO meteo_signaux (ts, mint, source, jour, etat, statut) VALUES (?,?,?,?,?,?)",
                            (ts, mint, source, day, state[0], "SUIVI" if obs else "NON_JUGE"))

    def _observation(self, mint: str, ts: float):
        """Prix et mesures que le bot avait sous les yeux au moment du signal."""
        row = self.db.execute("SELECT ts, price_usd, features FROM observations WHERE mint=? AND ts<=? AND ts>=? AND price_usd>0 "
                              "ORDER BY ts DESC LIMIT 1", (mint, ts, ts - 120)).fetchone()
        return (row[0], row[1], json.loads(row[2] or "{}")) if row else None

    def _judge(self, now: float) -> None:
        window = self.rules.max_hold_minutes * 60 + LATE_S
        for ts, mint in self.db.execute("SELECT ts, mint FROM meteo_signaux WHERE statut='SUIVI' AND ts<=?",
                                        (now - window - 60,)).fetchall():
            t0, p0, feats = self._observation(mint, ts)
            res = replay(self.db, mint, t0, p0, feats, self.rules, t0 + window)
            self.db.execute("UPDATE meteo_signaux SET statut=?, pnl_pct=?, sortie=?, motif=? WHERE mint=? AND ts=?",
                            ("JUGE" if res else "NON_JUGE", *(res or (None, None, None)), mint, ts))
        for ts, mint in self.db.execute("SELECT ts, mint FROM meteo_signaux WHERE statut='JUGE' AND max_x IS NULL AND ts<=?",
                                        (now - DAY_S - 60,)).fetchall():
            t0, p0, _ = self._observation(mint, ts)
            self.db.execute("UPDATE meteo_signaux SET max_x=? WHERE mint=? AND ts=?", (self._max_x(mint, t0, p0), mint, ts))

    def _max_x(self, mint: str, t0: float, p0: float) -> float:
        return max((p / p0 for _, p, liq in readings(self.db, mint, t0, t0 + DAY_S)
                    if p and (liq is None or liq >= RUG_LIQUIDITY_USD)), default=1.0)

    def _day_result(self, day: int) -> None:
        """Test du marché : tous les jetons sains détectés pendant ce jour, achetés ou non."""
        if self.db.execute("SELECT 1 FROM meteo_bilans WHERE jour=?", (day,)).fetchone():
            return
        tokens = healthy(self.db, day, day + DAY_S)
        nets = [round(n, 3) for n in (token_net(self.db, *t) for t in tokens) if n is not None]
        doubles = sum(self._max_x(m, t0, p0) >= BIG_RISE for m, t0, p0, _ in tokens if p0)
        self.db.execute("INSERT OR IGNORE INTO meteo_bilans VALUES (?,?,?,?)", (day, len(tokens), json.dumps(nets), doubles))

    # --- comparaison ------------------------------------------------------------------
    def _signals(self) -> list[dict]:
        cur = self.db.execute("SELECT ts, mint, source, jour, etat, statut, pnl_pct, sortie, max_x FROM meteo_signaux ORDER BY ts")
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur]

    def compare(self) -> dict:
        signals = self._signals()
        judged = [s for s in signals if s["statut"] == "JUGE"]
        a, b = (portfolio(judged, self.limits, skip) for skip in (False, True))
        refused = [s for s in judged if s["etat"] == ROUGE]
        followed = [s for s in judged if s["max_x"] is not None]
        rises = [s for s in followed if s["max_x"] >= BIG_RISE]
        per_day: dict[int, float] = {}
        for sign, trades in ((-1, a), (1, b)):
            for t in trades:
                per_day[t["jour"]] = per_day.get(t["jour"], 0.0) + sign * t["pnl_sol"]
        days = self.db.execute("SELECT j.etat, b.nets, b.doubles, b.detectes FROM meteo_bilans b JOIN meteo_jours j USING (jour)").fetchall()
        nets = {s: [json.loads(n) for e, n, *_ in days if e == s and json.loads(n)] for s in (VERT, ORANGE, ROUGE, INCONNU)}
        gap, rest = day_gap(nets[VERT], nets[ROUGE]), day_gap(without_best(nets[VERT]), without_best(nets[ROUGE]))
        return {
            "signaux": len(signals), "juges": len(judged), "non_juges": sum(s["statut"] == "NON_JUGE" for s in signals),
            "suivis_24h": len(followed), "refuses": len(refused), "refuses_24h": sum(s["etat"] == ROUGE for s in followed),
            "hausses": len(rises), "hausses_refusees": sum(s["etat"] == ROUGE for s in rises),
            "a": results(a), "b": results(b), "ecart_sans_3_meilleurs_jours_sol": round(sum(sorted(per_day.values())[:-3]), 6),
            "marche": {"jours": {s: len(v) for s, v in nets.items()},
                       "moyenne_pct": {s: round(day_gap(v, [[0.0]]), 2) if v else None for s, v in nets.items()},
                       "jetons_x2": {s: [sum(d for e, _, d, _ in days if e == s), sum(n for e, _, _, n in days if e == s)] for s in nets},
                       "ecart_pts": round(gap, 2) if gap is not None else None,
                       "ecart_sans_5_meilleurs_pts": round(rest, 2) if rest is not None else None},
            "_nets": nets}

    def verdict(self) -> dict | None:
        """Examen unique, quand tous les quotas sont atteints. None avant."""
        total, known = self.db.execute("SELECT COUNT(*), SUM(etat!=?) FROM meteo_jours JOIN meteo_bilans USING (jour)", (INCONNU,)).fetchone()
        if total < MIN_DAYS:
            return None
        c = self.compare()
        nets, m = c["_nets"], c["marche"]
        if min(len(nets[VERT]), len(nets[ROUGE])) < MIN_COLOR_DAYS or c["suivis_24h"] < MIN_SIGNALS:
            return None
        p, a, b = shuffled_p(nets[VERT], nets[ROUGE]), c["a"], c["b"]
        tests = {
            "jours verts meilleurs que rouges": m["ecart_pts"] >= MIN_GAP and p < ALPHA,
            "encore vrai sans les 5 meilleurs jetons": (m["ecart_sans_5_meilleurs_pts"] or 0) > 0,
            "B gagne plus que A": b["total_sol"] > a["total_sol"] and b["sans_5_meilleures_sol"] > a["sans_5_meilleures_sol"],
            "hausses pas trop refusées": c["hausses_refusees"] * c["suivis_24h"] <= c["refuses_24h"] * c["hausses"],
            "ne dépend pas de 3 journées": c["ecart_sans_3_meilleurs_jours_sol"] > 0,
            "données assez complètes": known >= 0.8 * total and c["juges"] >= 0.9 * (c["juges"] + c["non_juges"])}
        good = all(tests.values())
        return {"avantage": good, "rentable": good and b["total_sol"] > 0 and b["sans_5_meilleures_sol"] > 0, "p": p, "conditions": tests,
                "ecart_pts": m["ecart_pts"], "a_sol": a["total_sol"], "b_sol": b["total_sol"]}

    def report(self) -> dict:
        start = self._meta("debut")
        cur = self.db.execute("SELECT jour, etat, part, mediane, exploitables, detectes, raison FROM meteo_jours ORDER BY jour DESC LIMIT 60")
        names = [c[0] for c in cur.description]
        out = {k: v for k, v in self.compare().items() if not k.startswith("_")}
        return {**out, "debut": start, "jours": [dict(zip(names, r)) for r in cur], "verdict": self._meta("verdict"),
                "quotas": {"jours": MIN_DAYS, "par_couleur": MIN_COLOR_DAYS, "signaux": MIN_SIGNALS}}

    def close(self) -> None:
        self.db.close()


async def watch_meteo(bot) -> None:
    """Tâche indépendante. Une erreur ici ne touche ni les analyses, ni les ventes."""
    while True:
        try:
            bot.meteo.tick()
        except Exception:
            log.exception("météo du marché en échec (ignorée)")
        await asyncio.sleep(EVERY_S)
