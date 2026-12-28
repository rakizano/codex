import asyncio
import gzip
import json
import random
import sys
import time
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from config import Settings
from fake_apis import CLEAN, FakeApis
from social.pulse import LIVES_MAX, SocialPulse, parse_links, parse_lives, parse_members, parse_orders, parse_posts
from strategy.backtest import DataStore
from strategy.entry import EntryRules, evaluate_entry
from strategy.exit import ExitRules
from strategy.learner import Learner, entry_for, exit_for, p_not_positive
from strategy.recheck import RecheckQueue
from test_bot import _bot

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from export_paths import dump  # noqa: E402

GOOD = {"pair_age_min": 60, "dex_id": "pumpswap", "liquidity_usd": 40_000, "mcap_usd": 200_000, "buys_m5": 40,
        "sells_m5": 20, "buys_h1": 200, "sells_h1": 150, "volume_m5_usd": 9_000, "volume_h1_usd": 40_000,
        "price_change_h1": 20, "source": "scan", "impact_pct": 0.1}


# --- social -------------------------------------------------------------------------
def test_links_are_reduced_to_strict_identifiers():
    d = parse_links([{"type": "twitter", "url": "https://x.com/Good_Token"}, {"type": "telegram", "url": "https://t.me/goodtg"}])
    assert d == {"x_kind": "account", "keys": ["x:good_token", "tg:goodtg"], "telegram": "goodtg"}
    assert parse_links([{"type": "twitter", "url": "https://x.com/a/status/123?s=1"}])["keys"] == ["xp:123"]
    assert parse_links([{"type": "twitter", "url": "https://x.com/i/communities/9"}])["x_kind"] == "community"
    for bad in ("https://t.me.evil.com/x", "https://t.me/../etc", "https://t.me/+Abc", "javascript:alert(1)", "http://[", None):
        assert parse_links([{"type": "telegram", "url": bad}])["telegram"] is None
    assert parse_links("x")["keys"] == []


@pytest.mark.parametrize("text,want", [("12 345 subscribers", (12345, None)), ("1\u00a0234 members, 56 online", (1234, 56)),
                                       ("1 member", (1, None)), ("@someone", None)])
def test_telegram_members(text, want):
    assert parse_members(f'<div class="tgme_page_extra">{text}</div>') == want


def test_orders_ignore_what_was_paid_after_the_audit():
    now = 1_000_000.0
    data = {"orders": [{"type": "tokenProfile", "status": "approved", "paymentTimestamp": (now - 600) * 1000},
                       {"type": "tokenAd", "status": "approved", "paymentTimestamp": (now + 60) * 1000},
                       {"type": "communityTakeover", "status": "cancelled", "paymentTimestamp": (now - 60) * 1000}],
            "boosts": [{"amount": 50, "paymentTimestamp": (now - 5) * 1000}, {"amount": 500, "paymentTimestamp": (now + 5) * 1000}]}
    assert parse_orders(data, now) == {"soc_profile_min": 10.0, "soc_ad": 0, "soc_cto": 0, "soc_boosts": 50}
    assert set(parse_orders(None, now).values()) == {None}


def test_pulse_growth_reuse_and_backfill(tmp_path):
    clock, members = [1000.0], [100]

    class Dex:
        async def orders(self, mint):
            return {"orders": [], "boosts": []}
    client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, text=f'<div class="tgme_page_extra">{members[0]} members, 9 online</div>')))
    db = str(tmp_path / "b.sqlite3")
    store = DataStore(db, clock=lambda: 500.0)
    store.record_observation("OLD", 1.0, 2.0, {"source": "scan"})
    p = SocialPulse(Dex(), client, db, clock=lambda: clock[0])
    links = parse_links([{"type": "telegram", "url": "https://t.me/grp"}])

    async def go():
        a = await p.measure("A", links)
        assert a["soc_reused"] == 0 and (a["soc_members"], a["soc_online"]) == (100, 9)
        assert (await p.measure("B", links))["soc_reused"] == 1
        assert await p.follow() == 0                       # trop tôt
        clock[0], members[0] = 1000 + 3600, 160
        assert await p.follow() == 2
        assert p.growth("A") == {"members": 160, "online": 9, "gained": 60, "hours": 1.0}
        assert await p.backfill() == 1 and await p.backfill() == 0
        await client.aclose()
    asyncio.run(go())
    assert p.latest("OLD")["soc_ad"] == 0
    p.close()
    store.close()


def test_posts_count_only_the_past_and_unknown_stays_unknown():
    post = lambda at, who: {"indexedAt": at, "author": {"did": who}, "record": {"text": "ignoré"}}  # noqa: E731
    data = {"posts": [post("1970-01-01T00:10:00.000Z", "a"), post("1970-01-01T00:11:00Z", "a"), post("1970-01-01T01:00:00Z", "b"),
                      {"indexedAt": 5}, None]}
    assert parse_posts(data, 1000.0) == {"soc_posts": 2, "soc_authors": 1}
    assert parse_posts({"posts": []}, 1000.0) == {"soc_posts": 0, "soc_authors": 0}
    assert set(parse_posts(None, 1000.0).values()) == {None}
    assert parse_lives({"error": 1}) is None and parse_lives([{"mint": "A"}, 3]) == ({"A"}, True)


def test_live_and_mentions_survive_an_outage():
    clock, calls, up = [1000.0], [], [True]

    def handler(r):
        calls.append(r.url.host)
        if not up[0]:
            raise httpx.ConnectError("panne")
        if r.url.host == "api.bsky.app":
            assert r.url.params["q"] in ("A", "B")
            return httpx.Response(200, json={"posts": [{"indexedAt": "1970-01-01T00:00:01Z", "author": {"did": "x"}}]})
        return httpx.Response(200, json=[{"mint": "A"}])

    class Dex:
        async def orders(self, mint):
            return None

    async def go():
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        p = SocialPulse(Dex(), client, clock=lambda: clock[0])
        a, b = await p.measure("A", None), await p.measure("B", None)
        assert (a["soc_live"], b["soc_live"], a["soc_posts"]) == (1, 0, 1)
        assert calls.count("frontend-api-v3.pump.fun") == 1        # liste partagée entre jetons
        p._lives = (clock[0], ({"Z"}, False))
        assert await p.live("A") is None                           # liste tronquée : inconnu, pas « non »
        up[0], clock[0] = False, 2000.0
        c = await p.measure("A", None)
        assert c["soc_live"] is None and c["soc_posts"] is None
        p.close()
        await client.aclose()
    asyncio.run(go())
    assert parse_lives([{"mint": str(i)} for i in range(LIVES_MAX)])[1] is False


def test_social_rules_are_off_by_default_and_fail_closed():
    assert evaluate_entry(GOOD, EntryRules())[0]
    for rule, ok in ((dict(max_announce_min=15.0), {"soc_profile_min": 5}), (dict(min_community=200), {"soc_members": 300}),
                     (dict(reject_reused_accounts=True), {"soc_reused": 0}), (dict(min_authors=1), {"soc_authors": 2})):
        assert not evaluate_entry(GOOD, EntryRules(**rule))[0]
        assert evaluate_entry({**GOOD, **ok}, EntryRules(**rule))[0]


def test_bot_records_social_and_never_sends_handles_to_llm():
    async def go():
        bot = _bot(FakeApis())
        await bot.process(CLEAN)
        audit = await bot.detector.audit(CLEAN)
        feats = json.loads(bot.data.db.execute("SELECT features FROM observations").fetchone()[0])
        await bot.aclose()
        return audit, feats
    audit, feats = asyncio.run(go())
    assert feats["soc_x_kind"] == "account" and "soc_members" in feats
    assert "_social" in audit.observations and "goodtoken" not in json.dumps(audit.to_llm_payload()["observations"])


# --- réexamen -----------------------------------------------------------------------
def test_queue_expires_and_limits_audits():
    clock = [0.0]
    q = RecheckQueue(clock=lambda: clock[0], max_size=2)
    clock[0] = 10_000.0
    assert not q.add("old", ["PAIR_TOO_OLD(9j)"])
    assert q.add("a", ["PAIR_TOO_YOUNG(5<30min)"])
    assert q.claim_audit("a") and not q.claim_audit("a")
    clock[0] += 16 * 60
    q.add("a", ["PAIR_TOO_YOUNG"])                          # ne prolonge pas la durée de vie
    assert q.claim_audit("a")
    clock[0] = 10_000 + 6 * 3600 + 1
    assert q.waiting() == []


def test_young_token_is_bought_later_only_when_rules_pass():
    api = FakeApis()

    async def go():
        api.pair_age_min = 5
        bot = _bot(api)
        first = await bot.process(CLEAN)
        assert first["final"] == "MOMENTUM_REJECT" and bot.recheck.waiting() == [CLEAN]
        assert await bot.recheck_once() == []               # toujours trop jeune : aucun audit
        api.pair_age_min = 45
        res = await bot.recheck_once()
        left = bot.recheck.waiting()
        await bot.aclose()
        return res, left
    res, left = asyncio.run(go())
    assert res[0]["position_id"] and res[0]["source"] == "recheck" and left == []


def test_recheck_repeats_the_security_audit():
    api = FakeApis()

    async def go():
        api.pair_age_min = 5
        bot = _bot(api)
        await bot.process(CLEAN)
        api.pair_age_min = 45
        api.report_overrides = {"mintAuthority": "X" * 32}
        res = await bot.recheck_once()
        n = len(bot.trader.open_positions())
        await bot.aclose()
        return res, n
    res, n = asyncio.run(go())
    assert res[0]["deterministic"] == "REJECT" and n == 0


# --- apprentissage --------------------------------------------------------------------
def _market(store, start, n, win_rate, seed, prefix):
    """Jetons « volume en pause » : écartés par la règle de base, gagnants avec probabilité win_rate."""
    rng = random.Random(seed)
    for i in range(n):
        t0, mint = start + i * 600, f"{prefix}{i}"
        store.db.execute("INSERT INTO observations VALUES (?,?,?,?,?)",
                         (t0, mint, 1.0, 3.0, json.dumps({**GOOD, "volume_m5_usd": 3_000})))
        end = 2.6 if rng.random() < win_rate else 0.6
        store.db.executemany("INSERT INTO snapshots VALUES (?,?,?,?)",
                             [(t0 + k * 60, mint, 1 + (end - 1) * min(1, k / 30), 40_000) for k in range(1, 170)])
    store.db.commit()


def _learn(future_win_rate):
    clock = [0.0]
    store = DataStore()
    learner = Learner(":memory:", EntryRules(), ExitRules(), clock=lambda: clock[0], store=store)
    _market(store, 0, 60, 0.6, 1, "past")
    clock[0] = 60 * 600 + 4 * 3600
    assert [c["status"] for c in learner.step()["changes"]] == ["TESTING"]
    assert learner.active() is None                          # jamais adoptée sur le passé
    _market(store, clock[0], 120, future_win_rate, 2, "new")
    clock[0] += 120 * 600 + 4 * 3600
    return learner, learner.step()


def test_rule_is_adopted_only_after_winning_on_new_tokens():
    learner, res = _learn(0.6)
    assert [c["status"] for c in res["changes"]] == ["PROMOTED"]
    assert learner.active().stats["n"] >= 50


def test_rule_that_only_worked_in_the_past_is_dropped():
    learner, res = _learn(0.05)
    assert [c["status"] for c in res["changes"]] == ["RETIRED"] and learner.active() is None


def test_promoted_rule_is_withdrawn_when_it_loses():
    learner, _ = _learn(0.6)
    now = learner.clock()
    _market(learner.store, now, 60, 0.05, 3, "late")
    learner.clock = lambda: now + 60 * 600 + 4 * 3600
    assert "RETIRED" in [c["status"] for c in learner.step()["changes"]] and learner.active() is None


def test_learned_rules_cannot_touch_security():
    params = {"min_age": 10.0, "max_age": 360.0, "min_accel": 0.0, "min_bs5": 0.0, "stop": 12.0, "tp": 100.0, "hold": 60.0}
    rule = entry_for(params, EntryRules())
    assert rule.min_liquidity_usd == EntryRules().min_liquidity_usd
    assert not evaluate_entry({**GOOD, "liquidity_usd": 14_000}, rule)[0]
    assert exit_for(params, ExitRules()).stop_loss_pct == -12.0
    assert p_not_positive([-5.0] * 50) == 1.0 and p_not_positive([5.0] * 50) < 0.001


def test_policy_change_waits_for_open_positions_and_is_ignored_live(tmp_path):
    from bot import Bot
    api, path = FakeApis(), str(tmp_path / "b.sqlite3")

    async def go():
        bot = Bot(replace(Settings(), db_path=path, social_enabled=False), client=api.client())
        await bot.process(CLEAN)
        assert bot.trader.open_positions()
        params = {"min_age": 15.0, "max_age": 360.0, "min_accel": 0.0, "min_bs5": 0.0, "stop": 12.0, "tp": 100.0, "hold": 60.0}
        learner = bot._learner()
        learner.db.execute("INSERT INTO policies (born, params, status) VALUES (?,?,?)", (time.time(), json.dumps(params), "PROMOTED"))
        learner.db.commit()
        learner.close()
        bot.refresh_policy()
        assert bot.policy_id is None
        bot.trader.db.execute("UPDATE positions SET status='CLOSED'")
        bot.trader.db.commit()
        bot.refresh_policy()
        assert bot.policy_id == 1 and bot.trader.rules.stop_loss_pct == -12.0
        assert (await bot.learn_once()) is not None
        await bot.aclose()
    asyncio.run(go())


def test_paths_export(tmp_path):
    db, out = str(tmp_path / "b.sqlite3"), str(tmp_path / "p.gz")
    store = DataStore(db)
    _market(store, 0, 2, 1, 1, "x")
    store.close()
    assert dump(db, out) == 2
    row = json.load(gzip.open(out))[0]
    assert row["snaps"][0][0] == 60 and row["features"]["dex_id"] == "pumpswap"
