# H12 : deuxième chance (voir PROTOCOLE.md). Usage : python3 h12.py <paths.json.gz>
import gzip, itertools, json, random, statistics as st, sys
P = [p for p in json.load(gzip.open(sys.argv[1], "rt")) if p["snaps"] and p["snaps"][-1][0] > 23 * 3600]
P.sort(key=lambda p: p["t0"])

def signal(s, W, C):
    top, top_t = 1.0, 0
    for i, (t, x, l) in enumerate(s[:-1]):
        if t > 86400: return None
        if l is not None and l < 1000: return None
        if x > top:
            if t >= W * 60 and t - top_t >= C * 60 and l is not None and l >= 15000:
                n = s[i + 1]
                return i + 1 if n[0] - t <= 300 and n[2] is not None and n[2] >= 1000 else None
            top, top_t = x, t
    return None

def trade(s, b, mode, c):
    t0, p0 = s[b][0], s[b][1]; peak = 1.0; got = 0.0; left = 1.0
    hold = 7200 if mode == "A" else 43200
    net = lambda m: m * (1 - c) ** 2
    pend = None
    for t, x, l in s[b + 1:]:
        if l is not None and l < 1000: return (got - 1) * 100
        m = x / p0
        if pend == "all": return (got + left * net(m) - 1) * 100
        if pend == "half": got += .5 * net(m); left = .5; pend = None
        peak = max(peak, m)
        if (left == 1 and m <= .75) or t - t0 >= hold or (mode == "A" and m >= 2) or (mode in "BC" and m <= peak * .65): pend = "all"
        elif mode == "C" and left == 1 and m >= 2: pend = "half"
    return None            # position non terminée : exclue

def run(part, W, C, mode, c):
    out = []
    for p in part:
        b = signal(p["snaps"], W, C)
        r = trade(p["snaps"], b, mode, c) if b else None
        if r is not None: out.append((int((p["t0"] + p["snaps"][b][0]) // 86400), r))
    return out

def boot(v, n=10000):
    days = {}
    for d, r in v: days.setdefault(d, []).append(r)
    g = random.Random(1); D = list(days.values()); m = []
    for _ in range(n):
        x = [r for d in g.choices(D, k=len(D)) for r in d]; m.append(sum(x) / len(x))
    m.sort(); return sum(a <= 0 for a in m) / n, m[int(.025 * n)], m[int(.975 * n)]

def show(tag, v):
    r = sorted(x for _, x in v)
    if len(r) < 6: print(tag, "n", len(r)); return
    p, a, b = boot(v)
    print(f"{tag} n={len(r)} moyenne {st.mean(r):+.1f} % médiane {st.median(r):+.1f} gagnants {sum(x>0 for x in r)/len(r):.0%} IC95 {a:+.1f}..{b:+.1f} P(<=0) {p:.1%} sans 5 meilleurs {st.mean(r[:-5]):+.1f}")

cut = P[int(len(P) * .6)]["t0"]
tr = [p for p in P if p["t0"] < cut - 86400]; ex = [p for p in P if p["t0"] >= cut]
print("jetons : choix", len(tr), "examen", len(ex))
best = None
for W, C, mode in itertools.product((60, 120, 240), (30, 60), "ABC"):
    v = run(tr, W, C, mode, .0225)
    if v: print("choix", W, C, mode, "n", len(v), f"{st.mean(x for _, x in v):+.1f}")
    if len(v) >= 30 and (best is None or st.mean(x for _, x in v) > best[0]): best = (st.mean(x for _, x in v), W, C, mode)
print("RETENU", best); W, C, mode = best[1:]
show("EXAMEN 2,25 %", run(ex, W, C, mode, .0225)); show("EXAMEN stress", run(ex, W, C, mode, .0441)); show("EXAMEN sans frais", run(ex, W, C, mode, 0))
# annexe : achat de tous à l'audit
a = [(max(x for t, x, l in p["snaps"] if t <= 86400) >= 2, trade([[0, 1.0, 1e9]] + p["snaps"], 0, "A", .0225)) for p in P]
g = [r for k, r in a if k and r is not None]; l = [r for k, r in a if not k and r is not None]
need = -st.mean(l) / (st.mean(g) - st.mean(l))
print(f"annexe : achetés à l'audit, sortie A : jetons qui doublent dans les 24 h {st.mean(g):+.1f} % (n={len(g)}), autres {st.mean(l):+.1f} % (n={len(l)}) ; part de 'doubleurs' nécessaire {need:.0%}, part réelle {len(g)/(len(g)+len(l)):.0%}")
