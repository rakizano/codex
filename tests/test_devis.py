"""Journal des devis Jupiter : il mesure, il ne change ni une décision ni une vente."""
import asyncio

import httpx

from devis import RETARDS_S, SOL_MINT, Devis, resume
from fake_apis import CLEAN, FakeApis
from fetchers import Jupiter
from test_bot import _bot

Q = {"outAmount": "47000000", "priceImpactPct": "0.02", "contextSlot": 9,
     "routePlan": [{"percent": 100, "swapInfo": {"ammKey": "P", "label": "Pump.fun Amm", "feeAmount": "5", "feeMint": SOL_MINT}}]}


class FauxJup:
    def __init__(self, sorties):
        self.sorties, self.appels = list(sorties), []

    async def quote(self, entree, sortie, montant, slippage_bps=300, urgent=False, motif="analyse"):
        self.appels.append((entree, sortie, montant, urgent, motif))
        x = self.sorties.pop(0)
        if isinstance(x, Exception):
            raise x
        return x and {"outAmount": str(x)}


def journal():
    now = [1000.0]

    async def dors(s):
        now[0] = max(now[0], 1000.0 + s)
        await asyncio.sleep(0)
    return Devis(":memory:", clock=lambda: now[0], sleep=dors)


def test_quote_fields_are_kept_and_impact_is_a_percentage():
    recu, impact, route, slot = resume(Q)
    assert (recu, impact, slot) == (47000000, 2.0, 9) and "Pump.fun Amm" in route
    assert resume(None) == (None,) * 4 and resume({"outAmount": "5"})[:2] == (5, None)


def test_every_quote_is_written_later_including_missing_ones():
    d = journal()
    d.note(SOL_MINT, "M", 10, Q, 0.25, "analyse")
    d.note("M", SOL_MINT, 10, None, 1.0, "position")
    assert d.db.execute("SELECT COUNT(*) FROM devis").fetchone() == (0,)      # jamais d'écriture pendant une vente
    assert d.flush() == 2 and d.flush() == 0
    assert d.db.execute("SELECT mint, sens, motif, recu, duree_ms FROM devis").fetchall() == [
        ("M", "ACHAT", "analyse", 47000000, 250), ("M", "VENTE", "position", None, 1000)]


def test_delayed_quotes_use_the_same_amount_without_priority_and_count_missing_ones():
    async def go():
        d, jup = journal(), FauxJup([90, None, 50, 120])
        d.suivre(jup, 7, "M", 555, 100 / 1e9, 300)
        await asyncio.gather(*d.taches)
        d.flush()
        return d.report(), jup.appels
    rep, appels = asyncio.run(go())
    assert appels == [("M", SOL_MINT, 555, False, None)] * 4
    r = {x["retard_s"]: x for x in rep["retards"]}
    assert rep["ventes"] == 1 and sorted(r) == list(RETARDS_S)
    assert sum(x["indisponibles"] for x in r.values()) == 1 and all(x["demandes"] == 1 for x in r.values())
    assert {x["mediane"] for x in r.values()} == {-10.0, None, -50.0, 20.0}


def test_failures_never_reach_the_caller():
    async def go():
        d = journal()
        d.note("M", SOL_MINT, "pas un nombre", Q, 0.1, "position")
        d.suivre(FauxJup([RuntimeError("x")] * 4), 1, "M", 5, None, 300)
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


def test_bot_records_its_quotes_and_closes_cleanly():
    async def go():
        bot = _bot(FakeApis(), devis_enabled=True)
        await bot.process(CLEAN)
        n = bot.devis.flush()
        lignes = bot.devis.db.execute("SELECT DISTINCT sens FROM devis").fetchall()
        await bot.aclose()
        return n, lignes
    n, lignes = asyncio.run(go())
    assert n >= 2 and sorted(lignes) == [("ACHAT",), ("VENTE",)]


def test_a_real_sale_starts_the_delayed_quotes_and_result_is_identical(monkeypatch):
    async def go(actif):
        bot = _bot(FakeApis(), devis_enabled=True)
        bot.devis, garde = (bot.devis if actif else None), bot.devis
        pos = bot.trader.open(CLEAN, 0.05, {"outAmount": "1000"})
        async def rien(*a, **k):
            return None
        monkeypatch.setattr(bot.jup, "sell_value_sol", rien)          # plus de route de vente : vente forcée
        ev = await bot.monitor_once()
        suivis = len(garde.taches)
        bot.devis = garde
        etat = bot.trader.db.execute("SELECT status, pnl_sol FROM positions WHERE id=?", (pos.id,)).fetchone()
        await bot.aclose()
        return [(e["action"], e["reason"], e["pnl_sol"]) for e in ev], etat, suivis
    a, b = asyncio.run(go(True)), asyncio.run(go(False))
    assert a[:2] == b[:2] and a[1][0] == "CLOSED" and (a[2], b[2]) == (4, 0)
