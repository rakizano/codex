"""Auto-apprentissage prudent : proposer sur le passé, prouver sur le futur, promouvoir ou retirer.

Pourquoi cette prudence : sur 570 jetons réels (nov.-déc. 2026), une règle choisie sur les 60 % les plus
anciens gagnait +8 % par achat ; elle perdait 4,5 % par achat sur les 40 % suivants. Choisir la règle qui
« aurait marché » ne suffit donc pas. Ici :

  1. PROPOSER : au plus une fois par semaine, la meilleure règle d'une grille fixe sur tout le passé
     devient « challenger ». Si aucune n'est positive après coûts, rien n'est proposé.
  2. PROUVER : le challenger n'est jugé que sur des jetons apparus APRÈS sa création.
  3. DÉCIDER par paliers de 50 achats : promotion seulement si le gain moyen est positif avec un seuil de
     confiance corrigé du nombre de règles essayées et du nombre de contrôles, s'il survit au retrait de son
     meilleur achat et s'il bat la règle de base sur la même période. Sinon il continue ou il est retiré.
  4. SURVEILLER : une règle promue qui se remet à perdre est retirée, retour à la règle de base.

Les coûts utilisent le glissement réellement mesuré sur les devis de sortie. Les filtres de SÉCURITÉ ne
font pas partie de ce qui est appris, et rien n'est jamais appliqué en mode LIVE.
"""
from __future__ import annotations

import itertools
import json
import math
import random
import sqlite3
import time
from dataclasses import asdict, dataclass, replace

from .backtest import CostScenario, DataStore, TokenPath, metrics, simulate
from .entry import EntryRules, evaluate_entry
from .exit import ExitRules

WINDOW_H = 3.0             # toutes les règles sortent en 2 h au plus
MILESTONE = 50
ALPHA = 0.05
MIN_FIT_TRADES = 40
MAX_CHALLENGERS = 3
PROPOSE_EVERY_S = 7 * 86400
MAX_AGE_S = 60 * 86400
MIN_FORWARD_AFTER_PROMOTION = 30

GRID = {
    "min_age": (10.0, 15.0, 30.0), "max_age": (360.0, 10080.0), "min_accel": (0.0, 0.6, 1.3),
    "min_bs5": (0.0, 1.15),
    "social": ("any", "fresh", "community", "clean", "mentioned"), "stop": (12.0, 18.0, 25.0), "tp": (100.0, 300.0), "hold": (60.0, 120.0),
}
ENTRY_KEYS = ("min_age", "max_age", "min_accel", "min_bs5", "social")
EXIT_KEYS = ("stop", "tp", "hold")

SCHEMA = """
CREATE TABLE IF NOT EXISTS policies (
  id INTEGER PRIMARY KEY AUTOINCREMENT, born REAL NOT NULL, params TEXT NOT NULL, status TEXT NOT NULL,
  fit TEXT, stats TEXT, decided_at REAL, note TEXT
);
"""


@dataclass(frozen=True)
class Policy:
    id: int
    born: float
    params: dict
    status: str
    stats: dict
    decided_at: float | None
    note: str | None
    fit: dict


def entry_for(params: dict, base: EntryRules) -> EntryRules:
    """Ne modifie que la sélection. Le plancher de liquidité (sécurité) reste celui de la base."""
    social = params.get("social", "any")
    return replace(base, max_announce_min=15.0 if social == "fresh" else None,
                   min_community=200 if social == "community" else 0, reject_reused_accounts=social == "clean",
                   min_authors=1 if social == "mentioned" else 0,
                   min_pair_age_strict_min=params["min_age"], min_pair_age_scan_min=params["min_age"],
                   max_pair_age_min=params["max_age"], min_vol_accel_m5_h1=params["min_accel"],
                   min_buy_sell_ratio_m5=params["min_bs5"])


def exit_for(params: dict, base: ExitRules) -> ExitRules:
    return replace(base, exit_mode="FIXED", stop_loss_pct=-params["stop"], take_profit_pct=params["tp"],
                   max_hold_minutes=params["hold"])


def measured_cost(db: sqlite3.Connection, size_sol: float = 0.05) -> CostScenario:
    """Le glissement enregistré à la clôture couvre l'aller ET le retour (écart entre la valeur affichée
    depuis l'entrée et le devis de sortie) : on en compte la moitié de chaque côté, au moins 1 %."""
    rt = [r[0] for r in db.execute("SELECT json_extract(features, '$.rt_quote_pct') FROM observations "
                                   "ORDER BY ts DESC LIMIT 200") if isinstance(r[0], (int, float))] \
        if _has(db, "observations") else []
    if len(rt) >= 10:
        # Vrai coût : devis d'achat et de vente demandés au même instant. Jamais moins de 2,25 % par côté.
        return CostScenario("devis", slip_mult=2.0, slip_floor_pct=min(6.0, max(2.25, sum(rt) / len(rt) / 2)),
                            size_sol=size_sol)
    xs = [r[0] for r in db.execute("SELECT exit_slippage_pct FROM positions WHERE status='CLOSED' "
                                   "AND exit_slippage_pct IS NOT NULL")] if _has(db, "positions") else []
    side = min(6.0, max(1.0, sum(xs) / len(xs) / 2)) if len(xs) >= 10 else 2.0
    return CostScenario("mesuré", slip_mult=2.0, slip_floor_pct=side, size_sol=size_sol)


def _has(db, table: str) -> bool:
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def summary(pnls: list[float]) -> dict:
    """Statistiques d'une suite d'achats (en % de la mise, coûts déduits)."""
    n = len(pnls)
    if not n:
        return {"n": 0}
    gains, losses = sum(x for x in pnls if x > 0), -sum(x for x in pnls if x <= 0)
    return {"n": n, "avg_pct": round(sum(pnls) / n, 2), "win_rate_pct": round(100 * sum(x > 0 for x in pnls) / n, 1),
            "avg_without_best_pct": round((sum(pnls) - max(pnls)) / (n - 1), 2) if n > 1 else None,
            "profit_factor": round(gains / losses, 2) if losses else None}


def p_not_positive(pnls: list[float], draws: int = 4000, seed: int = 7) -> float:
    """Probabilité (bootstrap) que le gain moyen ne soit pas positif."""
    if not pnls:
        return 1.0
    rng = random.Random(seed)
    n = len(pnls)
    return (1 + sum(sum(rng.choices(pnls, k=n)) <= 0 for _ in range(draws))) / (draws + 1)


class Learner:
    def __init__(self, db_path: str, base_entry: EntryRules, base_exit: ExitRules, clock=time.time,
                 store: DataStore | None = None):
        self.store = store or DataStore(db_path)
        self._own = store is None
        self.db = self.store.db
        self.db.executescript(SCHEMA)
        self.base_entry, self.base_exit, self.clock = base_entry, base_exit, clock

    def close(self) -> None:
        if self._own:
            self.store.close()

    # --- lecture ------------------------------------------------------------------
    def policies(self) -> list[Policy]:
        return [Policy(i, b, json.loads(p), s, json.loads(st or "{}"), d, n, json.loads(f or "{}"))
                for i, b, p, s, st, d, n, f in self.db.execute(
                    "SELECT id, born, params, status, stats, decided_at, note, fit FROM policies ORDER BY id")]

    def active(self) -> Policy | None:
        return next((p for p in self.policies() if p.status == "PROMOTED"), None)

    def paths(self) -> list[TokenPath]:
        """Seulement les jetons dont la fenêtre est entièrement écoulée."""
        now = self.clock()
        return [p for p in self.store.load_paths(WINDOW_H) if p.t0 + WINDOW_H * 3600 <= now]

    def _trades(self, paths, entry: EntryRules, exit_: ExitRules, cost) -> list[tuple[float, float]]:
        out = [(p.t0, simulate(p, exit_, cost)) for p in paths if evaluate_entry(p.features, entry, p.source)[0]]
        return [(t, r.pnl_pct) for t, r in out if not r.censored]

    # --- apprentissage --------------------------------------------------------------
    def fit(self, paths, cost) -> tuple[dict, dict] | None:
        """Meilleure règle de la grille sur le passé, pénalisée par son incertitude."""
        exits = {}
        for ev in itertools.product(*(GRID[k] for k in EXIT_KEYS)):
            rule = exit_for(dict(zip(EXIT_KEYS, ev)), self.base_exit)
            exits[ev] = [simulate(p, rule, cost) for p in paths]
        best = None
        for nv in itertools.product(*(GRID[k] for k in ENTRY_KEYS)):
            rule = entry_for(dict(zip(ENTRY_KEYS, nv)), self.base_entry)
            keep = [i for i, p in enumerate(paths) if evaluate_entry(p.features, rule, p.source)[0]]
            if len(keep) < MIN_FIT_TRADES:
                continue
            for ev, sims in exits.items():
                xs = [sims[i].pnl_pct for i in keep if not sims[i].censored]
                if len(xs) < MIN_FIT_TRADES:
                    continue
                s = summary(xs)
                mean = sum(xs) / len(xs)
                score = mean - math.sqrt(sum((x - mean) ** 2 for x in xs) / (len(xs) - 1) / len(xs))
                if score > 0 and s["avg_without_best_pct"] > 0 and (best is None or score > best[0]):
                    best = (score, {**dict(zip(ENTRY_KEYS, nv)), **dict(zip(EXIT_KEYS, ev))}, s)
        return (best[1], best[2]) if best else None

    def _judge(self, p: Policy, paths, cost, tried: int) -> tuple[str, dict, str | None]:
        fresh = [x for x in paths if x.t0 >= p.born]
        trades = sorted(self._trades(fresh, entry_for(p.params, self.base_entry),
                                     exit_for(p.params, self.base_exit), cost))
        stats = summary([x for _, x in trades])
        stats["next_check_at"] = (len(trades) // MILESTONE + 1) * MILESTONE
        if p.status == "PROMOTED":
            since = summary([x for t, x in trades if t >= (p.decided_at or 0)])
            stats["since_promotion"] = since
            if since["n"] >= MIN_FORWARD_AFTER_PROMOTION and since["avg_pct"] <= 0:
                return "RETIRED", stats, "La règle promue s'est remise à perdre."
            return "PROMOTED", stats, p.note
        look = len(trades) // MILESTONE
        checked = p.stats.get("checked_look", 0)
        stats["checked_look"] = max(look, checked)
        if look > checked:
            xs = [x for _, x in trades[:look * MILESTONE]]
            s, prob = summary(xs), p_not_positive(xs)
            base = summary([x for _, x in self._trades(fresh, self.base_entry, self.base_exit, cost)])
            limit = ALPHA / (tried * look * (look + 1))
            stats.update(p_value=round(prob, 4), p_limit=round(limit, 5))
            if (prob <= limit and s["avg_without_best_pct"] > 0 and (s["profit_factor"] or 99) >= 1.2
                    and s["avg_pct"] > base.get("avg_pct", 0.0)):
                return "PROMOTED", stats, f"Preuve suffisante sur {len(xs)} jetons nouveaux."
            if s["avg_pct"] <= 0:
                return "RETIRED", stats, f"Perdante sur {len(xs)} jetons nouveaux."
        if self.clock() - p.born > MAX_AGE_S:
            return "RETIRED", stats, "Pas assez de preuves en 60 jours."
        return "TESTING", stats, p.note

    def step(self) -> dict:
        """Un cycle complet. Retourne les changements de statut, pour les alertes."""
        paths, cost, now = self.paths(), measured_cost(self.db), self.clock()
        changes, known = [], self.policies()
        promoted, updates = self.active(), []
        for p in known:
            if p.status not in ("TESTING", "PROMOTED"):
                continue
            status, stats, note = self._judge(p, paths, cost, len(known))
            if status == "PROMOTED" and p.status != "PROMOTED" and promoted is not None:
                status = "TESTING"          # une seule règle promue à la fois
                stats["checked_look"] = p.stats.get("checked_look", 0)
            if status != p.status:
                changes.append({"id": p.id, "status": status, "note": note, "stats": stats, "params": p.params})
                if status == "PROMOTED":
                    promoted = p
            updates.append((status, json.dumps(stats), note, now if status != p.status else p.decided_at, p.id))
        # Écriture en une fois, après les calculs : la base n'est jamais verrouillée pendant l'apprentissage.
        self.db.executemany("UPDATE policies SET status=?, stats=?, note=?, decided_at=? WHERE id=?", updates)
        self.db.commit()
        known = self.policies()
        testing = [p for p in known if p.status == "TESTING"]
        if len(testing) < MAX_CHALLENGERS and (not known or now - max(p.born for p in known) >= PROPOSE_EVERY_S):
            found = self.fit(paths, cost)
            if found and all(found[0] != p.params for p in known if p.status in ("TESTING", "PROMOTED")):
                cur = self.db.execute("INSERT INTO policies (born, params, status, fit) VALUES (?,?,?,?)",
                                      (now, json.dumps(found[0]), "TESTING", json.dumps(found[1])))
                self.db.commit()
                changes.append({"id": cur.lastrowid, "status": "TESTING", "params": found[0], "stats": {},
                                "note": "Nouvelle règle à l'essai."})
        return {"changes": changes, "paths": len(paths)}

    # --- explication ---------------------------------------------------------------------
    def explain(self) -> dict:
        """Pourquoi des gagnants sont écartés, et ce qu'aurait donné l'achat de TOUS les écartés."""
        paths, cost = self.paths(), measured_cost(self.db)
        groups: dict[str, list] = {}
        rejected, doubled_exits = [], {}
        for p in paths:
            ok, flags = evaluate_entry(p.features, self.base_entry, p.source)
            if ok:
                continue
            r = simulate(p, self.base_exit, cost)
            if r.censored:
                continue
            up = any(price >= 2 * p.p0 and (liq or 0) >= 1000 for _, price, liq in p.snaps)
            row = (up, r.pnl_pct)
            rejected.append(row)
            if up:
                doubled_exits[r.reason] = doubled_exits.get(r.reason, 0) + 1
            for k in {f.split("(")[0] for f in flags}:
                groups.setdefault(k, []).append(row)

        def stat(rows):
            return {"n": len(rows), "doubled": sum(u for u, _ in rows),
                    "avg_if_all_bought_pct": round(sum(x for _, x in rows) / len(rows), 1) if rows else None}
        fresh, stale = [], []
        for p in paths:
            r, age = simulate(p, self.base_exit, cost), p.features.get("soc_profile_min")
            if age is not None and not r.censored:
                up = any(price >= 2 * p.p0 and (liq or 0) >= 1000 for _, price, liq in p.snaps)
                (fresh if age <= 15 else stale).append((up, r.pnl_pct))
        base = [x for _, x in self._trades(paths, self.base_entry, self.base_exit, cost)]
        return {"window_h": WINDOW_H, "slippage_per_side_pct": round(cost.slip_floor_pct, 2),
                "since": min((p.t0 for p in paths), default=None), "rejected": stat(rejected),
                "accepted": summary(base), "doubled_exits": doubled_exits,
                "announced_fresh": stat(fresh), "announced_stale": stat(stale),
                "by_reason": dict(sorted(((k, stat(v)) for k, v in groups.items() if len(v) >= 10),
                                         key=lambda kv: -kv[1]["n"]))}

    def report(self) -> dict:
        return {"policies": [asdict(p) for p in self.policies()], "explain": self.explain(),
                "milestone": MILESTONE}
