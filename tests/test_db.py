import asyncio
import sqlite3
import threading
import time

import db
from fake_apis import FakeApis
from paper_trader import PaperTrader
from smart.copytop_engine import MigrationWatchlist
from strategy.backtest import DataStore
from strategy.exit import ExitRules
from test_bot import _bot


def _long_read(path, started, release):
    """Comme la copie de la base pour l'interface : une lecture qui reste ouverte."""
    c = sqlite3.connect(path)
    cur = c.execute("SELECT * FROM snapshots")
    cur.fetchone()
    started.set()
    release.wait(20)
    cur.close()
    c.close()


def test_a_long_read_never_blocks_the_bot(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "BUSY_TIMEOUT_S", 1.0)
    path = str(tmp_path / "b.sqlite3")
    store = DataStore(path)
    trader, watch = PaperTrader(path, ExitRules()), MigrationWatchlist(path)
    store.record_snapshots([(f"m{i}", 1.0, 2.0) for i in range(5000)])
    started, release = threading.Event(), threading.Event()
    t = threading.Thread(target=_long_read, args=(path, started, release))
    t.start()
    assert started.wait(5)
    try:
        t0 = time.monotonic()
        store.record_snapshots([("x", 1.0, 2.0)])          # échouait : database is locked
        watch.add("m", ["a"])
        watch.waiting()
        assert trader.circuit_breaker_tripped() is False
        assert time.monotonic() - t0 < 1
    finally:
        release.set()
        t.join()
    assert store.db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0] == 5001


def test_one_failing_step_does_not_stop_the_bot():
    async def go():
        bot = _bot(FakeApis())
        calls = {"scan": 0, "monitor": 0}

        async def scan():
            calls["scan"] += 1
            raise sqlite3.OperationalError("database is locked")

        async def monitor(only=None):
            calls["monitor"] += 1
            raise sqlite3.OperationalError("database is locked")
        bot.scan_once, bot.monitor_once = scan, monitor
        bot.s = type(bot.s)(**{**bot.s.__dict__, "fast_check_interval_s": 0.03, "scan_interval_s": 0.0,
                               "monitor_interval_s": 0.0})
        await bot.run(max_cycles=3)
        await bot.aclose()
        return calls
    calls = asyncio.run(go())
    assert calls["scan"] == 3 and calls["monitor"] >= 2       # la surveillance avance à son propre rythme
