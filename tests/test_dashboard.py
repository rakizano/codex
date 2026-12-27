import asyncio
import json
import sys
from dataclasses import replace
from pathlib import Path

from config import Settings
from fake_apis import CLEAN, HONEYPOT, FakeApis
from test_bot import _bot

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from export_dashboard import export  # noqa: E402


def test_export_empty_database(tmp_path):
    db = tmp_path / "absent.sqlite3"
    d = asyncio.run(export(replace(Settings(), db_path=str(db))))
    assert d["summary"]["closed_trades"] == 0 and d["closed"] == [] and d["last_audit_at"] is None
    assert not db.exists()


def test_export_while_bot_runs_and_without_secrets(tmp_path):
    api, path = FakeApis(), str(tmp_path / "bot.sqlite3")

    async def go():
        bot = _bot(api)
        await bot.aclose()
        from bot import Bot
        bot = Bot(replace(Settings(), db_path=path, social_enabled=False), client=api.client())
        await bot.process(CLEAN)
        await bot.process(HONEYPOT)
        api.exit_multiplier = 0.3
        await bot.monitor_once()
        s = replace(Settings(), db_path=path, x_bearer_token="SECRET1", telegram_bot_token="SECRET2",
                    telegram_chat_id="SECRET3", helius_rpc_url="https://rpc.test/?key=SECRET4")
        d = await export(s)          # base ouverte par le bot
        await bot.aclose()
        return d

    d = asyncio.run(go())
    assert [p["mint"] for p in d["passed"]] == [CLEAN] and d["closed"][0]["pnl_sol"] < 0
    assert any(r["mint"] == HONEYPOT and "NO_SELL_ROUTE_HONEYPOT" in r["flags"] for r in d["rejected"])
    assert "SECRET" not in json.dumps(d)
