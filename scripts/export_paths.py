#!/usr/bin/env python3
"""Exporte les trajectoires de prix observées (données de marché publiques) pour la recherche.

Usage : python3 scripts/export_paths.py <fichier.json.gz>
"""
import gzip
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config import Settings  # noqa: E402
from strategy.backtest import DataStore  # noqa: E402


def dump(db_path: str, out: str) -> int:
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    store = DataStore(":memory:")
    src.backup(store.db)
    src.close()
    paths = store.load_paths()
    store.close()
    rows = [{"mint": p.mint, "t0": round(p.t0, 1), "p0": p.p0, "cost_pct": p.cost_pct, "features": p.features,
             # prix relatif à p0 ; relevés datés en secondes depuis T0
             "snaps": [[round(ts - p.t0), float(f"{x / p.p0:.5g}"), None if liq is None else round(liq)]
                       for ts, x, liq in p.snaps]} for p in paths]
    with gzip.open(out, "wt", encoding="utf-8") as f:
        json.dump(rows, f, separators=(",", ":"))
    return len(rows)


if __name__ == "__main__":
    print(dump(Settings.from_env().db_path, sys.argv[1]), "trajectoires")
