from commun16 import *
W, NOMS = (15, 30, 60, 120, 240), ("LARGEUR", "NETTE", "MEDIANE", "DISPERSION", "CONCENTRATION", "TRANSITION", "JEUNES", "ACHETEURS")
T0 = [t for _, t, _, _ in TOK]
tick = defaultdict(list)
for t, m, f in db.execute("SELECT ts, mint, features FROM ticks ORDER BY ts"):
    f = json.loads(f); b, s = f.get("buys_m5"), f.get("sells_m5")
    if b is not None and s is not None and b + s > 0: tick[m].append((t, b / (b + s)))
def meteo(t, me, w):
    w *= 60; r, jeunes, avant, ach = [], [], [], []
    for m, t0, _, f in TOK[bisect.bisect_left(T0, t - 86400):bisect.bisect_left(T0, t)]:
        if m == me: continue
        x = [q for q in tick[m] if t - w <= q[0] <= t]
        if x: ach.append(x[-1][1])
        if t0 > t - w: continue
        a, b = prix(m, t - w), prix(m, t)
        if a and b:
            r.append((b / a, M.impact_of(f)))
            if t - t0 < 21600: jeunes.append(b > a)
        if t0 <= t - 2 * w and a and (c := prix(m, t - 2 * w)): avant.append(a > c)
    out = dict.fromkeys(NOMS)
    if len(ach) >= 8: out["ACHETEURS"] = st.median(ach)
    if len(jeunes) >= 5: out["JEUNES"] = moy(jeunes)
    if len(r) < 8: return out
    x = [a for a, _ in r]; g = sorted((a - 1 for a in x if a > 1), reverse=True); q = st.quantiles(x, n=4)
    out.update(LARGEUR=moy([a > 1 for a in x]), NETTE=moy([M.net_pct(a, i) > 0 for a, i in r]), MEDIANE=st.median(x), DISPERSION=q[2] - q[0],
               CONCENTRATION=sum(g[:5]) / sum(g) if g else None)
    if len(avant) >= 8: out["TRANSITION"] = out["LARGEUR"] - moy(avant)
    return out
def rangs(x):
    s = sorted(x); return [(bisect.bisect_left(s, a) + bisect.bisect_right(s, a)) / 2 for a in x]
def cor(a, b):
    try: return st.correlation(rangs(a), rangs(b))
    except st.StatisticsError: return 0.0
if __name__ == "__main__":
    L = [(m, t, n, f) for m, t, p, f in TOK if (n := net_regles(m, t, p, f)) is not None]
    k = int(.6 * len(L)); print("fenêtre : H16, jetons jugés", len(L), "| CHOIX jusqu'au", JOUR(L[k][1]), "| net moyen CHOIX", round(moy([x[2] for x in L[:k]]), 1), "EXAMEN", round(moy([x[2] for x in L[k:]]), 1))
    X = {}
    for w in W:
        v = [meteo(t, m, w) for m, t, *_ in L]
        for n in NOMS: X[n, w] = [z[n] for z in v]
    net = [x[2] for x in L]
    def table(lo, hi, y):
        out = {}
        for c, v in X.items():
            i = [j for j in range(lo, hi) if v[j] is not None]
            if len(i) >= 60: out[c] = (cor([v[j] for j in i], [y[j] for j in i]), len(i))
        return out
    vrai = table(0, k, net); ex = table(k, len(L), net)
    r = random.Random(16); pires = []
    for _ in range(400):
        d = r.randrange(20, k - 20); y = net[:k]; y = y[d:] + y[:d]
        pires.append(max(abs(a) for a, _ in table(0, k, y).values()))
    P = lambda a: moy([x >= abs(a) for x in pires])
    print("mesure, fenêtre : lien au CHOIX (n) | à l'EXAMEN (n)")
    for n in NOMS: print(f"  {n:13}", " ; ".join(f"{w}min {vrai[n,w][0]:+.2f} ({vrai[n,w][1]}) | {ex.get((n,w),(float('nan'),0))[0]:+.2f} ({ex.get((n,w),(0,0))[1]})" if (n, w) in vrai else f"{w}min trop peu" for w in W))
    c = max(vrai, key=lambda z: abs(vrai[z][0])); rho = vrai[c][0]; sg = 1 if rho > 0 else -1
    print("retenu", c, "lien", round(rho, 3), "| P corrigé des essais", round(P(rho), 3), "| hasard seul, 95e centile", round(sorted(pires)[380], 3))
    i = [j for j in range(k, len(L)) if X[c][j] is not None]; a, y = [X[c][j] for j in i], [net[j] for j in i]
    obs = sg * cor(a, y); h = [sg * cor(a, y[d:] + y[:d]) for d in range(10, len(y) - 10)]
    print("EXAMEN lien dans le même sens", round(obs, 3), "P", round(moy([x >= obs for x in h]), 3))
    s = sorted(sg * X[c][j] for j in range(k) if X[c][j] is not None); hi = s[2 * len(s) // 3]; lo = s[len(s) // 3]
    for lab, ok in (("tiers favorable", lambda z: z >= hi), ("tiers défavorable", lambda z: z <= lo)):
        n = [y[q] for q in range(len(y)) if ok(sg * a[q])]
        print("  ", lab, "n", len(n), "net moyen", round(moy(n), 1), "sans 5 meilleurs", round(moy(sorted(n)[:-5]), 1))
    print("stabilité : même sens au CHOIX et à l'EXAMEN pour", sum(vrai[z][0] * ex[z][0] > 0 for z in vrai if z in ex), "essais sur", len([z for z in vrai if z in ex]))
