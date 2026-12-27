import asyncio
import json
import logging
from dataclasses import replace

import httpx
import pytest

from config import Settings
from fake_apis import CLEAN, HONEYPOT, FakeApis
from notify import GitHubNotifier, TelegramNotifier, entry_message
from strategy.backtest import DataStore
from strategy.postmortem import PostMortem, outcome
from strategy.shadow import ShadowLedger
from paper_trader import PaperTrader
from test_bot import _bot

TOKEN = "123456:" + "A" * 35
H = 3600.0


def run(coro):
    return asyncio.run(coro)


async def _no_sleep(_):
    pass


def _tg(responses, seen):
    def handler(req):
        seen.append(req)
        r = responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


# --- Telegram ------------------------------------------------------------------

@pytest.mark.parametrize("token,chat", [(None, "1"), (TOKEN, None), ("../evil", "1")])
def test_notifier_disabled_without_valid_config(token, chat):
    seen = []
    assert run(TelegramNotifier(token, chat, _tg([], seen)).send("x")) is False
    assert seen == []


def test_notifier_retries_once_on_429_then_succeeds():
    seen = []
    c = _tg([httpx.Response(429, json={"parameters": {"retry_after": 1}}), httpx.Response(200)], seen)
    assert run(TelegramNotifier(TOKEN, "42", c, sleep=_no_sleep).send("salut")) is True
    assert json.loads(seen[1].content)["chat_id"] == "42" and len(seen) == 2


@pytest.mark.parametrize("resp", [httpx.Response(401), httpx.ConnectError(f"https://x/bot{TOKEN}/")])
def test_notifier_failure_never_raises_nor_logs_token(resp, caplog):
    caplog.set_level(logging.DEBUG)
    assert run(TelegramNotifier(TOKEN, "42", _tg([resp], [])).send("x")) is False
    assert TOKEN not in caplog.text


def test_settings_mask_telegram(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "987654")
    s = Settings.from_env()
    assert s.telegram_bot_token == TOKEN
    assert TOKEN not in str(s.redacted()) and "987654" not in str(s.redacted())


def test_bot_alerts_on_entry_and_exit_but_not_on_rejection():
    api, sent = FakeApis(), []

    async def go():
        bot = _bot(api, telegram_bot_token=TOKEN, telegram_chat_id="42")
        inner = bot.notifier._client
        bot.notifier._client = _tg([httpx.Response(200)] * 9, sent)
        await bot.process(HONEYPOT)
        await bot.notifier.flush()
        assert sent == []
        res = await bot.process(CLEAN)
        assert res["position_id"]
        api.exit_multiplier = 0.3
        assert await bot.monitor_once()
        await bot.notifier.flush()
        bot.notifier._client = inner
        await bot.aclose()

    run(go())
    texts = [json.loads(r.content)["text"] for r in sent]
    assert len(texts) == 2 and CLEAN in texts[0] and "SIMULÉ" in texts[0] and "Simulé · Clôture" in texts[1]


# --- GitHub ----------------------------------------------------------------------

class FakeGitHub:
    def __init__(self, status=200):
        self.issues, self.comments, self.status = [], [], status

    def __call__(self, req):
        if self.status != 200:
            return httpx.Response(self.status)
        body = json.loads(req.content) if req.content else None
        if req.method == "GET":
            return httpx.Response(200, json=self.issues)
        if req.url.path.endswith("/comments"):
            self.comments.append(body["body"])
            return httpx.Response(201, json={})
        self.issues.insert(0, {"number": len(self.issues) + 1, "state": "open", "comments": 0, **body})
        return httpx.Response(201, json=self.issues[0])

    def notifier(self):
        return GitHubNotifier("tok", "me/repo", httpx.AsyncClient(transport=httpx.MockTransport(self)))


def test_github_creates_one_issue_and_closing_it_mutes():
    gh = FakeGitHub()

    async def go():
        n = gh.notifier()
        await n.start()
        n.push("a")
        n.push("b")
        await n.flush()
        gh.issues[0]["state"] = "closed"
        assert await n.send("c") is False
        gh.issues[0].update(state="open", comments=2000)
        assert await n.send("d") is True

    run(go())
    assert gh.comments == ["a", "b", "d"] and len(gh.issues) == 2
    assert gh.issues[-1]["body"].startswith("@me ")


def test_github_failure_is_silent_and_unconfigured_is_disabled():
    n = FakeGitHub(status=403).notifier()
    run(n.start())
    assert run(n.send("x")) is False
    assert not GitHubNotifier(None, "me/repo", None).enabled


def test_bot_uses_github_without_telegram_and_skips_simulated_exits():
    api, gh = FakeApis(), FakeGitHub()

    async def go():
        bot = _bot(api, alerts_github_token="tok", alerts_github_repo="me/repo")
        inner, bot.notifier._client = bot.notifier._client, gh.notifier()._client
        await bot.process(CLEAN)
        api.exit_multiplier = 0.3
        assert await bot.monitor_once()
        await bot.notifier.flush()
        bot.notifier._client = inner
        await bot.aclose()

    run(go())
    assert len(gh.comments) == 1 and CLEAN in gh.comments[0]


# --- post-mortem ----------------------------------------------------------------

@pytest.mark.parametrize("path,verdict", [
    ([(1, 0.9), (2, 3.0), (3, 0.2)], "MANQUE"),              # la chute APRÈS la cible ne compte pas
    ([(1, 0.5), (2, 3.0)], "MONTEE_APRES_STOP"),
    ([(1, 1.4), (2, 0.1)], "REJET_SANS_REGRET"),
])
def test_outcome_verdicts(path, verdict):
    assert outcome(0, 1.0, [(t * 60, x, 50_000) for t, x in path], 2.0, 38)["verdict"] == verdict


def test_outcome_ignores_prices_without_liquidity():
    r = outcome(0, 1.0, [(60, 1.1, 50_000), (120, 50.0, 10), (180, 60.0, None)], 2.0, 38)
    assert r["peak_x"] == 1.1 and r["verdict"] == "REJET_SANS_REGRET"
    assert outcome(0, 1.0, [(60, 50.0, 10)], 2.0, 38) is None


def _world():
    t = [1_000_000.0]
    clock = lambda: t[0]  # noqa: E731
    sh, data, tr = ShadowLedger(clock=clock), DataStore(clock=clock), PaperTrader(":memory:", clock=clock)
    return t, sh, data, tr, PostMortem(sh.db, data.db, tr.db, clock=clock)


def _reject(t, sh, data, mint, xs, flags=("PAIR_TOO_YOUNG(5<30min)",)):
    start = t[0]
    assert sh.record(mint, "scan", list(flags), {"price_usd": 1.0, "liquidity_usd": 50_000})
    for i, x in enumerate(xs, 1):
        t[0] = start + i * 60
        data.record_snapshots([(mint, x, 50_000)])
    t[0] = start


def test_report_keeps_denominator_and_waits_for_window():
    t, sh, data, tr, pm = _world()
    _reject(t, sh, data, "UP", [1.2, 10.0])
    for i in range(29):
        _reject(t, sh, data, f"DOWN{i}", [0.9, 0.1])
    assert pm.report()["rejected"] == 0            # fenêtre de 24 h non terminée
    t[0] += 25 * H
    r = pm.report()
    d = r["by_reason"]["PAIR_TOO_YOUNG"]
    assert (r["missed"], d["n"], d["missed_rate_pct"]) == (1, 30, 3.3)
    assert d["conclusion"] == "A_TESTER_HORS_ECHANTILLON"
    assert r["top_missed"][0]["outcome"]["peak_x"] == 10.0
    assert "peak_x" not in r["top_missed"][0]["t0"]


def test_small_sample_gives_no_conclusion():
    t, sh, data, tr, pm = _world()
    _reject(t, sh, data, "UP", [10.0])
    t[0] += 25 * H
    assert pm.report()["by_reason"]["PAIR_TOO_YOUNG"]["conclusion"] == "PAS_ASSEZ_DE_DONNEES"


def test_token_postmortem_never_suggests_loosening_security():
    t, sh, data, tr, pm = _world()
    tr.record_audit("BAD", "REJECT", ["TOP10_CONCENTRATION(40.0%)"])
    tr.record_audit("YOUNG", "MOMENTUM_REJECT", ["PAIR_TOO_YOUNG(5<30min)"])
    assert pm.token("BAD")["why_not_entered"] == "SECURITY" and "ne pas assouplir" in pm.token("BAD")["lesson"]
    assert pm.token("YOUNG")["why_not_entered"] == "SELECTION"
    assert pm.token("ABSENT")["why_not_entered"] == "NEVER_SEEN"


def test_digest_sent_once_and_retried_after_failure():
    api, sent = FakeApis(), []

    async def go():
        bot = _bot(api, telegram_bot_token=TOKEN, telegram_chat_id="42")
        inner, bot.notifier._client = bot.notifier._client, _tg([httpx.Response(500), httpx.Response(200)], sent)
        real = bot.shadow.clock()
        t = [real - 30 * H]
        bot.shadow.clock = bot.data.clock = lambda: t[0]
        _reject(t, bot.shadow, bot.data, "UP", [1.1, 5.0])
        counts = [await bot.postmortem_once() for _ in range(3)]
        bot.notifier._client = inner
        await bot.aclose()
        return counts

    assert run(go()) == [0, 1, 0]
    assert "x5" in json.loads(sent[1].content)["text"]


def test_entry_message_links_pumpfun_only_for_its_tokens():
    from memecoin.filters import Metrics
    pump = "2DJHA6raumg7j1t5GFxzyYLij3sGoEBBsvs1wSs3pump"
    msg = lambda m: entry_message(m, None, "PAPER_ENTRY", "scan", Metrics(), {}, None)  # noqa: E731
    assert f"https://pump.fun/coin/{pump}" in msg(pump)
    assert "pump.fun" not in msg(CLEAN) and f"https://gmgn.ai/sol/token/{CLEAN}" in msg(CLEAN)
