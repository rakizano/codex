"""Chargement partagé par entonnoir.py, h16.py et h17.py. Lecture seule."""
import bisect, json, random, sqlite3, statistics as st, sys, time
from collections import defaultdict
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "src")]
import meteo as M
from config import Settings
RULES = Settings.from_env().exit_rules
db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
SNAP = defaultdict(list)
for m, t, p, l in db.execute("SELECT mint, ts, price_usd, liquidity_usd FROM snapshots ORDER BY ts"):
    SNAP[m].append((t, p, l))
TS = {m: [x[0] for x in v] for m, v in SNAP.items()}
M.readings = lambda _, m, a, b: SNAP[m][bisect.bisect_left(TS.get(m, []), a):bisect.bisect_right(TS.get(m, []), b)] if m in TS else []
END = max(v[-1] for v in TS.values())
TOK = M.healthy(None or db, 0, 1e12)                          # (mint, t0, p0, mesures), dans l'ordre du temps
JOUR = lambda t: time.strftime("%d/%m", time.gmtime(t))
def prix(m, t, tol=300):
    """Dernier prix connu, au plus `tol` secondes avant t."""
    for r in reversed(M.readings(None, m, t - tol, t)):
        if r[1]: return r[1]
def net_regles(m, t, p, f):
    """Résultat net des règles de vente actuelles. None si la vente n'est pas observable."""
    if not p: return None
    r = M.replay(None, m, t, p, f, RULES, min(END, t + 30 * 3600))
    return r[0] if r else None
moy = lambda x: sum(x) / len(x) if x else float("nan")
def p_jour(rows, draws=20000, seed=1):
    """Part des tirages de jours entiers où la moyenne par achat est <= 0. rows = [(t, net)]."""
    d = defaultdict(list)
    for t, n in rows: d[int(t // 86400)].append(n)
    g, r = [(sum(v), len(v)) for v in d.values()], random.Random(seed)
    k = 0
    for _ in range(draws):
        s = r.choices(g, k=len(g)); k += sum(a for a, _ in s) <= 0
    return k / draws
