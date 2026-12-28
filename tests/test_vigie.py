"""Alarme « gros porteurs » : vente réelle, transfert, panne, jugement. Elle ne vend jamais."""
import asyncio
import base64

from fake_apis import CLEAN, SOL, FakeApis, _report
from strategy.backtest import CostScenario
from strategy.exit import ExitRules
from test_bot import _bot
from vigie import CHECK_AFTER_S, FOLLOW_S, JUDGE_AT, Vigie, sold_into_pool, verdict, watch_spec

POOL = f"PAIR{CLEAN[:8]}"
VIRTUAL = 17e9


def _spec_report(**over):
    r = _report()
    r["markets"][0].update(pubkey=POOL, mintA=CLEAN, mintB=SOL)
    return {**r, **over}


class Chain:
    """Fausse blockchain : pool à produit constant avec 17 SOL virtuels, et devis Jupiter cohérents."""
    def __init__(self):
        self.acc = {"RESA": 200_000_000, "RESB": int(83e9), **{f"H{i}": 10_000_000 for i in range(10)}}
        self.down, self.reads = False, 0

    @property
    def price(self):
        return (self.acc["RESB"] + VIRTUAL) / self.acc["RESA"]

    def sell(self, who, n):
        k = (self.acc["RESB"] + VIRTUAL) * self.acc["RESA"]
        self.acc[who] -= n
        self.acc["RESA"] += n
        self.acc["RESB"] = int(k / self.acc["RESA"] - VIRTUAL)

    async def call(self, method, params):
        self.reads += 1
        if self.down:
            raise RuntimeError("panne")
        assert method == "getMultipleAccounts" and len(params[0]) <= 100
        return {"value": [None if a not in self.acc else
                          {"data": [base64.b64encode(self.acc[a].to_bytes(8, "little")).decode(), "base64"]} for a in params[0]]}

    async def roundtrip(self, mint, size_sol, slippage_bps=300):
        out = int(size_sol * 1e9 * 0.99 / self.price)
        return {"outAmount": str(out)}, {"outAmount": str(int(out * 0.99 * self.price))}


def _vigie():
    chain, now = Chain(), [1_000_000.0]
    v = Vigie(":memory:", chain, chain, ExitRules(), lambda db: CostScenario("t", slip_floor_pct=2.25), clock=lambda: now[0])
    assert v.add(CLEAN, watch_spec(_spec_report(creator=None), POOL, CLEAN), {"impact_pct": 0.1})

    async def go(seconds, each=None):
        for i in range(int(seconds / 5)):
            if each:
                each(i)
            await v.tick()
            now[0] += 5
    return v, chain, now, lambda *a: asyncio.run(go(*a))


def _row(v):
    cur = v.db.execute("SELECT * FROM vigie")
    return dict(zip([c[0] for c in cur.description], cur.fetchone()))


def _alarms(v):
    return {lv: frac for lv, frac in v.db.execute("SELECT level, frac FROM vigie_alarms")}


def test_spec_keeps_real_holders_and_needs_a_known_sol_pool():
    s = watch_spec(_spec_report(), POOL, CLEAN)
    assert s["tok"] == "RESA" and s["sol"] == "RESB" and s["holders"] == [f"H{i}" for i in range(10)]
    assert s["creator"] == "CREATOR1"
    assert watch_spec(_spec_report(), "AUTRE", CLEAN) is None and watch_spec(_report(), "POOL", CLEAN) is None


def test_sale_counts_only_what_reached_the_pool():
    assert sold_into_pool([100, 50], [40, 50], 1000, 1060) == 60
    assert sold_into_pool([100, 50], [40, 50], 1000, 1000) == 0          # transfert vers un autre wallet
    assert sold_into_pool([100, 50], [40, 110], 1000, 990) == 0
    assert sold_into_pool([100], [None], 1000, 1100) == 100              # compte vidé puis fermé


def test_real_sale_raises_the_alarm_and_price_is_checked():
    v, chain, now, go = _vigie()
    go(CHECK_AFTER_S + 30)
    r = _row(v)
    assert abs(r["virtual"] / VIRTUAL - 1) < 0.02 and r["err_pct"] < 0.5 and not _alarms(v)
    go(60, lambda i: chain.sell(f"H{i}", 9_000_000) if i < 3 else None)
    assert set(_alarms(v)) == {0.10, 0.20} and _alarms(v)[0.20] >= 0.20


def test_transfer_slow_sales_and_outage_do_not_raise_it():
    v, chain, now, go = _vigie()
    go(30)
    chain.acc["H0"] -= 9_000_000
    chain.acc["H1"] -= 9_000_000
    chain.acc["H2"] -= 9_000_000                                        # 27 % transférés, rien au pool
    go(60)
    go(600, lambda i: chain.sell("H5", 60_000))                          # ventes lentes
    chain.down = True
    go(60)
    assert v.failures == 12 and not _alarms(v)
    chain.down = False
    go(10)
    assert v.failures == 0


def test_sales_hidden_by_a_long_gap_are_unknown():
    v, chain, now, go = _vigie()
    go(30)
    for i in range(4):
        chain.sell(f"H{i}", 9_000_000)
    now[0] += 200
    go(30)
    assert not _alarms(v)


def test_judgement_compares_both_exits_then_stops_reading():
    v, chain, now, go = _vigie()
    go(700)
    go(60, lambda i: chain.sell(f"H{i % 2}", 1_500_000) if i < 7 else None)     # 10 % vendus : première alarme
    assert set(_alarms(v)) == {0.10}
    go(300, lambda i: chain.acc.update(RESB=int(chain.acc["RESB"] * 0.97)))   # puis effondrement
    go(FOLLOW_S)
    r = _row(v)
    assert r["status"] == "DONE" and v.db.execute("SELECT pnl_alarm FROM vigie_alarms").fetchone()[0] > r["pnl_now"]
    n = chain.reads
    go(20)
    assert chain.reads == n
    rep = v.report()
    assert [(x["judged"], x["alarms"], x["verdict"]) for x in rep["levels"]] == [(1, 1, None), (0, 0, None)]
    assert rep["watching"] == 0


def test_unverified_price_is_never_judged():
    v, chain, now, go = _vigie()

    async def none(*a, **k):
        return None, None
    v.jup.roundtrip = none
    go(300, lambda i: chain.sell(f"H{i}", 9_000_000) if i < 5 else None)
    now[0] += FOLLOW_S
    go(5)
    assert _row(v)["note"] == "prix non vérifié" and all(x["judged"] == 0 for x in v.report()["levels"])


def test_verdict_needs_proof_without_the_five_best():
    assert verdict([5.0, 4.0] * (JUDGE_AT // 2))["proven"]
    assert not verdict([500.0] * 5 + [-1.0] * (JUDGE_AT - 5))["proven"]
    assert not verdict([10.0, -10.0] * (JUDGE_AT // 2))["proven"]


def test_alarm_never_sells_in_the_bot():
    api = FakeApis()
    api.report_overrides = _spec_report()

    async def go():
        bot = _bot(api)
        await bot.process(CLEAN)
        watched = bot.vigie.report()["followed"]
        bot.vigie.db.execute("INSERT INTO vigie_alarms (mint, level, ts, frac) VALUES (?,0.2,1,1)", (CLEAN,))
        bot.vigie.db.commit()
        events = await bot.monitor_once()
        n = len(bot.trader.open_positions())
        await bot.aclose()
        return watched, events, n
    assert asyncio.run(go()) == (1, [], 1)


# --- quatre façons de vendre (hypothèse 11) ---------------------------------------------
def _path(prices, step=30):
    from strategy.backtest import TokenPath
    return TokenPath("m", 0.0, 1.0, 0.0, {"impact_pct": 0.0}, [((i + 1) * step, p, None) for i, p in enumerate(prices)])


FREE = CostScenario("sans frais", slip_floor_pct=0.0, tip_sol=0.0)


def _twins(prices, step=30):
    from vigie import twin_exits
    return twin_exits(_path(prices, step), ExitRules(), FREE)


def test_tight_exit_sells_ten_percent_under_the_top():
    pnl, _ = _twins([1.1, 1.2, 1.3, 1.16, 0.5] + [0.5] * 300)
    assert abs(pnl["serree"] - ((0.99 * 1.16 * 0.99) - 1) * 100) < 0.01      # vendu à 1,16, 1 % de frais de chaque côté
    assert pnl["actuelle"] < pnl["serree"]


def test_tight_exit_waits_when_price_only_rises():
    pnl, last = _twins([1 + i * 0.002 for i in range(300)])
    assert last == 120 * 60 and abs(pnl["serree"] - (0.99 * 0.99 * (1 + 239 * 0.002) - 1) * 100) < 0.01


def test_stake_back_sells_half_only_after_doubling():
    pnl, _ = _twins([1.5, 1.0] + [1.0] * 300)                     # +50 % puis retour : seule l'actuelle a encaissé
    assert pnl["actuelle"] > pnl["mise"]
    pnl, _ = _twins([1.5, 2.2, 1.3] + [1.3] * 300)                # x2 puis chute : la mise est sauvée
    assert pnl["mise"] > pnl["actuelle"]


def test_quick_exit_leaves_a_flat_token_after_ten_minutes():
    pnl, _ = _twins([1.0] * 25 + [0.9] * 300)                     # plat 12 min, puis baisse
    assert pnl["rapide"] > pnl["actuelle"]


def test_unfinished_path_is_not_compared():
    assert _twins([1.0] * 10) is None


def test_finished_tokens_feed_the_four_exits_and_gaps_do_not():
    v, chain, now, go = _vigie()
    go(FOLLOW_S + 10)
    x = v.report()["exits"]
    assert x["judged"] == 1 and [m["name"] for m in x["methods"]] == ["actuelle", "serree", "mise", "rapide"]
    assert all(m["avg_pct"] is not None and m["verdict"] is None for m in x["methods"])
    v, chain, now, go = _vigie()
    go(700)
    now[0] += 400                                                 # trou de plus de 5 min
    go(FOLLOW_S)
    assert v.report()["exits"]["judged"] == 0


def test_verdict_uses_only_the_first_hundred():
    v, *_ = _vigie()
    for i in range(JUDGE_AT + 50):
        good = i < JUDGE_AT
        v.db.execute("INSERT INTO vigie_exits VALUES (?,?,?,?,?,?)", (f"m{i}", i, -5.0, -1.0 if good else -90.0, -5.0, -9.0))
    m = {x["name"]: x for x in v.report()["exits"]["methods"]}
    assert m["serree"]["verdict"]["proven"] and m["serree"]["avg_pct"] == -1.0
    assert not m["mise"]["verdict"]["proven"] and not m["rapide"]["verdict"]["proven"] and m["actuelle"]["verdict"] is None
