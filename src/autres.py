"""Mesure des memecoins de Base et BNB Chain (hypothèse 14). MESURE SEULE : aucun achat, même fictif.

Chaque nouvelle paire est examinée à partir de 30 min d'âge. Les jetons qui passent les contrôles sont
suivis 24 h, puis comparés à ceux de Solana avec le même calcul. Une donnée de sécurité absente n'est
jamais prise pour un bon signe : le jeton est réexaminé, puis abandonné.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime

from db import connect
from fetchers.base import ApiClient, TokenBucket
from strategy.backtest import RUG_LIQUIDITY_USD, CostScenario, TokenPath, simulate
from strategy.exit import ExitRules
from vigie import JUDGE_AT, largest_gap, verdict

log = logging.getLogger(__name__)
CHAINS = {"base": ("Base", 8453), "bsc": ("BNB", 56)}      # même nom chez DexScreener et GeckoTerminal
TICK_S, DISCOVER_EVERY_S, FOLLOW_S, KEEP_S = 60.0, 300.0, 24 * 3600.0, 30 * 86400.0
STAGES_MIN = (30.0, 60.0, 120.0, 240.0)
MAX_AGE_MIN, MIN_LIQUIDITY_USD, MAX_TAX = 7 * 1440.0, 15_000.0, 0.05
MIN_TXNS_H1, MIN_SELLS_H1 = 30, 5                        # écarte les jetons créés en série, sans vrais échanges
CHECKS_PER_TICK, BATCH, MAX_GAP_S, ALPHA_CHAIN = 5, 30, 600.0, 0.0025
SLIP_PCT = 1.25                                            # + 1 % de frais de pool = 2,25 % par côté
RULES = ExitRules(exit_mode="FIXED", stop_loss_pct=-25.0, take_profit_pct=100.0, tp1_pct=None,
                  stagnation_min=1e9, max_hold_minutes=120.0)
BURN = {"0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"}
# Contrats communs où dorment les réserves des pools v4 (Uniswap Base et BNB, PancakeSwap Infinity).
POOLS = {"0x498581ff718922c3f8e6a244956af099b2652b2b", "0x28e2ea090877bf75740558f6bfb36a5ffee9e9df",
         "0x238a358808379702088667322f80ac48bad5e6c4"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS autres (
  chain TEXT NOT NULL, token TEXT NOT NULL, next_at REAL NOT NULL, tries INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'WAIT', note TEXT, t0 REAL, p0 REAL, pair TEXT, tax REAL, lp_known INTEGER,
  pnl REAL, top_x REAL, end_x REAL, seen REAL NOT NULL, PRIMARY KEY (chain, token)
);
CREATE INDEX IF NOT EXISTS autres_due ON autres(status, next_at);
CREATE TABLE IF NOT EXISTS autres_prix (chain TEXT NOT NULL, token TEXT NOT NULL, ts REAL NOT NULL, price REAL NOT NULL, liq REAL);
CREATE INDEX IF NOT EXISTS autres_prix_i ON autres_prix(chain, token, ts);
"""


def _num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def security(gp: dict | None, hp: dict | None, pair: str, max_top10_pct: float, min_lp_pct: float) -> tuple[str, str | None, dict]:
    """(OK | REFUS | INCONNU, motif, mesures) à partir de GoPlus et de Honeypot.is."""
    if not gp or not hp:
        return "INCONNU", "contrôle indisponible", {}
    if (hp.get("honeypotResult") or {}).get("isHoneypot") is True or gp.get("is_honeypot") == "1" or gp.get("cannot_sell_all") == "1":
        return "REFUS", "revente bloquée", {}
    for key, why in (("is_mintable", "création de jetons possible"), ("transfer_pausable", "échanges bloquables"),
                     ("is_blacklisted", "liste noire"), ("slippage_modifiable", "taxe modifiable"),
                     ("hidden_owner", "propriétaire caché"), ("can_take_back_ownership", "contrôle récupérable"),
                     ("is_proxy", "contrat modifiable")):
        if gp.get(key) == "1":
            return "REFUS", why, {}
    if gp.get("is_open_source") == "0":
        return "REFUS", "contrat non publié", {}
    sim = hp.get("simulationResult") or {}
    taxes = [_num(sim.get("buyTax")), _num(sim.get("sellTax"))]
    if hp.get("simulationSuccess") is not True or None in taxes or (hp.get("honeypotResult") or {}).get("isHoneypot") is not False:
        return "INCONNU", "revente non vérifiable", {}
    tax = max([t / 100 for t in taxes] + [_num(gp.get(k)) or 0.0 for k in ("buy_tax", "sell_tax")])
    if tax > MAX_TAX:
        return "REFUS", "taxe trop forte", {}
    if (hp.get("summary") or {}).get("risk") in ("high", "very_high", "honeypot"):
        return "REFUS", "risque élevé (Honeypot.is)", {}
    if gp.get("is_open_source") != "1" or any(gp.get(k) != "0" for k in (
            "is_honeypot", "is_mintable", "is_proxy", "transfer_pausable", "is_blacklisted", "slippage_modifiable",
            "hidden_owner", "can_take_back_ownership")):
        return "INCONNU", "contrat incomplet", {}
    holders = gp.get("holders") or []
    if not holders:
        return "INCONNU", "détenteurs inconnus", {}
    free = BURN | POOLS | {pair.lower()}
    shares = [_num(h.get("percent")) for h in holders
              if str(h.get("address")).lower() not in free and str(h.get("is_locked")) != "1"]
    if None in shares:
        return "INCONNU", "détenteurs inconnus", {}
    top10 = 100 * sum(sorted(shares, reverse=True)[:10])
    if top10 > max_top10_pct:
        return "REFUS", "trop concentré", {"top10": top10}
    lp = [(_num(h.get("percent")), str(h.get("is_locked")) == "1" or str(h.get("address")).lower() in BURN)
          for h in gp.get("lp_holders") or []]
    known = bool(lp) and None not in [p for p, _ in lp] and len(pair) == 42 and gp.get("lp_total_supply") not in (None, "", "0") \
        and not any(h.get("NFT_list") for h in gp["lp_holders"])
    if known and 100 * sum(p for p, locked in lp if locked) < min_lp_pct:
        return "REFUS", "liquidité non verrouillée", {"top10": top10}
    return "OK", None, {"tax": tax, "lp_known": int(known), "top10": top10}


def outcome(t0: float, p0: float, snaps: list, tax: float = 0.0) -> dict | None:
    """Même calcul pour toutes les blockchains. None : lecture incomplète, jeton non jugé."""
    snaps = [s for s in snaps if s[1] and t0 < s[0] <= t0 + FOLLOW_S + 2 * TICK_S]
    if not snaps:
        return None
    res = simulate(TokenPath("x", t0, p0, 0.0, {"impact_pct": 0.0}, snaps), RULES,
                   CostScenario("autres", slip_floor_pct=SLIP_PCT + 100 * tax, tip_sol=0.0))
    if res.censored or largest_gap([t0] + [s[0] for s in snaps], res.t_exit) > MAX_GAP_S:
        return None
    if snaps[-1][0] < t0 + 23 * 3600 and res.reason != "RUGGED":
        return None
    real = [p for _, p, liq in snaps if liq is None or liq >= RUG_LIQUIDITY_USD]
    dead = snaps[-1][2] is not None and snaps[-1][2] < RUG_LIQUIDITY_USD
    return {"pnl": res.pnl_pct, "top_x": max(real, default=0.0) / p0, "end_x": 0.0 if dead else snaps[-1][1] / p0}


def group(rows: list[tuple[float, float, float]]) -> dict:
    """Bilan des 100 premiers jetons jugés : (pnl, plus haut, fin)."""
    first = rows[:JUDGE_AT]
    n = len(first)
    return {"judged": len(rows), "doubled_pct": round(100 * sum(r[1] >= 2 for r in first) / n, 1) if n else None,
            "halved_pct": round(100 * sum(r[2] < 0.5 for r in first) / n, 1) if n else None,
            "avg_pct": round(sum(r[0] for r in first) / n, 2) if n else None,
            "verdict": verdict([r[0] for r in first], alpha=ALPHA_CHAIN) if n == JUDGE_AT else None}


class AutresChaines:
    def __init__(self, db_path: str, dex, gecko, client, max_top10_pct: float, min_lp_pct: float, clock=time.time):
        self.db = connect(str(db_path))
        self.db.executescript(SCHEMA)
        self.db.isolation_level = None                     # écriture immédiate : jamais de verrou gardé pendant un appel réseau
        self.dex, self.gecko, self.clock = dex, gecko, clock
        self.max_top10_pct, self.min_lp_pct = max_top10_pct, min_lp_pct
        self.goplus = ApiClient("https://api.gopluslabs.io/api/v1", TokenBucket(10, 60, burst=2), client, retries=2)
        self.honeypot = ApiClient("https://api.honeypot.is/v2", TokenBucket(20, 60, burst=4), client, retries=2)
        self._next_discovery, self.failures = 0.0, 0

    # --- découverte ---------------------------------------------------------------------
    def add(self, chain: str, token, created: float | None = None) -> bool:
        if chain not in CHAINS or not isinstance(token, str) or len(token) != 42 or not token.startswith("0x"):
            return False
        now = self.clock()
        return self.db.execute("INSERT OR IGNORE INTO autres (chain, token, next_at, seen) VALUES (?,?,?,?)",
                               (chain, token.lower(), max(now, (created or 0) + STAGES_MIN[0] * 60), now)).rowcount == 1

    async def discover(self) -> int:
        added = 0
        for chain in CHAINS:
            rows = []
            for kind in ("new_pools", "trending_pools"):
                data = await self.gecko.get(f"/networks/{chain}/{kind}", page=1)
                rows += (data.get("data") or []) if isinstance(data, dict) else []
            for p in rows:
                try:
                    token = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
                    created = datetime.fromisoformat(p["attributes"]["pool_created_at"].replace("Z", "+00:00")).timestamp()
                except (KeyError, TypeError, IndexError, AttributeError, ValueError):
                    continue
                added += self.add(chain, token, created)
        for path in ("/token-profiles/latest/v1", "/token-boosts/latest/v1", "/token-boosts/top/v1", "/ads/latest/v1"):
            for d in await self.dex.profiles.get(path) or []:
                if isinstance(d, dict):
                    added += self.add(d.get("chainId"), d.get("tokenAddress"))
        return added

    # --- examen -------------------------------------------------------------------------
    async def _pairs(self, chain: str, tokens: list[str]) -> dict[str, list[dict]] | None:
        data = await self.dex.pairs.get(f"/tokens/v1/{chain}/{','.join(tokens)}")
        if not isinstance(data, list):
            return None                                    # panne : aucun jeton n'est jugé sur une réponse absente
        out: dict[str, list[dict]] = {t: [] for t in tokens}
        for p in data:
            t = str(((p or {}).get("baseToken") or {}).get("address")).lower()
            if t in out:
                out[t].append(p)
        return out

    def _later(self, chain: str, token: str, tries: int, note: str) -> None:
        if tries + 1 >= len(STAGES_MIN):
            self._set(chain, token, status="REFUS", note=note)
        else:
            wait = (STAGES_MIN[tries + 1] - STAGES_MIN[tries]) * 60
            self._set(chain, token, tries=tries + 1, note=note, next_at=self.clock() + wait)

    def _set(self, chain: str, token: str, **kv) -> None:
        self.db.execute(f"UPDATE autres SET {', '.join(k + '=?' for k in kv)} WHERE chain=? AND token=?", (*kv.values(), chain, token))

    async def examine(self) -> None:
        checks = 0
        for chain, (_, chain_id) in CHAINS.items():
            due = self.db.execute("SELECT token, tries FROM autres WHERE chain=? AND status='WAIT' AND next_at<=? "
                                  "ORDER BY next_at LIMIT ?", (chain, self.clock(), BATCH)).fetchall()
            found = await self._pairs(chain, [t for t, _ in due]) if due else {}
            if found is None:
                continue
            for token, tries in due:
                now, pairs = self.clock(), found[token]
                created = [p["pairCreatedAt"] / 1000 for p in pairs if isinstance(p.get("pairCreatedAt"), (int, float))]
                best = max(pairs, key=lambda p: _num((p.get("liquidity") or {}).get("usd")) or 0.0, default=None)
                liq = _num((best.get("liquidity") or {}).get("usd")) if best else None
                price = _num(best.get("priceUsd")) if best else None
                if not created or not price or liq is None or liq < MIN_LIQUIDITY_USD:
                    self._later(chain, token, tries, "liquidité insuffisante")
                    continue
                h1 = (best.get("txns") or {}).get("h1") or {}
                buys, sells = _num(h1.get("buys")) or 0, _num(h1.get("sells")) or 0
                age = (now - min(created)) / 60
                if age > MAX_AGE_MIN:
                    self._set(chain, token, status="REFUS", note="jeton ancien")
                    continue
                if age < STAGES_MIN[0]:
                    self._set(chain, token, next_at=min(created) + STAGES_MIN[0] * 60)
                    continue
                if buys + sells < MIN_TXNS_H1 or sells < MIN_SELLS_H1:
                    self._later(chain, token, tries, "pas de vrais échanges")
                    continue
                if checks >= CHECKS_PER_TICK:
                    continue                               # repris au passage suivant, sans perdre d'essai
                checks += 1
                pair = str(best.get("pairAddress"))
                gp = await self.goplus.get(f"/token_security/{chain_id}", contract_addresses=token)
                gp = ((gp or {}).get("result") or {}).get(token) if isinstance(gp, dict) else None
                hp = await self.honeypot.get("/IsHoneypot", address=token, chainID=chain_id) if gp else None
                state, why, m = security(gp, hp if isinstance(hp, dict) else None, pair, self.max_top10_pct, self.min_lp_pct)
                if state == "INCONNU":
                    self._later(chain, token, tries, why)
                elif state == "REFUS":
                    self._set(chain, token, status="REFUS", note=why)
                else:
                    self._set(chain, token, status="FOLLOW", note=None, t0=now, p0=price, pair=pair,
                              tax=m["tax"], lp_known=m["lp_known"])

    # --- suivi --------------------------------------------------------------------------
    async def follow(self) -> int:
        n = 0
        for chain in CHAINS:
            rows = self.db.execute("SELECT token, pair FROM autres WHERE chain=? AND status='FOLLOW' ORDER BY t0", (chain,)).fetchall()
            for i in range(0, len(rows), BATCH):
                part = dict(rows[i:i + BATCH])
                found = await self._pairs(chain, list(part))
                for token, pairs in (found or {}).items():
                    p = next((p for p in pairs if str(p.get("pairAddress")) == part[token]), None)
                    price = _num(p.get("priceUsd")) if p else None
                    if price:
                        self.db.execute("INSERT INTO autres_prix VALUES (?,?,?,?,?)", (
                            chain, token, self.clock(), price, _num((p.get("liquidity") or {}).get("usd"))))
                        n += 1
        now = self.clock()
        for chain, token, t0, p0, tax in self.db.execute(
                "SELECT chain, token, t0, p0, tax FROM autres WHERE status='FOLLOW' AND t0<=?", (now - FOLLOW_S,)).fetchall():
            o = outcome(t0, p0, self.db.execute("SELECT ts, price, liq FROM autres_prix WHERE chain=? AND token=? ORDER BY ts",
                                                (chain, token)).fetchall(), tax or 0.0)
            self._set(chain, token, status="DONE" if o else "INCOMPLET", **(o or {"note": "lecture interrompue"}))
        return n

    async def tick(self) -> None:
        now = self.clock()
        await self.follow()
        if now >= self._next_discovery:
            self._next_discovery = now + DISCOVER_EVERY_S
            await self.discover()
            self.db.execute("DELETE FROM autres_prix WHERE ts<?", (now - KEEP_S,))
            self.db.execute("DELETE FROM autres WHERE status='REFUS' AND seen<?", (now - KEEP_S,))
        await self.examine()

    # --- bilan --------------------------------------------------------------------------
    def _solana(self, since: float) -> dict:
        rows, until = [], self.clock() - FOLLOW_S
        try:
            obs = self.db.execute("SELECT mint, MIN(ts), price_usd, json_extract(features,'$.pair_age_min') FROM observations "
                                  "GROUP BY mint HAVING MIN(ts)>=? AND MIN(ts)<=? ORDER BY MIN(ts)", (since, until)).fetchall()
        except Exception:                                  # table absente : le bot n'a encore rien observé
            obs = []
        for mint, t0, p0, age in obs:
            if not p0 or not isinstance(age, (int, float)) or not STAGES_MIN[0] <= age <= MAX_AGE_MIN:
                continue
            o = outcome(t0, p0, self.db.execute("SELECT ts, price_usd, liquidity_usd FROM snapshots WHERE mint=? AND ts>? AND ts<=? "
                                                "ORDER BY ts", (mint, t0, t0 + FOLLOW_S + 120)).fetchall())
            if o:
                rows.append((o["pnl"], o["top_x"], o["end_x"]))
        return group(rows)

    def report(self) -> dict:
        out = {"judge_at": JUDGE_AT, "chains": []}
        since = self.db.execute("SELECT MIN(seen) FROM autres").fetchone()[0]
        for chain, (name, _) in CHAINS.items():
            counts = dict(self.db.execute("SELECT status, COUNT(*) FROM autres WHERE chain=? GROUP BY status", (chain,)).fetchall())
            rows = self.db.execute("SELECT pnl, top_x, end_x FROM autres WHERE chain=? AND status='DONE' ORDER BY t0", (chain,)).fetchall()
            out["chains"].append({
                "name": name, "seen": sum(counts.values()), "refused": counts.get("REFUS", 0), "following": counts.get("FOLLOW", 0),
                "incomplete": counts.get("INCOMPLET", 0),
                "lp_unknown": self.db.execute("SELECT COUNT(*) FROM autres WHERE chain=? AND lp_known=0", (chain,)).fetchone()[0],
                "reasons": dict(self.db.execute("SELECT note, COUNT(*) FROM autres WHERE chain=? AND status='REFUS' GROUP BY note "
                                                "ORDER BY 2 DESC LIMIT 6", (chain,)).fetchall()), **group(rows)})
        out["solana"] = self._solana(since) if since else group([])
        return out

    def close(self) -> None:
        self.db.close()


async def watch_autres(bot) -> None:
    """Tâche indépendante : ne retarde ni les analyses ni les ventes."""
    while True:
        try:
            await bot.autres.tick()
            bot.autres.failures = 0
        except Exception:
            bot.autres.failures += 1
            log.exception("mesure Base et BNB en échec (ignorée)")
            if bot.autres.failures == 10:
                bot.incidents.add("PANNE", "mesure Base et BNB indisponible")
        await asyncio.sleep(TICK_S)
