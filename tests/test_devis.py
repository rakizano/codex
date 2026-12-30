"""Journal des devis Jupiter : il mesure, il ne change ni une décision ni une vente."""
import asyncio

import httpx

from devis import MAX_VENTES_H, RETARDS_S, SOL_MINT, Devis, resume
from fake_apis import CLEAN, FakeApis
from fetchers import Jupiter
from test_bot import _bot

Q = {"outAmount": "47000000", "priceImpactPct": "0.02", "contextSlot": 9,
     "routePlan": [{"percent": 100, "swapInfo": {"ammKey": "P", "label": "Pump.fun Amm", "feeAmount": "5", "feeMint": SOL_MINT}}]}


TRACE = {"essais": 1, "erreur": None, "attente_s": 0.1, "reponse": 1000.4}


class FauxJup:
    def __init__(self, sorties):
        self.sorties, self.appels = list(sorties), []

    async def quote(self, entree, sortie, montant, slippage_bps=300, urgent=False, motif="analyse", trace=None, essais=None):
        self.appels.append((entree, sortie, montant, urgent, motif, essais))
        x = self.sorties.pop(0)
        if isinstance(x, Exception):
            raise x
        trace["erreur"] = None if x else "HTTP_400 TOKEN_NOT_TRADABLE"
        return x and {"outAmount": str(x)}


class FauxDex:
    async def prices(self, mints):
        return {"M": (0.5, 20_000.0), SOL_MINT: (150.0, 1e6)}


def journal():
    now = [1000.0]

    async def dors(s):
        now[0] = max(now[0], 1000.0 + s)
        await asyncio.sleep(0)
    return Devis(":memory:", clock=lambda: now[0], sleep=dors), now


def lignes(d, cols):
    return d.db.execute(f"SELECT {cols} FROM devis").fetchall()


def test_quote_fields_are_kept_and_impact_is_a_percentage():
    recu, impact, route, slot = resume(Q)
    assert (recu, impact, slot) == (47000000, 2.0, 9) and "Pump.fun Amm" in route
    assert resume(None) == (None,) * 4 and resume({"outAmount": "5"})[:2] == (5, None)


def test_every_requested_measure_is_recorded():
    d, now = journal()
    d.signal("M")                                                       # signal à 1000,0
    now[0] = 1000.2
    d.signal("M")                                                       # le premier signal compte
    d.voir_prix({"M": (0.25, 9_000.0)})
    d.note("M", SOL_MINT, 10, 300, Q, TRACE, 1000.1, "position")
    d.note("M", SOL_MINT, 10, 300, None, {**TRACE, "erreur": "HTTP_429"}, 1000.1, "position")
    assert lignes(d, "COUNT(*)") == [(0,)]                              # jamais d'écriture pendant une vente
    assert d.flush() == 2 and d.flush() == 0
    assert lignes(d, "demande, reponse, montant, recu, slippage_bps, impact_pct, duree_ms, attente_ms, erreur, signal_ms, prix_usd, liquidite_usd, prix_ecart_s") == [
        (1000.1, 1000.4, 10, 47000000, 300, 2.0, 300, 100, None, 400, 0.25, 9000.0, -0.2),
        (1000.1, 1000.4, 10, None, 300, None, 300, 100, "HTTP_429", None, 0.25, 9000.0, -0.2)]
    r = d.report()
    assert r["sans_reponse"] == 1 and r["erreurs"] == {"HTTP_429": 1} and r["positions"]["signal_median_ms"] == 400


def test_an_old_displayed_price_is_not_called_parallel():
    d, now = journal()
    d.voir_prix({"M": (0.25, 9_000.0)})
    now[0] = 1100.0
    d.note("M", SOL_MINT, 10, 300, Q, {**TRACE, "reponse": 1100.0}, 1099.0, "analyse")
    d.flush()
    assert lignes(d, "prix_usd") == [(None,)]


def test_delayed_quotes_use_the_same_amount_one_try_no_priority_and_count_missing_ones():
    async def go():
        (d, _), jup = journal(), FauxJup([90, None, RuntimeError("x"), 120])
        d.note("M", SOL_MINT, 555, 300, {"outAmount": "100"}, TRACE, 1000.0, "position")
        d.suivre(jup, FauxDex(), 7, "M", 555, 300, "STOP_LOSS")
        await asyncio.gather(*d.taches)
        d.flush()
        return d, jup.appels
    d, appels = asyncio.run(go())
    rep = d.report()
    assert appels == [("M", SOL_MINT, 555, False, None, 1)] * 4
    r = {x["retard_s"]: x for x in rep["retards"]}
    assert rep["ventes"] == 1 and sorted(r) == list(RETARDS_S) and rep["total"] == 1
    assert sum(x["indisponibles"] for x in r.values()) == 2 and all(x["demandes"] == 1 for x in r.values())
    assert sorted(x["mediane"] for x in r.values() if x["n"]) == [-10.0, 20.0]
    assert set(lignes(d, "raison, sol_usd, prix_usd FROM devis WHERE retard_s>0 --")) == {("STOP_LOSS", 150.0, 0.5)}


def test_added_calls_are_capped_every_hour():
    async def go():
        (d, now), jup = journal(), FauxJup([5] * 200)
        for i in range(MAX_VENTES_H + 3):
            d.note("M", SOL_MINT, 5, 300, {"outAmount": "100"}, TRACE, 1000.0, "position")
            d.suivre(jup, FauxDex(), i, "M", 5, 300, "STOP_LOSS")
        await asyncio.gather(*d.taches)
        d.flush()
        return len(jup.appels), d.report()["ventes"]
    assert asyncio.run(go()) == (4 * MAX_VENTES_H, MAX_VENTES_H + 3)


def test_failures_never_reach_the_caller():
    async def go():
        d, _ = journal()
        d.note("M", SOL_MINT, "pas un nombre", 300, Q, TRACE, 1.0, "position")
        d.voir_prix({"M": None})
        d.suivre(None, None, 1, "M", 5, 300, "X")
        d.note("M", SOL_MINT, 5, 300, None, TRACE, 1.0, "position")
        d.suivre(None, None, 1, "M", 5, 300, "X")
        await asyncio.gather(*d.taches)
        await d.aclose()
    asyncio.run(go())


def test_journal_does_not_change_the_quote_returned():
    async def go(actif):
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=Q))) as c:
            jup, vus = Jupiter(c), []
            jup.journal = (lambda *a: vus.append(a)) if actif else None
            return await jup.sell_value_sol("M", 5), await jup.quote("M", SOL_MINT, 5, motif=None), len(vus)
    assert asyncio.run(go(False)) == (0.047, Q, 0) and asyncio.run(go(True)) == (0.047, Q, 1)


def test_the_reason_of_a_missing_quote_is_kept():
    async def go(rep):
        async with httpx.AsyncClient(transport=httpx.MockTransport(rep)) as c:
            t, n = {}, []
            jup = Jupiter(c)
            jup.journal = lambda *a: n.append(a)
            assert await jup.quote("M", SOL_MINT, 5, trace=t, essais=1) is None
            return t["erreur"], t["essais"], len(n)

    def coupe(r):
        raise httpx.ReadTimeout("x")
    assert asyncio.run(go(lambda r: httpx.Response(400, json={"errorCode": "TOKEN_NOT_TRADABLE"}))) == ("HTTP_400 TOKEN_NOT_TRADABLE", 1, 1)
    assert asyncio.run(go(coupe)) == ("ReadTimeout", 1, 1)


def test_bot_records_its_quotes_and_closes_cleanly():
    async def go():
        bot = _bot(FakeApis())
        await bot.process(CLEAN)
        n = bot.devis.flush()
        lignes = bot.devis.db.execute("SELECT DISTINCT sens FROM devis").fetchall()
        await bot.aclose()
        return n, lignes
    n, lignes = asyncio.run(go())
    assert n >= 2 and sorted(lignes) == [("ACHAT",), ("VENTE",)]


def test_a_real_sale_starts_the_delayed_quotes_and_result_is_identical(monkeypatch):
    async def go(actif):
        bot = _bot(FakeApis(), devis_enabled=actif)
        pos = bot.trader.open(CLEAN, 0.05, {"outAmount": "1000"})
        vrai = bot.jup.api.request

        async def sans_route(*a, trace=None, **k):
            await vrai(*a, trace=trace, **k)
            trace["erreur"] = "HTTP_400 NO_ROUTE"
        monkeypatch.setattr(bot.jup.api, "request", sans_route)          # plus de route de vente : vente forcée
        ev = await bot.monitor_once()
        suivis = len(bot.devis.taches) if actif else 0
        etat = bot.trader.db.execute("SELECT status, pnl_sol FROM positions WHERE id=?", (pos.id,)).fetchone()
        vu = None
        if actif:
            bot.devis.flush()
            vu = bot.devis.db.execute("SELECT erreur, raison, prix_usd, signal_ms>=0 FROM devis WHERE vente=?", (pos.id,)).fetchall()
        await bot.aclose()
        return [(e["action"], e["reason"], e["pnl_sol"]) for e in ev], etat, suivis, vu
    a, b = asyncio.run(go(True)), asyncio.run(go(False))
    assert a[:2] == b[:2] and a[1][0] == "CLOSED" and (a[2], b[2]) == (4, 0)
    assert a[3] == [("HTTP_400 NO_ROUTE", a[0][0][1], 0.001, 1)]
