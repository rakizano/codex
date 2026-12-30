"""Suivi des rejets : mesure seule, aucune donnée inventée, aucun refus de sécurité rendu acheteur."""
import asyncio
import inspect

import pytest

import rejets
from rejets import CRITERES, DONNEES, HORIZONS_MIN, SECURITE, Rejets, best_price, classify

T0 = 1_000_000.0


class Dex:
    price, down, calls = 2.0, False, 0

    async def pairs_batch(self, mints):
        self.calls += 1
        return None if self.down else {m: [{"priceUsd": str(self.price), "liquidity": {"usd": 5}}] if self.price else [] for m in mints}


@pytest.fixture
def suivi():
    now = [T0]
    r = Rejets(":memory:", Dex(), clock=lambda: now[0])
    yield r, now
    r.close()


def tick(r):
    asyncio.run(r.tick())


def cls(r, c):
    return next(x for x in r.report()["classes"] if x["classe"] == c)


@pytest.mark.parametrize("ok, flags, want", [
    (True, ["PAIR_TOO_YOUNG(3<30min)"], CRITERES), (False, ["UNKNOWN_LIQUIDITY"], DONNEES),
    (False, ["UNKNOWN_LP_LOCK", "TOP10_CONCENTRATION(40%)"], SECURITE), (False, ["LOW_LIQUIDITY<15000USD"], SECURITE), (False, [], SECURITE)])
def test_one_security_reason_is_enough(ok, flags, want):
    assert classify(ok, flags) == want


def test_every_horizon_is_read_once_on_time(suivi):
    r, now = suivi
    r.add("A", False, ["RUGCHECK_DANGER"], {"price_usd": 1.0}, "scan")
    for h in HORIZONS_MIN:
        now[0] = T0 + 60 * h + 30
        tick(r)
    c = cls(r, SECURITE)
    assert all(c["horizons"][str(h)] == {"n": 1, "sans_prix": 0, "doubles": 1, "mediane": 100.0} for h in HORIZONS_MIN)
    n = r.dex.calls
    now[0] += 9999
    tick(r)
    assert r.dex.calls == n                                 # terminé : plus aucune requête


def test_late_reading_is_never_used_for_an_earlier_hour(suivi):
    r, now = suivi
    r.add("A", True, ["PARABOLIC_H1"], {"price_usd": 1.0}, "scan")
    now[0] = T0 + 60 * 61
    tick(r)
    h = cls(r, CRITERES)["horizons"]
    assert [h[str(x)]["n"] for x in (5, 15, 30, 60, 120)] == [0, 0, 0, 1, 0] and h["5"]["sans_prix"] == 1


def test_source_down_or_token_gone_invents_nothing(suivi):
    r, now = suivi
    r.add("A", False, ["UNKNOWN_LIQUIDITY"], {"price_usd": 1.0}, "scan")
    now[0], r.dex.down = T0 + 301, True
    tick(r)
    assert r.db.execute("SELECT prix FROM rejets").fetchone()[0] == "{}"
    r.dex.down, r.dex.price = False, None
    now[0] = T0 + 60 * 9
    tick(r)
    assert cls(r, DONNEES)["horizons"]["5"] == {"n": 0, "sans_prix": 1, "doubles": 0, "mediane": None}


def test_first_reject_is_kept_and_missing_start_price_is_counted_apart(suivi):
    r, now = suivi
    r.add("A", False, ["TOP10_CONCENTRATION"], {}, "scan")
    r.add("A", True, ["PAIR_TOO_YOUNG"], {"price_usd": 1.0}, "scan")
    now[0] += 400
    tick(r)
    assert cls(r, SECURITE)["n"] == cls(r, SECURITE)["sans_depart"] == 1 and cls(r, CRITERES)["n"] == 0 and r.dex.calls == 0


def test_price_comes_from_the_most_liquid_pair():
    assert best_price([{"priceUsd": "9", "liquidity": {"usd": 1}}, {"priceUsd": "3", "liquidity": {"usd": 50}}]) == 3.0
    assert best_price([]) is None and best_price([{"priceUsd": None}]) is None


def test_module_cannot_open_a_position():
    code = inspect.getsource(rejets)
    assert "PaperTrader" not in code and ".open(" not in code and "process(" not in code


def test_bot_records_a_reject_and_never_buys_it():
    from fake_apis import HONEYPOT, FakeApis
    from test_bot import _bot

    async def go():
        bot = _bot(FakeApis())
        res = await bot.process(HONEYPOT)
        rep, opened = bot.rejets.report()["classes"], bot.trader.open_positions()
        await bot.aclose()
        return res, rep, opened
    res, rep, opened = asyncio.run(go())
    assert res["deterministic"] == "REJECT" and not opened and rep[0]["classe"] == SECURITE and rep[0]["n"] == 1


def test_recovered_tokens_are_counted_once_and_only_after_the_reject(suivi):
    r, now = suivi
    r.db.execute("CREATE TABLE audits (ts REAL, mint TEXT, verdict TEXT, flags TEXT, llm_verdict TEXT)")
    r.add("A", False, ["UNKNOWN_LIQUIDITY"], {}, "scan")
    r.add("B", False, ["UNKNOWN_LIQUIDITY"], {}, "scan")
    r.add("C", True, ["PAIR_TOO_YOUNG"], {"price_usd": 1.0}, "scan")
    r.db.executemany("INSERT INTO audits VALUES (?,?,?,'',NULL)", [
        (T0 + 9, "A", "MOMENTUM_REJECT"), (T0 + 99, "A", "WATCHLIST_PAPER"), (T0 + 9, "B", "REJECT"), (T0 - 9, "C", "WATCHLIST_PAPER")])
    assert (cls(r, DONNEES)["redevenus_sains"], cls(r, DONNEES)["achetables"]) == (1, 1)
    assert cls(r, CRITERES)["redevenus_sains"] == 0


def test_weather_is_off_by_default():
    from config import Settings
    assert Settings().meteo_enabled is False
