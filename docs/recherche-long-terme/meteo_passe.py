"""Regard sur le passé de la météo du marché (hypothèse 15) : DESCRIPTIF, jamais un verdict, aucun réglage n'en est tiré.

Deux lectures : « figé » (seuils de toute la période, donc trop flatteur) et « au fil de l'eau » (seuils des seuls jours
précédents, au moins 14). Usage : python3 meteo_passe.py <base.sqlite3>"""
import json
import random
import sqlite3
import statistics as st
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from calibrer_meteo import reference  # noqa: E402
from config import Settings  # noqa: E402
from meteo import (BIG_RISE, DAY_S, INCONNU, ORANGE, ROUGE, VERT, Meteo, calibrate, classify, day_gap, healthy,  # noqa: E402
                   missing_reason, portfolio, replay, results, shuffled_p, token_net, without_best)

src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
print("fenêtre : passé, descriptif")
days, measures = reference(src)
ref = calibrate(measures)
print("SEUILS", json.dumps({"reference": ["2026-11-23", "2026-12-30"], **ref}))
frozen = {d: classify(ref, m)[0] for d, m in zip(days, measures)}
live = {}
for i, (d, m) in enumerate(zip(days, measures)):
    past = [x for x in measures[:i] if missing_reason(x) is None]
    live[d] = classify(calibrate(past), m)[0] if len(past) >= 14 else None
s = Settings.from_env()
limits = {"daily_max_loss_sol": s.daily_max_loss_sol, "max_open_positions": s.max_open_positions, "reentry_cooldown_h": s.reentry_cooldown_h,
          "bankroll_sol": s.paper_bankroll_sol, "source_cb_max_losses": s.source_cb_max_losses}
now = src.execute("SELECT MAX(ts) FROM snapshots").fetchone()[0]
helper = Meteo.__new__(Meteo)
helper.db = src
nets, x2 = {}, {}
for d in days:
    toks = [t for t in healthy(src, d, d + DAY_S) if t[1] + 7800 <= now]
    nets[d] = [n for n in (token_net(src, *t) for t in toks) if n is not None]
    x2[d] = (sum(helper._max_x(m, t0, p0) >= BIG_RISE for m, t0, p0, _ in toks if p0), len(toks))
for d, m in zip(days, measures):
    f = lambda v: "   -" if v is None else f"{v:4.0f}"  # noqa: E731
    print(time.strftime("%d/%m", time.gmtime(d)), f"veille : {m['exploitables']:2}/{m['detectes']:2} jetons, gagnants {f(m['part'])} %, médiane {f(m['mediane'])} %",
          f"{frozen[d]:8} {str(live[d]):8}", f"jour : n {len(nets[d]):2} moyenne {f(st.mean(nets[d]) if nets[d] else None)} %")
signals = []
for ts, mint in src.execute("SELECT ts, mint FROM audits WHERE verdict='WATCHLIST_PAPER' AND ts>=? ORDER BY ts", (days[0],)).fetchall():
    o = helper._observation(mint, ts)
    r = o and replay(src, mint, o[0], o[1], o[2], s.exit_rules, o[0] + s.exit_rules.max_hold_minutes * 60 + 600)
    d = int(ts // DAY_S) * DAY_S
    signals.append({"ts": ts, "mint": mint, "source": (o and o[2].get("source")) or "scan", "jour": d, "r": r})
print("signaux", len(signals), "non jugeables", sum(x["r"] is None for x in signals))
real = src.execute("SELECT COUNT(*), SUM(pnl_sol), AVG(pnl_pct) FROM positions WHERE status='CLOSED' AND opened_at>=?", (days[0],)).fetchone()
print("ventes réelles du bot fictif sur la période", real)
for name, state in (("figé", frozen), ("au fil de l'eau", live)):
    use = [d for d in days if state[d]]
    print(f"== {name} :", dict(Counter(state[d] for d in use)))
    g, r = ([nets[d] for d in use if state[d] == c and nets[d]] for c in (VERT, ROUGE))
    if len(g) > 1 and len(r) > 1:
        rest = day_gap(without_best(g), without_best(r))
        print(f"   marché : verts {st.mean(map(st.mean, g)):+.1f} %, rouges {st.mean(map(st.mean, r)):+.1f} %, écart {day_gap(g, r):+.1f} points, P = {shuffled_p(g, r):.3f}, sans les 5 meilleurs {rest:+.1f}")
    for c in (VERT, ORANGE, ROUGE, INCONNU):
        a = [x2[d] for d in use if state[d] == c]
        print(f"   {c} : {sum(x for x, _ in a)} jetons x2 sur {sum(n for _, n in a)}")
    sig = [{**x, "etat": state[x["jour"]], "pnl_pct": x["r"][0], "sortie": x["r"][1]} for x in signals if x["r"] and state[x["jour"]]]
    for label, skip in (("A", False), ("B", True)):
        print("  ", label, results(portfolio(sig, limits, skip)))
allm = [st.mean(v) for v in nets.values() if v]
sd = st.stdev(allm)
print("écart-type des moyennes par jour", round(sd, 1), "autocorrélation d'un jour à l'autre", round(st.correlation(allm[:-1], allm[1:]), 2))
rnd = random.Random(1)
for k in (12, 14, 30, 60, 120):
    gaps = sorted(st.mean(rnd.choices(allm, k=k)) - st.mean(rnd.choices(allm, k=k)) for _ in range(20000))
    print(f"   {k} jours par couleur : le hasard seul dépasse {gaps[int(.99 * 20000)]:.0f} points 1 fois sur 100")
