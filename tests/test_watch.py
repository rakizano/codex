"""Surveillance indépendante, freins, vrais frais, données manquantes et carnet d'erreurs."""
import asyncio
import json
import logging
import time
from dataclasses import replace

from fake_apis import CLEAN, FakeApis
from fetchers.base import TokenBucket
from incidents import IncidentHandler, IncidentLog
from strategy.backtest import DataStore
from strategy.learner import measured_cost
from strategy.recheck import RecheckQueue
from test_bot import _bot, _trader

DAY = 86400


def _sell(tr, now, i, value, source="scan"):
    pos = tr.open(f"M{i:03d}" + CLEAN[4:], 0.05, {"outAmount": "1000"}, source=source)
    now[0] += 60
    tr.close(pos, value, "STOP_LOSS")


def test_pause_judges_the_total_of_the_last_sales_not_the_number_of_losses():
    tr, now = _trader(reentry_cooldown_h=0, daily_max_loss_sol=100, max_open_positions=100)
    for i in range(30):                                    # 29 petites pertes, un gros gain au milieu
        _sell(tr, now, i, 0.045 if i != 12 else 0.5)
    assert tr.source_losses("scan") >= 25 and tr.can_open(CLEAN, "scan")[0]


def test_losing_streak_pauses_seven_days_then_starts_a_new_count():
    tr, now = _trader(reentry_cooldown_h=0, daily_max_loss_sol=100, max_open_positions=100)
    for i in range(24):
        _sell(tr, now, i, 0.045)
    assert not tr.source_paused("scan")
    _sell(tr, now, 24, 0.045)
    assert tr.can_open(CLEAN, "scan") == (False, "SOURCE_CIRCUIT_BREAKER(scan)") and tr.can_open(CLEAN, "smart")[0]
    assert tr.by_source()["scan"]["paused_until"] == now[0] + 7 * DAY
    now[0] += 7 * DAY + 1
    assert tr.can_open(CLEAN, "scan")[0]
    _sell(tr, now, 30, 0.045)                              # une perte de plus : pas de nouvelle pause immédiate
    assert not tr.source_paused("scan")


def test_live_keeps_the_stricter_rule():
    tr, now = _trader(reentry_cooldown_h=0, daily_max_loss_sol=100, max_open_positions=100, legacy=True)
    for i in range(26):
        _sell(tr, now, i, 0.045 if i else 5.0)
    assert tr.source_paused("scan")


def test_brake_is_announced_once():
    async def go():
        bot = _bot(FakeApis())
        sent = []
        bot.notifier.push = sent.append
        bot.trader.source_paused = lambda s: s == "scan"
        bot.check_brakes()
        bot.check_brakes()
        items = bot.incidents.report()["items"]
        await bot.aclose()
        return sent, items
    sent, items = asyncio.run(go())
    assert len(sent) == 1 and [i["kind"] for i in items] == ["PAUSE"]


def test_daily_brake_is_a_tenth_of_the_bankroll():
    from config import Settings
    s = Settings()
    assert s.daily_max_loss_sol == 0.10 * s.paper_bankroll_sol


def test_slow_scan_does_not_delay_a_stop():
    api = FakeApis()

    async def go():
        bot = _bot(api)
        await bot.process(CLEAN)
        bot.s = replace(bot.s, fast_check_interval_s=0.02, monitor_interval_s=0.05)

        async def slow_scan():
            await asyncio.sleep(60)
        bot.scan_once = slow_scan
        task = asyncio.create_task(bot.run())
        await asyncio.sleep(0.1)
        api.price_multiplier = api.exit_multiplier = 0.5
        t0 = time.monotonic()
        while bot.trader.open_positions() and time.monotonic() - t0 < 10:
            await asyncio.sleep(0.02)
        took, left = time.monotonic() - t0, bot.trader.open_positions()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await bot.aclose()
        return took, left
    took, left = asyncio.run(go())
    assert left == [] and took < 10


def test_two_watchers_never_sell_twice():
    api = FakeApis()

    async def go():
        bot = _bot(api)
        await bot.process(CLEAN)
        api.price_multiplier = api.exit_multiplier = 0.5
        events = await asyncio.gather(*(bot.monitor_once() for _ in range(4)), bot.fast_watch_once())
        late = [i for i in bot.incidents.report()["items"] if i["kind"] == "VENTE_TARDIVE"]
        await bot.aclose()
        return sum(events, []), late
    events, late = asyncio.run(go())
    assert len(events) == 1 and late[0]["max"] >= 10


def test_slow_source_finishes_in_the_background():
    async def go():
        bot = _bot(FakeApis())
        starts = []

        async def slow():
            starts.append(1)
            await asyncio.sleep(0.1)
            return "neuf"
        first = await bot._soon("k", slow, 0.01, "ancien")
        await asyncio.sleep(0.15)
        second = await bot._soon("k", slow, 0.01, "ancien")
        await bot.aclose()
        return first, second, len(starts)
    assert asyncio.run(go()) == ("ancien", "neuf", 1)


def test_sale_quotes_go_before_waiting_audits():
    async def go():
        bucket, order = TokenBucket(600, 60, burst=1), []

        async def ask(name, urgent):
            await bucket.acquire(urgent=urgent)
            order.append(name)
        await bucket.acquire()
        audits = [asyncio.create_task(ask(f"a{i}", False)) for i in range(4)]
        await asyncio.sleep(0.01)
        await asyncio.gather(ask("vente", True), *audits)
        return order
    assert asyncio.run(go())[0] == "vente"


def test_cost_comes_from_simultaneous_quotes_with_a_floor():
    store = DataStore(":memory:")
    for i in range(10):
        store.record_observation(f"m{i}", 1.0, 1.0, {"rt_quote_pct": 2.5})
    assert measured_cost(store.db).slip_floor_pct == 2.25
    for i in range(200):
        store.record_observation(f"n{i}", 1.0, 1.0, {"rt_quote_pct": 8.0})
    assert measured_cost(store.db).slip_floor_pct == 4.0


def test_missing_data_is_retried_three_times_then_dropped():
    now = [1000.0]
    q = RecheckQueue(clock=lambda: now[0])
    q.add_missing("m")
    seen = []
    for minute in range(16):
        now[0] = 1000.0 + 60 * minute
        q.add_missing("m")                                 # toujours inconnu : ne relance pas le compteur
        seen += [minute] * len(q.claim_missing())
    assert seen == [2, 5, 10]
    q.add_missing("ok")
    q.drop_missing("ok")
    now[0] += 3600
    assert q.claim_missing() == []


def test_unknown_token_stays_rejected_after_every_retry():
    api = FakeApis()

    async def go():
        bot = _bot(api)
        real = bot.detector.audit

        async def blind(mint):
            a = await real(mint)
            a.verdict, a.flags = "REJECT", ["UNKNOWN_LIQUIDITY"]
            return a
        bot.detector.audit = blind
        await bot.process(CLEAN)
        t0 = time.time()
        out = []
        for m in (3, 6, 11, 20):
            bot.recheck.clock = lambda m=m: t0 + 60 * m
            out += await bot.retry_missing_once()
        n = len(bot.trader.open_positions())
        await bot.aclose()
        return len(out), {r["final"] for r in out} if "final" in out[0] else set(), n
    tries, _, positions = asyncio.run(go())
    assert tries == 3 and positions == 0


def test_incidents_gap_repeat_and_no_secret():
    now, alerts = [1000.0], []
    book = IncidentLog(clock=lambda: now[0], on_repeat=lambda d, n: alerts.append((d, n)))
    assert book.beat() is None
    now[0] += 30
    assert book.beat() is None
    now[0] += 600
    assert book.beat() == 600
    logger = logging.getLogger("essai-incidents")
    logger.addHandler(IncidentHandler(book))
    for _ in range(5):
        logger.error("appel de %s en échec", "https://rpc.test/?key=SECRET")
    assert alerts == [("appel de un jeton en échec", 3)]    # une seule alerte
    rep = book.report()
    assert {i["kind"]: i["n"] for i in rep["items"]} == {"TROU": 1, "PANNE": 5} and "SECRET" not in json.dumps(rep)
    now[0] += 31 * DAY
    book.add("PANNE", "x")
    assert book.db.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 1


def test_ranking_wallets_never_freezes_the_watch(tmp_path, monkeypatch):
    from smart import SmartMoneyBook
    calls = []

    def slow(self):
        calls.append(1)
        time.sleep(0.4)
        return {"w"}
    monkeypatch.setattr(SmartMoneyBook, "smart_wallets", slow)

    async def go():
        bot = _bot(FakeApis())
        bot.smart = SmartMoneyBook(str(tmp_path / "s.sqlite3"))
        worst, last, stop = 0.0, time.monotonic(), asyncio.Event()

        async def ticker():
            nonlocal worst, last
            while not stop.is_set():
                await asyncio.sleep(0.01)
                worst, last = max(worst, time.monotonic() - last), time.monotonic()
        t = asyncio.create_task(ticker())
        await bot.smart_once()
        await bot.smart_once()                             # classement récent : pas recalculé
        stop.set()
        await t
        await bot.aclose()
        return worst
    assert asyncio.run(go()) < 0.2 and len(calls) == 1


def test_freeze_is_recorded_with_its_cause(tmp_path, monkeypatch):
    import watch
    monkeypatch.setattr(watch, "SRC", __import__("pathlib").Path(__file__).resolve().parent)
    book = IncidentLog(str(tmp_path / "i.sqlite3"))

    def heavy_step():
        time.sleep(0.4)

    async def go():
        det = watch.FreezeDetector(book, limit_s=0.15, every_s=0.02)
        t = asyncio.create_task(det.pulse())
        await asyncio.sleep(0.1)
        heavy_step()
        await asyncio.sleep(0.15)
        det.stop()
        t.cancel()
    asyncio.run(go())
    items = book.report()["items"]
    assert [(i["kind"], i["detail"], i["n"]) for i in items] == [("BLOCAGE", "test_watch.py heavy_step", 1)]
    assert 0.3 < items[0]["max"] + 0.15
