#!/usr/bin/env python3
"""Calcule les seuils de la météo du marché sur la période de référence (hypothèse 15). À lancer UNE fois, avant le test.

Usage : python3 scripts/calibrer_meteo.py <base.sqlite3>   (lecture seule, résultat JSON sur la sortie standard)
"""
import calendar
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from meteo import DAY_S, calibrate, day_measure  # noqa: E402

FIRST, LAST = calendar.timegm((2026, 11, 23, 0, 0, 0)), calendar.timegm((2026, 12, 30, 0, 0, 0))


def reference(db) -> tuple[list[int], list[dict]]:
    days = list(range(FIRST, LAST + 1, DAY_S))
    return days, [day_measure(db, d) for d in days]


if __name__ == "__main__":
    con = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
    _, measures = reference(con)
    print(json.dumps({"reference": ["2026-11-23", "2026-12-30"], **calibrate(measures)}))
