#!/usr/bin/env python3
"""Exporte l'état du bot en JSON pour l'interface web (web/index.html).

Travaille sur une COPIE de la base : le bot peut tourner pendant l'export. Aucun appel réseau, et
aucun secret ni réglage privé dans la sortie, car le fichier est publié dans un dépôt public.

Usage : python3 scripts/export_dashboard.py <fichier.json>
"""
import asyncio
import json
import sqlite3
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from bot import Bot  # noqa: E402
from config import PAPER, Settings  # noqa: E402


def _rows(db, sql, *args):
    cur = db.execute(sql, args)
    names = [c[0] for c in cur.description]
    return [dict(zip(names, r)) for r in cur]


async def export(settings: Settings, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    with tempfile.TemporaryDirectory() as tmp:
        copy = str(Path(tmp) / "copy.sqlite3")
        if Path(settings.db_path).exists():
            src, dst = sqlite3.connect(settings.db_path), sqlite3.connect(copy)
            src.backup(dst)
            src.close()
            dst.close()
        # Jamais LIVE ni d'alerte depuis l'export.
        bot = Bot(replace(settings, db_path=copy, execution_mode=PAPER, telegram_bot_token=None,
                          alerts_github_token=None))
        try:
            db = bot.trader.db
            passed = _rows(db, "SELECT ts, mint FROM audits WHERE verdict='WATCHLIST_PAPER' ORDER BY ts DESC LIMIT 40")
            rejected = _rows(db, "SELECT ts, mint, verdict, flags FROM audits WHERE verdict!='WATCHLIST_PAPER' "
                                 "ORDER BY ts DESC LIMIT 300")
            for r in rejected:
                r["flags"] = [f for f in (r["flags"] or "").split(",") if f]
            last = db.execute("SELECT MAX(ts) FROM audits").fetchone()[0]
            keep = ("verdict", "closed_trades", "open_trades", "realized_pnl_sol", "bankroll_sol", "win_rate_pct",
                    "breakeven_win_rate_observed_pct", "avg_win_pct", "avg_loss_pct", "realized_pnl_24h_sol",
                    "circuit_breaker", "exit_reasons", "audits_by_verdict", "by_source")
            summary = bot.trader.summary()
            t = settings.thresholds
            pnls = [r[0] for r in db.execute("SELECT pnl_sol FROM positions WHERE status='CLOSED' ORDER BY pnl_sol DESC")]
            learner = bot._learner()
            learning = learner.report()
            learner.close()
            reality = {
                "since": db.execute("SELECT MIN(opened_at) FROM positions").fetchone()[0],
                "fees_sol": db.execute("SELECT COALESCE(SUM(fees_sol),0) FROM positions").fetchone()[0],
                "avg_size_sol": db.execute("SELECT AVG(size_sol) FROM positions").fetchone()[0],
                "pnl_without_best2_sol": sum(pnls[2:]) if len(pnls) > 2 else None,
                "waiting_recheck": len(bot.recheck.waiting()) if bot.recheck else 0,
            }
            if bot.pulse is not None:
                for r in passed:
                    r["social"] = bot.pulse.latest(r["mint"])
            return {
                "exported_at": now, "last_audit_at": last,
                "summary": {k: summary[k] for k in keep},
                "bankroll_start_sol": settings.paper_bankroll_sol,
                "open": _rows(db, "SELECT id, mint, source, opened_at, size_sol, peak_pnl_pct, "
                                  "entry_price_usd, remaining_frac, stop_pct FROM positions "
                                  "WHERE status!='CLOSED' ORDER BY opened_at DESC"),
                "closed": _rows(db, "SELECT id, mint, source, opened_at, closed_at, exit_reason, pnl_sol, pnl_pct, "
                                    "size_sol, fees_sol "
                                    "FROM positions WHERE status='CLOSED' ORDER BY closed_at DESC LIMIT 500"),
                "passed": passed, "rejected": rejected, "reality": reality, "learning": learning,
                "vigie": bot.vigie.report() if bot.vigie else None,
                "autres": bot.autres.report() if bot.autres else None,
                "meteo": bot.meteo.report() if bot.meteo else None,
                "liste_noire": bot.liste_noire.report(),
                "rejets": bot.rejets.report() if bot.rejets else None,
                "devis": bot.devis.report() if bot.devis else None,
                "incidents": bot.incidents.report(),
                "postmortem": bot.postmortem.report(20) if bot.postmortem else None,
                "thresholds": {"min_liquidity_usd": t.min_liquidity_usd, "min_lp_locked_pct": t.min_lp_locked_pct,
                               "max_top10_pct": t.max_top10_pct,
                               "insider_max_holding_pct": settings.insider_max_holding_pct,
                               "insider_max_wallets": settings.insider_max_wallets},
            }
        finally:
            await bot.aclose()


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.write_text(json.dumps(asyncio.run(export(Settings.from_env())), ensure_ascii=False), encoding="utf-8")
    print(f"{out} : {out.stat().st_size} octets")
