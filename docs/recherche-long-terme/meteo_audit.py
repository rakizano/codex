"""Audit, en lecture seule, des données nécessaires à l'indice « météo du marché » (hypothèse 15)."""
import json
import sqlite3
import statistics as st
import sys
import time
from collections import Counter, defaultdict

db = sqlite3.connect(f"file:{sys.argv[1] if len(sys.argv) > 1 else 'data/bot.sqlite3'}?mode=ro", uri=True)
day = lambda t: time.strftime("%d/%m", time.gmtime(t))  # noqa: E731
one = lambda q, *a: db.execute(q, a).fetchone()  # noqa: E731
print("fenêtre : lecture", time.strftime("%d/%m/%Y %H:%M", time.gmtime()), "UTC")
for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY 1").fetchall():
    print(f"  table {t:22} {one(f'SELECT COUNT(*) FROM {t}')[0]:>9} lignes")
for t, c in (("observations", "ts"), ("snapshots", "ts"), ("audits", "ts"), ("positions", "opened_at")):
    a, b = one(f"SELECT MIN({c}), MAX({c}) FROM {t}")
    print(f"{t} : du {day(a)} au {day(b)} {time.strftime('%H:%M', time.gmtime(b))}")
print("audits par verdict", db.execute("SELECT verdict, COUNT(*) FROM audits GROUP BY 1 ORDER BY 2 DESC").fetchall())
print("achats par moteur", db.execute("SELECT source, COUNT(*) FROM positions GROUP BY 1").fetchall())

# Signaux admissibles : audits.verdict = 'WATCHLIST_PAPER' (décision d'achat, avant les limites du portefeuille)
sig = db.execute("SELECT ts, mint FROM audits WHERE verdict='WATCHLIST_PAPER' ORDER BY ts").fetchall()
lag = [min((abs(ts - o[0]) for o in db.execute("SELECT ts FROM observations WHERE mint=?", (m,))), default=None) for ts, m in sig]
print("signaux admissibles", len(sig), "jetons distincts", len({m for _, m in sig}), "sans observation à moins de 2 min",
      sum(x is None or x > 120 for x in lag))
per = Counter(day(ts) for ts, _ in sig)
opened = Counter(day(t) for (t,) in db.execute("SELECT opened_at FROM positions"))
print("signaux par jour", dict(per)); print("achats par jour", dict(opened))

obs = db.execute("SELECT mint, MIN(ts), price_usd, features FROM observations GROUP BY mint ORDER BY 2").fetchall()
kinds, gaps, late, per_day = Counter(), [], [], defaultdict(Counter)
for mint, t0, p0, feats in obs:
    rows = db.execute("SELECT ts, price_usd, liquidity_usd FROM snapshots WHERE mint=? AND ts>? AND ts<=? ORDER BY ts",
                      (mint, t0, t0 + 7800)).fetchall()
    at = [r for r in rows if r[0] >= t0 + 7200]
    if time.time() - t0 < 7800:
        k = "trop récent"
    elif not p0:
        k = "prix de départ absent"
    elif not at:
        k = "aucun relevé à 2 h (collecte arrêtée)"
    elif any(r[1] for r in at):
        k = "prix à 2 h, liquidité < 1000 $" if next(r for r in at if r[1])[2] is not None and next(r for r in at if r[1])[2] < 1000 else "prix à 2 h"
        late.append(next(r for r in at if r[1])[0] - t0 - 7200)
    else:
        k = f"relevés vides à 2 h ({'>=3' if len(at) >= 3 else '<3'})"
    kinds[k] += 1
    per_day[day(t0)][k] += 1
    ts = [t0] + [r[0] for r in rows]
    gaps.append(max((b - a for a, b in zip(ts, ts[1:])), default=7800))
print("jetons sains", len(obs), dict(kinds))
print("retard du prix à 2 h (s) : médiane, p95, max", [round(x) for x in (st.median(late), st.quantiles(late, n=20)[-1], max(late))])
print("plus long trou sur 2 h (s) : médiane, p95, max", [round(x) for x in (st.median(gaps), st.quantiles(gaps, n=20)[-1], max(gaps))])
print("relevés sans prix", one("SELECT COUNT(*) FROM snapshots WHERE price_usd IS NULL")[0], "sans liquidité (prix connu)",
      one("SELECT COUNT(*) FROM snapshots WHERE price_usd IS NOT NULL AND liquidity_usd IS NULL")[0])
f = Counter(k for *_, x in obs for k, v in json.loads(x or "{}").items() if v is not None)
print("impact connu", f["impact_pct"], "aller-retour coté", f["rt_quote_pct"], "moteur connu", f["source"])
stamps = [r[0] for r in db.execute("SELECT DISTINCT ts FROM snapshots ORDER BY ts")]
hole = [(day(a), round((b - a) / 60)) for a, b in zip(stamps, stamps[1:]) if b - a > 600]
print("arrêts de collecte > 10 min (jour, minutes)", hole)
print("jetons sains par jour", {k: sum(v.values()) for k, v in per_day.items()})
