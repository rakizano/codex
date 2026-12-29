"""Mesure Base et BNB : jamais un achat, jamais une donnée absente prise pour un bon signe."""
import asyncio

import pytest

from autres import FOLLOW_S, STAGES_MIN, AutresChaines, group, outcome, security

TOKEN, PAIR = "0x" + "a" * 40, "0x" + "b" * 40
T0 = 1_000_000_000.0


def _gp(**kw):
    d = {k: "0" for k in ("is_honeypot", "is_mintable", "is_proxy", "transfer_pausable", "is_blacklisted",
                          "slippage_modifiable", "hidden_owner", "can_take_back_ownership")}
    return {**d, "is_open_source": "1", "buy_tax": "", "sell_tax": "", "holders": [
        {"address": PAIR, "percent": "0.6", "is_locked": 0}, {"address": "0x" + "c" * 40, "percent": "0.05", "is_locked": 0}], **kw}


def _hp(**kw):
    return {"simulationSuccess": True, "honeypotResult": {"isHoneypot": False}, "summary": {"risk": "low"},
            "simulationResult": {"buyTax": 0, "sellTax": 0}, **kw}


def _sec(gp, hp):
    return security(gp, hp, PAIR, 30.0, 90.0)[:2]


def test_clean_token_passes_and_unreadable_lock_is_flagged():
    state, _, m = security(_gp(), _hp(), PAIR, 30.0, 90.0)
    assert state == "OK" and m["lp_known"] == 0 and m["top10"] == pytest.approx(5)   # le pool ne compte pas


@pytest.mark.parametrize("gp, hp, why", [
    (_gp(is_mintable="1"), _hp(), "création de jetons possible"),
    (_gp(), _hp(honeypotResult={"isHoneypot": True}), "revente bloquée"),
    (_gp(), _hp(simulationResult={"buyTax": 0, "sellTax": 12}), "taxe trop forte"),
    (_gp(), _hp(summary={"risk": "high"}), "risque élevé (Honeypot.is)"),
    (_gp(holders=[{"address": "0x" + "d" * 40, "percent": "0.5"}]), _hp(), "trop concentré"),
    (_gp(lp_total_supply="10", lp_holders=[{"address": "0x" + "d" * 40, "percent": "1", "is_locked": 0}]), _hp(), "liquidité non verrouillée"),
])
def test_dangerous_tokens_are_refused(gp, hp, why):
    assert _sec(gp, hp) == ("REFUS", why)


@pytest.mark.parametrize("gp, hp", [
    (None, _hp()), (_gp(), None), (_gp(holders=[]), _hp()), (_gp(is_mintable=None), _hp()), (_gp(is_open_source=None), _hp()),
    (_gp(), _hp(simulationSuccess=False)), (_gp(), _hp(simulationResult=None)), (_gp(), _hp(honeypotResult=None)),
])
def test_missing_data_is_never_a_pass(gp, hp):
    assert _sec(gp, hp)[0] == "INCONNU"


def _snaps(f, minutes=24 * 60, liq=20_000):
    return [(T0 + 60 * i, f(i), liq) for i in range(1, minutes + 1)]


def test_outcome_double_stop_rug_and_gaps():
    o = outcome(T0, 1.0, _snaps(lambda i: 1 + i / 20))
    assert o["pnl"] > 95 and o["top_x"] > 2
    assert outcome(T0, 1.0, _snaps(lambda i: 1 - i / 2000))["pnl"] < -5
    assert outcome(T0, 1.0, _snaps(lambda i: 1.0))["pnl"] == pytest.approx(-4.5, abs=0.2)       # frais seuls
    assert outcome(T0, 1.0, _snaps(lambda i: 1.0), tax=0.05)["pnl"] < -13                        # la taxe compte
    rug = _snaps(lambda i: 1.0, 30) + [(T0 + 31 * 60, 0.001, 10)]
    assert outcome(T0, 1.0, rug)["pnl"] < -95 and outcome(T0, 1.0, rug)["end_x"] == 0
    assert outcome(T0, 1.0, _snaps(lambda i: 1.0, 600)) is None                                   # suivi interrompu
    assert outcome(T0, 1.0, [s for s in _snaps(lambda i: 1.0) if not 600 < s[0] - T0 < 1800]) is None
    assert outcome(T0, 1.0, []) is None


def test_verdict_waits_for_a_hundred_then_ignores_the_rest():
    assert group([(10.0, 2.5, 1.0)] * 99)["verdict"] is None
    g = group([(10.0, 2.5, 1.0)] * 100 + [(-90.0, 1.0, 0.0)] * 50)
    assert g["verdict"]["proven"] and g["avg_pct"] == 10 and g["doubled_pct"] == 100 and g["judged"] == 150
    lucky = group([(-20.0, 1.0, 0.1)] * 95 + [(900.0, 9.0, 1.0)] * 5)
    assert lucky["avg_pct"] > 0 and not lucky["verdict"]["proven"]


class Api:
    def __init__(self, fn):
        self.fn, self.calls = fn, []

    async def get(self, path, **params):
        self.calls.append(path)
        return self.fn(path, params)


def _bench(gp=None, hp=None, sells=30, liq=20_000, age_min=0):
    now, state = [T0], {"price": 1.0, "up": True}

    def pairs(path, _):
        if not state["up"]:
            return None
        if "/tokens/v1/bsc/" not in path or TOKEN not in path:
            return []
        return [{"pairAddress": PAIR, "baseToken": {"address": TOKEN.upper().replace("0X", "0x")}, "priceUsd": str(state["price"]),
                 "liquidity": {"usd": liq}, "pairCreatedAt": (T0 - age_min * 60) * 1000, "txns": {"h1": {"buys": 40, "sells": sells}}}]
    dex = type("Dex", (), {"pairs": Api(pairs), "profiles": Api(lambda p, _: [{"chainId": "solana", "tokenAddress": "x"}])})()
    gecko = Api(lambda p, _: {"data": [{"relationships": {"base_token": {"data": {"id": "bsc_" + TOKEN}}},
                                        "attributes": {"pool_created_at": "2001-09-09T01:46:40Z"}}]} if "bsc/new_pools" in p else None)
    a = AutresChaines(":memory:", dex, gecko, None, 30.0, 90.0, clock=lambda: now[0])
    a.goplus = Api(lambda p, q: {"result": {TOKEN: gp or _gp()}})
    a.honeypot = Api(lambda p, q: hp or _hp())

    def go(minutes, step=1):
        async def run():
            for _ in range(int(minutes / step)):
                await a.tick()
                now[0] += 60 * step
        asyncio.run(run())
    return a, now, state, go


def _status(a):
    return a.db.execute("SELECT status, note FROM autres").fetchone()


def test_token_waits_thirty_minutes_then_is_followed_a_day():
    a, now, state, go = _bench()
    go(29)
    assert _status(a)[0] == "WAIT" and not a.goplus.calls
    go(5)
    assert _status(a)[0] == "FOLLOW"
    state["price"] = 2.4
    go(FOLLOW_S / 60 + 3)
    r = a.report()["chains"][1]
    assert r["name"] == "BNB" and r["judged"] == 1 and r["avg_pct"] > 95 and r["doubled_pct"] == 100
    assert not a.db.execute("SELECT name FROM sqlite_master WHERE name='positions'").fetchall()


def test_serial_copies_never_reach_security_checks():
    a, now, state, go = _bench(sells=0, age_min=60)
    go(STAGES_MIN[-1] + 40)
    assert _status(a) == ("REFUS", "pas de vrais échanges") and not a.goplus.calls


def test_outage_judges_nobody():
    a, now, state, go = _bench()
    state["up"] = False
    go(300)
    assert _status(a) == ("WAIT", None)
    state["up"] = True
    go(3)
    assert _status(a)[0] == "FOLLOW"


def test_unknown_security_is_retried_then_dropped():
    a, now, state, go = _bench(gp=_gp(holders=[]))
    go(STAGES_MIN[-1] + 40)
    assert _status(a) == ("REFUS", "détenteurs inconnus") and len(a.goplus.calls) == len(STAGES_MIN)


def test_write_lock_is_never_held_between_calls():
    a, *_ = _bench()
    a.add("bsc", TOKEN)
    assert not a.db.in_transaction
