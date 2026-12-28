"""Vigie « gros porteurs » : lit sur la blockchain, en lecture seule, les soldes des plus gros détenteurs et les
réserves du pool de chaque jeton sain, et note quand ils vendent ensemble.

L'alarme ne déclenche AUCUNE vente : elle est jugée sur des jetons à venir, selon l'hypothèse 10 de
docs/recherche-long-terme/PROTOCOLE.md. Une lecture en échec vaut « inconnu », jamais une alarme."""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import math
import random
import time
from collections import deque
from dataclasses import dataclass, field

from db import connect
from filters.holders import technical_accounts
from strategy.backtest import TokenPath, simulate

log = logging.getLogger("bot")
PUBLIC_RPC = "https://api.mainnet-beta.solana.com"      # gratuit, sans clé
SOL_MINT = "So11111111111111111111111111111111111111112"
EVERY_S, FOLLOW_S, WINDOW_S = 5.0, 3 * 3600.0, 120.0
ALARM_LEVELS, MAX_TOKENS, MAX_ACCOUNTS = (0.10, 0.20), 21, 100   # deux seuils, jugés séparément
CHECK_AFTER_S, MAX_ERR_PCT, MAX_GAP_S, KEEP_POINTS_S = 600.0, 3.0, 300.0, 7 * 86400.0
QUOTE_SOL, QUOTE_TRIES, CHECK_TRIES, MAX_MOVE = 0.05, 20, 40, 0.01
JUDGE_AT, ALPHA = 100, 0.005
SCHEMA = """
CREATE TABLE IF NOT EXISTS vigie (
  mint TEXT PRIMARY KEY, t0 REAL NOT NULL, spec TEXT NOT NULL, features TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'WATCH', virtual REAL, tries INTEGER NOT NULL DEFAULT 0, err_pct REAL,
  pnl_now REAL, exit_ts REAL, note TEXT
);
CREATE TABLE IF NOT EXISTS vigie_alarms (
  mint TEXT NOT NULL, level REAL NOT NULL, ts REAL NOT NULL, frac REAL NOT NULL, pnl_alarm REAL,
  PRIMARY KEY (mint, level)
);
CREATE TABLE IF NOT EXISTS vigie_points (mint TEXT NOT NULL, ts REAL NOT NULL, price REAL NOT NULL);
CREATE INDEX IF NOT EXISTS vigie_points_mint ON vigie_points(mint, ts);
"""


def watch_spec(report: dict, pool: str | None, mint: str) -> dict | None:
    """Comptes à lire, tirés du rapport RugCheck. None si la paire n'est pas un pool jeton/SOL identifié."""
    mk = next((m for m in report.get("markets") or [] if isinstance(m, dict) and pool and m.get("pubkey") == pool), None)
    if mk is None:
        return None
    vaults = {mk.get("mintA"): mk.get("liquidityA"), mk.get("mintB"): mk.get("liquidityB")}
    tok, sol = vaults.get(mint), vaults.get(SOL_MINT)
    if not (isinstance(tok, str) and isinstance(sol, str)):
        return None
    technical, creator = technical_accounts(report), report.get("creator")
    real = [h for h in report.get("topHolders") or [] if isinstance(h, dict) and isinstance(h.get("address"), str)
            and h.get("owner") not in technical and h["address"] not in technical]
    holders = [h["address"] for h in real[:10]]
    holders += [h["address"] for h in real[10:] if creator and h.get("owner") == creator]
    if not holders:
        return None
    return {"tok": tok, "sol": sol, "holders": holders[:11],
            "creator": creator if isinstance(creator, str) and not any(h.get("owner") == creator for h in real) else None}


@dataclass
class _State:
    last_ts: float = 0.0
    balances: list | None = None
    vault: int = 0
    window: deque = field(default_factory=deque)       # (ts, total détenu avant, vendu dans le pool)
    point: tuple[float, float] | None = None
    alarm_ts: float = -1e18


def sold_into_pool(before: list, after: list, vault_before: int, vault_after: int) -> int:
    """Jetons vendus : baisses de solde, dans la limite de ce que la réserve du pool a reçu."""
    drops = sum(max(0, (b or 0) - (a or 0)) for b, a in zip(before, after))
    return min(drops, max(0, vault_after - vault_before))


class Vigie:
    def __init__(self, db_path: str, rpc, jupiter, exit_rules, cost, clock=time.time):
        """`cost` : fonction (base) -> CostScenario, la même que l'apprentissage."""
        self.db = connect(str(db_path))
        self.db.executescript(SCHEMA)
        self.rpc, self.jup, self.rules, self.cost, self.clock = rpc, jupiter, exit_rules, cost, clock
        self._st: dict[str, _State] = {}
        self.failures = 0

    # --- suivi ----------------------------------------------------------------------
    def add(self, mint: str, spec: dict | None, features: dict) -> bool:
        if not spec:
            return False
        full = self.db.execute("SELECT COUNT(*) FROM vigie WHERE status='WATCH'").fetchone()[0] >= MAX_TOKENS
        if full:
            return False
        keep = {k: features.get(k) for k in ("source", "impact_pct", "vol_pct", "vol_source")}
        n = self.db.execute("INSERT OR IGNORE INTO vigie (mint, t0, spec, features) VALUES (?,?,?,?)",
                            (mint, self.clock(), json.dumps(spec), json.dumps(keep))).rowcount
        self.db.commit()
        return n == 1

    async def _read(self, groups: list[tuple[str, dict]]) -> dict[str, list] | None:
        """Soldes bruts de chaque groupe de comptes, lus ensemble. None si la lecture échoue ; compte fermé = 0."""
        out: dict[str, list] = {}
        batch: list[tuple[str, list]] = []

        async def flush():
            if not batch:
                return
            accounts = [a for _, xs in batch for a in xs]
            res = await self.rpc.call("getMultipleAccounts", [accounts, {
                "encoding": "base64", "commitment": "confirmed", "dataSlice": {"offset": 64, "length": 8}}])
            values = res["value"]
            if len(values) != len(accounts):
                raise ValueError("réponse incomplète")
            nums = [None if v is None else int.from_bytes(base64.b64decode(v["data"][0]), "little") for v in values]
            for m, xs in batch:
                out[m], nums = nums[:len(xs)], nums[len(xs):]
            batch.clear()
        for mint, spec in groups:
            accounts = [spec["tok"], spec["sol"], *spec["holders"]]
            if sum(len(x) for _, x in batch) + len(accounts) > MAX_ACCOUNTS:
                await flush()
            batch.append((mint, accounts))
        await flush()
        return out

    async def _creator_account(self, mint: str, spec: dict) -> None:
        """Compte de jetons du créateur, s'il n'est pas parmi les gros détenteurs. Facultatif."""
        creator, spec["creator"] = spec["creator"], None
        try:
            res = await self.rpc.call("getTokenAccountsByOwner", [creator, {"mint": mint}, {"encoding": "jsonParsed"}])
            spec["holders"] += [a["pubkey"] for a in res["value"][:1] if a["pubkey"] not in spec["holders"]]
        except Exception:
            pass
        self.db.execute("UPDATE vigie SET spec=? WHERE mint=?", (json.dumps(spec), mint))
        self.db.commit()

    async def _mid(self, mint: str) -> float | None:
        """Prix médian Jupiter, en lamports par unité brute : achat et revente demandés ensemble."""
        buy, sell = await self.jup.roundtrip(mint, QUOTE_SOL)
        try:
            got, back = int(buy["outAmount"]), int(sell["outAmount"])
            return math.sqrt(QUOTE_SOL * 1e9 * back) / got if got and back else None
        except (TypeError, KeyError, ValueError):
            return None

    async def _calibrate(self, row, read: dict) -> None:
        """Étalonne (1re fois) ou contrôle le prix lu. Le devis n'est retenu que si la réserve n'a pas bougé
        de plus de 1 % pendant la demande : sinon on comparerait deux instants différents."""
        mint, _, spec, virtual, *_ = row
        self.db.execute("UPDATE vigie SET tries=tries+1 WHERE mint=?", (mint,))
        self.db.commit()
        mid = await self._mid(mint)
        if not mid:
            return
        try:
            tok, sol, *_ = (await self._read([(mint, spec)]))[mint]
        except Exception:
            return
        if not tok or not sol or abs(tok / read[mint][0] - 1) > MAX_MOVE:
            return
        if virtual is None:
            self.db.execute("UPDATE vigie SET virtual=? WHERE mint=?", (mid * tok - sol, mint))
        else:
            self.db.execute("UPDATE vigie SET err_pct=? WHERE mint=?",
                            (round(abs((sol + virtual) / tok / mid - 1) * 100, 3), mint))
        self.db.commit()

    async def tick(self) -> int:
        """Une lecture de tous les jetons suivis. Retourne le nombre de jetons lus."""
        now = self.clock()
        rows = self.db.execute("SELECT mint, t0, spec, virtual, tries, err_pct FROM vigie "
                               "WHERE status='WATCH'").fetchall()
        for mint, t0, *_ in [r for r in rows if now - r[1] > FOLLOW_S]:
            self._finish(mint)
        rows = [(m, t0, json.loads(s), v, n, e) for m, t0, s, v, n, e in rows if now - t0 <= FOLLOW_S]
        if not rows:
            return 0
        for r in rows:
            if r[2].get("creator"):
                await self._creator_account(r[0], r[2])
        try:
            read = await self._read([(r[0], r[2]) for r in rows])
            self.failures = 0
        except Exception as e:
            self.failures += 1
            log.warning("lecture de la blockchain en échec : %s", type(e).__name__)
            return 0
        now = self.clock()
        for mint, _, _, virtual, *_ in rows:
            tok, sol, *held = read[mint]
            if not tok or not sol:
                continue                                   # réserve illisible ou vide : inconnu
            self._watch_sales(mint, now, tok, held)
            if virtual is not None and sol + virtual > 0:
                self._point(mint, now, (sol + virtual) / tok)
        self.db.commit()
        due = [r for r in rows if read[r[0]][0] and read[r[0]][1] and (
            (r[3] is None and r[4] < QUOTE_TRIES)
            or (r[3] is not None and r[5] is None and now - r[1] >= CHECK_AFTER_S and r[4] < CHECK_TRIES))]
        if due:                                            # un seul jeton par lecture : les autres n'attendent pas
            await self._calibrate(min(due, key=lambda r: r[4]), read)
        return len(rows)

    def _watch_sales(self, mint: str, now: float, vault: int, held: list) -> None:
        st = self._st.setdefault(mint, _State())
        if st.balances is not None and len(st.balances) == len(held) and now - st.last_ts <= WINDOW_S:
            st.window.append((now, sum(b or 0 for b in st.balances),
                              sold_into_pool(st.balances, held, st.vault, vault)))
        else:
            st.window.clear()                              # trou de lecture : on repart de zéro
        st.last_ts, st.balances, st.vault = now, held, vault
        while st.window and now - st.window[0][0] >= WINDOW_S:
            st.window.popleft()
        if not st.window or not st.window[0][1]:
            return
        frac = sum(s for _, _, s in st.window) / st.window[0][1]
        for level in ALARM_LEVELS:
            if frac >= level and self.db.execute("INSERT OR IGNORE INTO vigie_alarms (mint, level, ts, frac) VALUES (?,?,?,?)",
                                                 (mint, level, now, round(min(1.0, frac), 4))).rowcount:
                st.alarm_ts = now
                log.info("vigie : les gros porteurs de %s ont vendu %.0f %% en 2 min (mesure seule)", mint, frac * 100)

    def _point(self, mint: str, now: float, price: float) -> None:
        """Garde un point quand le prix bouge de 0,5 %, et au moins toutes les 30 s."""
        st = self._st.setdefault(mint, _State())
        if st.point and now - st.alarm_ts >= 30 and now - st.point[0] < 30 and abs(price / st.point[1] - 1) < 0.005:
            return
        st.point = (now, price)
        self.db.execute("INSERT INTO vigie_points VALUES (?,?,?)", (mint, now, price))

    # --- jugement -------------------------------------------------------------------
    def _finish(self, mint: str) -> None:
        self._st.pop(mint, None)
        feats, err = self.db.execute("SELECT features, err_pct FROM vigie WHERE mint=?", (mint,)).fetchone()
        pts = self.db.execute("SELECT ts, price FROM vigie_points WHERE mint=? ORDER BY ts", (mint,)).fetchall()
        status, note, now_pnl, exit_ts = "DONE", None, None, None
        if err is None or err > MAX_ERR_PCT or len(pts) < 2:
            note = "prix non vérifié"
        else:
            cost = self.cost(self.db)
            snaps = [(t, p, None) for t, p in pts[1:]]
            path = TokenPath(mint, pts[0][0], pts[0][1], 0.0, json.loads(feats), snaps)
            res = simulate(path, self.rules, cost)
            times = [t for t, _ in pts if t <= res.t_exit]
            if res.censored or max((b - a for a, b in zip(times, times[1:])), default=0) > MAX_GAP_S:
                note = "lecture interrompue"
            else:
                now_pnl, exit_ts = res.pnl_pct, res.t_exit
                for level, alarm in self.db.execute("SELECT level, ts FROM vigie_alarms WHERE mint=?", (mint,)).fetchall():
                    sell = next((i for i, s in enumerate(snaps) if s[0] > alarm), None)
                    if sell is None or pts[0][0] >= alarm or snaps[sell][0] >= res.t_exit:
                        continue
                    path.snaps = snaps[:sell + 1]          # vente totale à la lecture qui suit l'alarme
                    self.db.execute("UPDATE vigie_alarms SET pnl_alarm=? WHERE mint=? AND level=?",
                                    (simulate(path, self.rules, cost).pnl_pct, mint, level))
        self.db.execute("UPDATE vigie SET status=?, note=?, pnl_now=?, exit_ts=? WHERE mint=?",
                        (status, note, now_pnl, exit_ts, mint))
        self.db.execute("DELETE FROM vigie_points WHERE ts<?", (self.clock() - KEEP_POINTS_S,))
        self.db.commit()

    def report(self) -> dict:
        one = lambda sql: self.db.execute(sql).fetchone()[0]  # noqa: E731
        out = {"watching": one("SELECT COUNT(*) FROM vigie WHERE status='WATCH'"), "followed": one("SELECT COUNT(*) FROM vigie"),
               "price_checked": one("SELECT COUNT(*) FROM vigie WHERE err_pct IS NOT NULL"),
               "price_ok": one(f"SELECT COUNT(*) FROM vigie WHERE err_pct<={MAX_ERR_PCT}"), "judge_at": JUDGE_AT, "levels": []}
        for level in ALARM_LEVELS:
            rows = self.db.execute("SELECT v.pnl_now, a.pnl_alarm FROM vigie_alarms a JOIN vigie v USING (mint) WHERE a.level=? "
                                   "AND a.pnl_alarm IS NOT NULL ORDER BY v.t0", (level,)).fetchall()
            first = rows[:JUDGE_AT]
            avg = lambda i: round(sum(r[i] for r in first) / len(first), 2) if first else None  # noqa: E731, B023
            out["levels"].append({
                "level_pct": round(level * 100), "alarms": one(f"SELECT COUNT(*) FROM vigie_alarms WHERE level={level}"),
                "judged": len(rows), "avg_now_pct": avg(0), "avg_alarm_pct": avg(1),
                "verdict": verdict([a - n for n, a in first]) if len(first) == JUDGE_AT else None})
        return out

    def close(self) -> None:
        self.db.close()


def verdict(diffs: list[float], draws: int = 20_000) -> dict:
    """Examen unique : écart moyen > 0 avec P < 0,5 % (deux seuils essayés), et encore > 0 sans les 5 meilleurs écarts."""
    rnd, n = random.Random(10), len(diffs)
    p = sum(sum(rnd.choices(diffs, k=n)) <= 0 for _ in range(draws)) / draws
    rest = sorted(diffs)[:-5]
    return {"p": p, "avg_diff": round(sum(diffs) / n, 2), "without_best5": round(sum(rest) / len(rest), 2),
            "proven": p < ALPHA and sum(rest) > 0}


async def watch_whales(bot) -> None:
    """Tâche indépendante : ne retarde ni les analyses ni les ventes."""
    while True:
        try:
            await bot.vigie.tick()
            if bot.vigie.failures == 12:                   # une minute sans réponse
                bot.incidents.add("PANNE", "lecture de la blockchain indisponible")
        except Exception:
            log.exception("vigie en échec (ignorée)")
        await asyncio.sleep(EVERY_S)
