"""Liste noire définitive : seuls les risques graves confirmés y entrent, et rien n'en sort."""
import asyncio
import json

import pytest

from fake_apis import CLEAN, FakeApis
from liste_noire import RUG, ListeNoire, extension_flags, lire_preuve, motifs_graves
from test_bot import _bot

T22 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
WHO = "2apBGMsS6ti9RyF5TwQTDswXBWskiJP2LD4cUEDqYJjk"
NUL = "11111111111111111111111111111111"
SAIN = {"nonTransferable": False, "transferFeeConfig": None, "defaultAccountState": None, "permanentDelegate": None,
        "metadataPointer": {"authority": None}, "mintCloseAuthority": None, "transferHook": None, "pausableConfig": None}


def ext(**kw):
    return extension_flags({"tokenProgram": T22, "token_extensions": {**SAIN, **kw}})


def test_dangerous_token2022_extensions_are_detected():
    assert ext() == [] and extension_flags({"tokenProgram": "TokenkegQ", "token_extensions": None}) == []
    assert ext(permanentDelegate={"delegate": WHO}) == ["TOKEN2022_PERMANENT_DELEGATE"]
    assert ext(permanentDelegate={"delegate": None}) == [] == ext(permanentDelegate={"delegate": NUL})
    assert ext(transferHook={"authority": None, "programId": WHO}) == ["TOKEN2022_TRANSFER_HOOK"]
    assert ext(transferHook={"authority": WHO, "programId": None}) == ["TOKEN2022_HOOK_POSSIBLE"]
    assert ext(nonTransferable=True) == ["TOKEN2022_NON_TRANSFERABLE"]
    assert ext(defaultAccountState={"accountState": "frozen"}) == ["TOKEN2022_FROZEN_BY_DEFAULT"]
    assert ext(defaultAccountState={"state": 1}) == []
    assert ext(defaultAccountState={"x": 1}) == ["UNKNOWN_TOKEN2022_DEFAULT_STATE"]
    assert ext(pausableConfig={"authority": WHO, "paused": False}) == ["TOKEN2022_PAUSABLE"]


def test_transfer_fee_even_changeable_later_is_refused():
    fee = {"transferFeeConfigAuthority": None, "olderTransferFee": {"transferFeeBasisPoints": 0}, "newerTransferFee": {"transferFeeBasisPoints": 5}}
    assert ext(transferFeeConfig=fee) == ["TOKEN2022_TRANSFER_FEE"]
    assert ext(transferFeeConfig={**fee, "newerTransferFee": {"transferFeeBasisPoints": 0}}) == []
    assert ext(transferFeeConfig={"transferFeeConfigAuthority": WHO}) == ["TOKEN2022_TRANSFER_FEE"]


def test_unreadable_extensions_are_unknown_never_clean():
    assert extension_flags({"tokenProgram": T22}) == extension_flags({"token_extensions": "?"}) == ["UNKNOWN_TOKEN2022_EXTENSIONS"]


@pytest.mark.parametrize("flags,liq,attendu", [
    (["MINT_AUTHORITY_ACTIVE", "LOW_LIQUIDITY<15000USD"], 10, ["MINT_AUTHORITY_ACTIVE"]),
    (["FREEZE_AUTHORITY_ACTIVE"], 1e6, ["FREEZE_AUTHORITY_ACTIVE"]),
    (["TOKEN2022_PERMANENT_DELEGATE"], None, ["TOKEN2022_PERMANENT_DELEGATE"]),
    (["RUGCHECK_DANGER"], 10, []),                                     # alerte simple : jamais définitif
    (["RUGCHECK_RUGGED"], 50_000, []), (["RUGCHECK_RUGGED"], None, []),  # non confirmé par le pool
    (["RUGCHECK_RUGGED"], 12, [RUG]),
    (["LOW_LIQUIDITY<15000USD", "PAIR_TOO_YOUNG", "UNKNOWN_MINT_AUTHORITY", "TOKEN2022_TRANSFER_FEE", "TOKEN2022_HOOK_POSSIBLE"], 10, []),
])
def test_only_confirmed_serious_risks_are_permanent(flags, liq, attendu):
    assert motifs_graves(flags, liq) == attendu


def test_banned_token_stays_banned_after_the_authority_is_revoked():
    async def go():
        api = FakeApis()
        bot = _bot(api)
        api.report_overrides = {"mintAuthority": WHO}
        a = await bot.process(CLEAN)
        api.report_overrides = {}                                        # autorité révoquée : tout est redevenu sain
        n = len(api.calls)
        res = [await bot.process(CLEAN), await bot.process(CLEAN, origin="recheck"),
               await bot.process(CLEAN, smart={"n_wallets": 9, "buyers": []}, engine="copytop")]
        lu, ouvertes = len(api.calls) - n, bot.trader.open_positions()
        ligne = bot.liste_noire.db.execute("SELECT motifs, source, details FROM liste_noire").fetchall()
        bot.cache.delete(f"seen:{CLEAN}") if hasattr(bot.cache, "delete") else bot.cache.set(f"seen:{CLEAN}", 1, -1)
        trouves = await bot.discover()
        await bot.aclose()
        return a, res, lu, ouvertes, ligne, trouves
    a, res, lu, ouvertes, ligne, trouves = asyncio.run(go())
    assert "MINT_AUTHORITY_ACTIVE" in a["flags"] and a["position_id"] is None
    assert all(r["final"] == "REJECT" and r["flags"][0] == "LISTE_NOIRE" for r in res)
    assert lu == 0 and ouvertes == [] and CLEAN not in trouves and trouves
    assert json.loads(ligne[0][0]) == ["MINT_AUTHORITY_ACTIVE"] and "drapeaux" in json.loads(ligne[0][2])


def test_simple_rugcheck_alert_is_refused_but_can_come_back():
    async def go():
        api = FakeApis()
        bot = _bot(api)
        api.report_overrides = {"risks": [{"name": "Low Liquidity", "level": "danger"}]}
        a = await bot.process(CLEAN)
        api.report_overrides = {}
        b = await bot.process(CLEAN)
        n = bot.liste_noire.report()["n"]
        await bot.aclose()
        return a, b, n
    a, b, n = asyncio.run(go())
    assert a["deterministic"] == "REJECT" and b["deterministic"] == "WATCHLIST_PAPER" and n == 0


def test_token_banned_during_its_own_analysis_is_not_bought(monkeypatch):
    async def go():
        bot = _bot(FakeApis())
        vrai = bot.volatility

        async def pendant(*a):
            bot.liste_noire.add(CLEAN, ["FREEZE_AUTHORITY_ACTIVE"], "audit", {})
            return await vrai(*a)
        monkeypatch.setattr(bot, "volatility", pendant)
        res = await bot.process(CLEAN)
        await bot.aclose()
        return res
    res = asyncio.run(go())
    assert res["position_id"] is None and res["final"] == "PAPER_ENTRY_BLOCKED:LISTE_NOIRE"


def test_first_record_is_never_rewritten_and_history_is_imported_once():
    ln = ListeNoire(":memory:", clock=lambda: 9.0)
    ln.db.execute("CREATE TABLE audits (ts REAL, mint TEXT, verdict TEXT, flags TEXT, llm_verdict TEXT)")
    ln.db.executemany("INSERT INTO audits VALUES (?,?,'REJECT',?,NULL)", [
        (5, "A", '["MINT_AUTHORITY_ACTIVE"]'), (7, "A", '["FREEZE_AUTHORITY_ACTIVE"]'), (5, "B", '["RUGCHECK_DANGER"]'),
        (5, "C", '["UNKNOWN_MINT_AUTHORITY"]')])
    assert ln.importer_audits() == 1 and ln.importer_audits() == 0
    assert "A" in ln and "B" not in ln and "C" not in ln
    assert not ln.add("A", ["TOKEN2022_PAUSABLE"], "audit", {}) and ln.motifs("A") == ["MINT_AUTHORITY_ACTIVE"]
    assert ln.db.execute("SELECT ts FROM liste_noire").fetchone() == (5.0,)


def test_onchain_proof_is_added_and_a_failure_keeps_the_ban():
    rep = {"context": {"slot": 7}, "value": {"owner": T22, "data": {"parsed": {"info": {
        "mintAuthority": WHO, "freezeAuthority": None, "extensions": [{"extension": "permanentDelegate", "state": {"delegate": WHO}},
                                                                     {"extension": "tokenMetadata", "state": {}}]}}}}}

    class Rpc:
        def __init__(self): self.n = 0
        async def call(self, *a):
            self.n += 1
            if self.n == 1:
                raise RuntimeError("panne")
            return rep
    ln, rpc = ListeNoire(":memory:"), Rpc()
    ln.add("A", ["MINT_AUTHORITY_ACTIVE"], "audit", {})
    assert asyncio.run(ln.prouver(rpc)) == 0 and "A" in ln
    assert asyncio.run(ln.prouver(rpc)) == 1 and asyncio.run(ln.prouver(rpc)) == 0
    p = json.loads(ln.db.execute("SELECT preuve FROM liste_noire").fetchone()[0])
    assert p["slot"] == 7 and p["mintAuthority"] == WHO and [e["extension"] for e in p["extensions"]] == ["permanentDelegate"]
    assert lire_preuve({"value": None}) is None and ln.report()["prouves"] == 1
