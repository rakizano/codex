"""Hypothèse 17 : noter chaque relevé de 5 min d'un jeton sain écarté, avec LOGIT et River. 2e argument : force d'un signal caché exprès, pour vérifier la méthode."""
import h16, math, numpy as np
from commun16 import *
from sklearn.linear_model import LogisticRegression
from river import linear_model, optim, preprocessing
from strategy.entry import FEATURES
STRESS = M.CostScenario("stress", slip_mult=2.0, slip_floor_pct=4.41, size_sol=0.05)
FTS = [k for k in FEATURES if k != "dex_id"] + ["price_change_m5"]; CTRL = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0   # force du signal caché, en écarts-types
METEO = {}
def meteo60(t, m):
    k = int(t // 300) * 300                                 # arrondi vers le passé
    if k not in METEO: METEO[k] = h16.meteo(k, None, 60)
    return [METEO[k][n] for n in ("LARGEUR", "MEDIANE", "TRANSITION")]
def net2(m, t, p, f):
    a = net_regles(m, t, p, f)
    if a is None: return None
    old, M.COST = M.COST, STRESS
    try: b = net_regles(m, t, p, f)
    finally: M.COST = old
    return a, a if b is None else b
nan = float("nan"); num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else nan
R, base, r0 = [], [], random.Random(17)                     # R : (jeton, t0, t achat, mesures, net, net stress)
tk = defaultdict(list)
for t, m, f in db.execute("SELECT ts, mint, features FROM ticks ORDER BY ts"): tk[m].append((t, json.loads(f)))
for m, t0, p0, f0 in TOK:
    if p0 and (z := net2(m, t0, p0, f0)): base.append((m, t0, t0, *z))
    prev = f0
    for t, f in tk.get(m, []):
        x = [num(f.get(k)) for k in FTS]; q = [num(prev.get(k)) for k in FTS]; prev = f
        nxt = next((s for s in M.readings(None, m, t + 0.5, t + 180) if s[1]), None)
        if nxt is None or not p0 or num(f.get("liquidity_usd")) < 15000 or not num(f.get("liquidity_usd")) > 0: continue
        if nxt[2] is not None and nxt[2] < 15000: continue
        haut = max((s[1] for s in M.readings(None, m, t0, t) if s[1]), default=p0); now = prix(m, t) or p0
        rets = [now / b - 1 if (b := prix(m, t - 60 * w)) else nan for w in (15, 30, 60)]
        z = net2(m, nxt[0], nxt[1], f0)
        if z is None: continue
        extra = [now / p0 - 1, now / haut - 1, (t - t0) / 60]
        v = x + [a - b for a, b in zip(x, q)] + rets + extra + [num(a) for a in meteo60(t, m)]
        if CTRL: v.append(r0.gauss(0, 1) + CTRL * (z[0] > 40))   # information volontairement donnée au modèle
        R.append((m, t0, nxt[0], v, *z))
X = np.array([r[3] for r in R]); y = np.array([max(-100, min(300, r[4])) for r in R]); mint = np.array([r[0] for r in R]); T0 = np.array([r[1] for r in R])
print("fenêtre : H17", f"CONTROLE {CTRL}" if CTRL else "", "| relevés utilisables", len(R), "| jetons", len(set(mint)), "| net moyen par relevé", round(y.mean(), 1), "| acheter à l'audit", round(moy([b[3] for b in base]), 1), "n", len(base))
def prep(A, B):
    """Échelle logarithmique, centrée et réduite avec le passé seul, bornée à 5 écarts-types ; donnée absente = moyenne + indicateur."""
    g = lambda Z: np.sign(Z) * np.log1p(np.abs(Z)); A2, B2 = g(A), g(B)
    ok = ~np.isnan(A2); n = np.maximum(1, ok.sum(0)); mu = np.where(ok, A2, 0).sum(0) / n
    sd = np.sqrt((np.where(ok, A2 - mu, 0) ** 2).sum(0) / n); sd[sd < 1e-9] = 1
    return [np.hstack([np.where(np.isnan(Z), 0, np.clip((Z - mu) / sd, -5, 5)), np.isnan(Z) * 1.0]) for Z in (A2, B2)]
GROS = 40.0                                                 # gros gain : net >= +40 % (3 % des instants)
def logit(A, a, g, B):
    """Probabilité d'un gros gain. Chaque jeton pèse autant, et le poids total vaut le nombre de jetons."""
    n = {m: c for m, c in zip(*np.unique(g, return_counts=True))}; P, Q = prep(A, B)
    if len(set(a > GROS)) < 2: return np.zeros(len(B))
    return LogisticRegression(C=.1, max_iter=500).fit(P, a > GROS, sample_weight=[1 / n[m] for m in g]).decision_function(Q)
def seuil(notes, g):
    d = {}
    for s, m in zip(notes, g): d[m] = max(d.get(m, -1e9), s)
    return float(np.quantile(list(d.values()), .8))
def premier(notes, g, idx, s, pris, out):
    for j in sorted(idx, key=lambda j: R[j][2]):
        if notes[j] >= s and mint[j] not in pris: pris.add(mint[j]); out.append(R[j])
def marche(yy, seulement=None):
    jours = sorted({int(t // 86400) for t in T0}); achats = {"LOGIT": [], "ENLIGNE": []}; pris = {k: set() for k in achats}
    NR, NE = np.full(len(R), np.nan), np.full(len(R), np.nan); appris = set(); debut = None
    mod = preprocessing.StandardScaler() | linear_model.LogisticRegression(optimizer=optim.SGD(.05), l2=.001, intercept_lr=.05)
    brut = lambda x: mod["LogisticRegression"]._raw_dot_one(mod["StandardScaler"].transform_one(x))
    nb = {m: c for m, c in zip(*np.unique(mint, return_counts=True))}
    dic = lambda v: {i: (0.0 if a != a else math.copysign(math.log1p(abs(a)), a)) for i, a in enumerate(v)}
    ordre = np.argsort(T0, kind="stable"); passe_e = []
    for d in jours:
        t = d * 86400; tr = np.flatnonzero(T0 < t - 30 * 3600); te = np.flatnonzero((T0 >= t) & (T0 < t + 86400))
        for j in ordre:                                       # au fil de l'eau : noter d'abord, apprendre ensuite
            if T0[j] >= t - 30 * 3600: break
            if j in appris: continue
            x = dic(X[j]); passe_e.append((brut(x), mint[j])); mod["StandardScaler"].learn_one(x); mod["LogisticRegression"].learn_one(mod["StandardScaler"].transform_one(x), bool(yy[j] > GROS), w=1 / nb[mint[j]] * 20); appris.add(j)
        if len(set(mint[tr])) < 200 or not len(te): continue
        debut = debut or t
        if seulement != "ENLIGNE":
            q = np.quantile(T0[tr], [.2, .4, .6, .8]); bl = np.searchsorted(q, T0[tr], "right"); oof = np.empty(len(tr))
            for b in range(5): oof[bl == b] = logit(X[tr[bl != b]], yy[tr[bl != b]], mint[tr[bl != b]], X[tr[bl == b]])
            NR[te] = logit(X[tr], yy[tr], mint[tr], X[te]); premier(NR, mint, te, seuil(oof, mint[tr]), pris["LOGIT"], achats["LOGIT"])
        if seulement != "LOGIT":
            NE[te] = [brut(dic(X[j])) for j in te]
            rec = passe_e[len(passe_e) // 2:]; premier(NE, mint, te, seuil([a for a, _ in rec], [b for _, b in rec]), pris["ENLIGNE"], achats["ENLIGNE"])
    return achats, debut
def dire(lab, a, stress=5):
    n = [r[4] for r in a]
    if not n: print(lab, "aucun achat"); return
    print(f"{lab:22} achats {len(n):3} | net moyen {moy(n):+.1f}% | médiane {st.median(n):+.1f}% | gagnants {100*moy([x>0 for x in n]):.0f}% | P(<=0) {p_jour([(r[2], r[4]) for r in a]):.3f} | stress {moy([r[5] for r in a]):+.1f}% | sans 5 meilleurs {moy(sorted(n)[:-5]):+.1f}%")
A, debut = marche(y); print("examen à partir du", JOUR(debut) if debut else "jamais")
if not debut: sys.exit("Pas assez de jetons suivis : 200 nécessaires, aucun examen possible.")
for k, a in A.items(): dire(k, a)
b = [x for x in base if x[1] >= debut]; dire("tout acheter à l'audit", [(m, t0, t, None, n, s) for m, t0, t, n, s in b])
te = [j for j in range(len(R)) if T0[j] >= debut]; h = []
for _ in range(300):
    d = {}
    for j in r0.sample(te, len(te)): d.setdefault(mint[j], j)
    h.append(moy([y[j] for j in d.values()]))
print("instant au hasard par jeton :", round(moy(h), 1), "%, 95e centile", round(sorted(h)[284], 1))
if not CTRL:                                                 # contrôle : résultats échangés entre jetons
    z = {"LOGIT": [], "ENLIGNE": []}
    par_m = defaultdict(list)
    for j in range(len(R)): par_m[mint[j]].append(j)
    ms = list(par_m)
    for _ in range(20):
        p = ms[:]; r0.shuffle(p); yy = y.copy()
        for a_, b_ in zip(ms, p):
            src = par_m[b_]
            for i, j in enumerate(par_m[a_]): yy[j] = y[src[min(len(src) - 1, i * len(src) // len(par_m[a_]))]]
        for k, a in marche(yy)[0].items(): z[k].append(moy([r[4] for r in a]))
    print("apprentissage sur résultats mélangés :", {k: (round(min(v), 1), round(st.median(v), 1), round(max(v), 1)) for k, v in z.items()})
