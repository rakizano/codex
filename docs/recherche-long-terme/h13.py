# H13 : score de hausse (voir PROTOCOLE.md). Usage : python3 h13.py <paths.json.gz>
import contextlib, io, sys
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
with contextlib.redirect_stdout(io.StringIO()):
    from h12 import P, trade, show, boot
def res(p, c): return trade([[0, 1.0, 1e9]] + p["snaps"], 0, "A", c)
Q = [(p, res(p, .0225), res(p, .0441)) for p in P]; Q = [q for q in Q if q[1] is not None]
num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and np.isfinite(v) else np.nan
def feats(f):
    f = {k: num(v) for k, v in f.items()}; g = lambda k: f.get(k, np.nan)
    with np.errstate(all="ignore"):
        f["accel"] = g("volume_m5_usd") * 12 / g("volume_h1_usd") if g("volume_h1_usd") else np.nan
        f["bs5"] = g("buys_m5") / max(1, g("sells_m5")); f["liqmc"] = g("liquidity_usd") / g("mcap_usd") if g("mcap_usd") else np.nan
    return f
F = [feats(q[0]["features"]) for q in Q]
K = sorted({k for f in F for k, v in f.items() if np.isfinite(v)})
X = np.array([[f.get(k, np.nan) for k in K] for f in F]); T = np.array([q[0]["t0"] for q in Q])
Y = np.array([q[1] for q in Q]); S = np.array([q[2] for q in Q]); D = (T // 86400).astype(int)
def prep(A, B):
    out = []
    for j in range(A.shape[1]):
        a, b = A[:, j], B[:, j]; ok = np.sort(a[np.isfinite(a)]); miss = ~np.isfinite(b)
        if len(ok) < 20: continue
        r = (np.searchsorted(ok, b, "left") + np.searchsorted(ok, b, "right")) / 2 / len(ok) - .5
        out += [np.where(miss, 0, r), miss.astype(float)]
    return np.array(out).T
def fitpred(A, y, B): return Ridge(alpha=30).fit(prep(A, A), y).predict(prep(A, B))
def walk(Y):
    pick, seen = [], []
    for d in sorted(set(D)):
        today = np.where(D == d)[0]; past = np.where(T < d * 86400 - 86400)[0]
        if len(past) < 200: continue
        oof = np.empty(len(past))
        for a, b in KFold(5).split(past): oof[b] = fitpred(X[past[a]], Y[past[a]], X[past[b]])
        s = fitpred(X[past], Y[past], X[today]); seen += list(today); pick += list(today[s > np.quantile(oof, .8)])
    return np.array(pick, int), np.array(seen, int)
if __name__ == "__main__":
    pick, seen = walk(Y); print("mesures", len(K), "| jetons jugés", len(seen), "achetés", len(pick), "| doublent :", f"{np.mean([max(x for t,x,l in Q[i][0]['snaps'] if t<=86400)>=2 for i in pick]):.0%} contre {np.mean([max(x for t,x,l in Q[i][0]['snaps'] if t<=86400)>=2 for i in seen]):.0%}")
    v = lambda i, y: list(zip(D[i].tolist(), y[i].tolist()))
    show("SCORE 2,25 %", v(pick, Y)); show("SCORE stress", v(pick, S)); show("TOUT ACHETER 2,25 %", v(seen, Y))
    g = np.random.default_rng(1); c = []
    for _ in range(20):
        i, _s = walk(g.permutation(Y)); c.append(Y[i].mean() if len(i) else 0)
    print("contrôle mélangé : moyenne", round(float(np.mean(c)), 1), "max", round(float(max(c)), 1))
