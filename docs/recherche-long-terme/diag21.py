from commun16 import *
import urllib.request
from strategy.exit import ExitContext, decide, stop_pct_for, trail_pct_for
from strategy.backtest import TokenPath
DEB = time.time()
def get(u, k=2):
    for i in range(k):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "memecoin-audit/0.1", "Accept": "application/json"}), timeout=20) as r: return json.load(r)
        except Exception: time.sleep(5)
print("fenêtre : diagnostic 21", flush=True)
v = [r for r in db.execute("SELECT exit_slippage_pct, exit_reason, pnl_pct, id FROM positions WHERE status='CLOSED' AND exit_slippage_pct IS NOT NULL")]
x = sorted(r[0] for r in v)
print("(a) devis de vente sous le prix affiché, en % : n", len(x), "| quartiles", [round(a, 1) for a in st.quantiles(x, n=4)], "| pire", round(x[-1], 1), "| ventes 20 et 31 :", [(r[3], round(r[0], 1)) for r in v if r[3] in (20, 31)])
def vente(P, f, retard):
    """P = [(ts, prix, liq)] ; décision au prix du moment, vente au 1er prix au moins `retard` s plus tard. None si non terminé."""
    t0, p0 = P[0][0], P[0][1]; path = TokenPath("", t0, p0, 0, f, []); vol = path.volatility; stop, trail = stop_pct_for(RULES, vol), trail_pct_for(RULES, vol)
    s = M.COST.slip(path.impact_pct) / 100; fee, tip = .01, M.COST.tip_sol / .05
    q = (1 - fee - tip) / (p0 * (1 + s)); net = lambda p, part: max(0., part * q * p * (1 - s) * (1 - fee) - tip)
    reste, base, recu, tp1, pic, att = 1., 1., 0., False, 0., None
    for i, (t, p, l) in enumerate(P[1:], 1):
        vide = l is not None and l < 1000
        if vide: p = p0 * 1e-9
        if att:
            if t < att[0] and not vide: continue
            recu += net(p, reste * att[1])
            if att[1] >= 1: return (recu - 1) * 100
            base *= 1 - att[1]; reste *= 1 - att[1]; tp1 = True; att = None
            if vide: return (recu - 1) * 100
            continue
        if vide: return (recu - 1) * 100
        g = (net(p, reste) / base - 1) * 100; pic = max(pic, g); d = decide(RULES, ExitContext(g, pic, (t - t0) / 60, tp1, stop, trail))
        if d:
            fr = d.fraction if d.action == "SELL_PARTIAL" else 1.
            if retard: att = (t + retard, fr); continue
            recu += net(p, reste * fr)
            if fr >= 1: return (recu - 1) * 100
            base *= 1 - fr; reste *= 1 - fr; tp1 = True
F = {m: f for m, _, _, f in TOK}; pts = defaultdict(list)
for m, t, p in db.execute("SELECT mint, ts, price FROM vigie_points ORDER BY ts"): pts[m].append((t, p, None))
def table(nom, L, rs):
    R = [[vente(P, f, r) for r in rs] for P, f in L]; R = [r for r in R if None not in r]
    if not R: print(nom, "aucun jeton"); return
    print(nom, "| jetons", len(R), "|", " ; ".join(f"{r:g} s : {moy(c):+.1f}% (sans 5 meilleurs {moy(sorted(c)[:-5]):+.1f}%)" if len(c) > 5 else f"{r:g} s : {moy(c):+.1f}%" for r, c in zip(rs, zip(*R))))
    d = sorted(b - a for a, b in ((r[0], r[-1]) for r in R)); print("     effet du plus long retard, par jeton : médiane", round(st.median(d), 1), "| pires", [round(a) for a in d[:5]], "| meilleurs", [round(a) for a in d[-5:]])
table("(b) relevés de 5 s", [(P, F.get(m, {})) for m, P in pts.items() if len(P) > 30], (0, 5, 15, 30, 60))
un = []
for m, t, p, f in TOK:
    if not p: continue
    P, last = [(t, p, None)], t
    for r in M.readings(None, m, t + .001, t + 30 * 3600):
        if r[0] - last > 600: break
        last = r[0]
        if r[1]: P.append(r)
    if len(P) > 5: un.append((P, f))
table("(b) relevés d'une minute", un, (0, 1))
sys.stdout.flush()
A = defaultdict(list)
for t, m, w in db.execute("SELECT ts, mint, verdict FROM audits ORDER BY ts"): A[m].append((t, w))
C = sorted(m for m, a in A.items() if all(w == "COPYTOP_REJECT" for _, w in a)); rr = random.Random(21); E = rr.sample(C, min(900, len(C))); pool = {}
for i in range(0, len(E), 30):
    for q in get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(E[i:i + 30])) or []:
        m = (q.get("baseToken") or {}).get("address")
        if q.get("dexId") != "pumpfun" and q.get("pairCreatedAt") and m in A and (m not in pool or q["pairCreatedAt"] / 1000 < pool[m][0]): pool[m] = (q["pairCreatedAt"] / 1000, q["pairAddress"])
    time.sleep(.3)
ok = [(m, max(A[m][0][0], c + 1800), pa) for m, (c, pa) in pool.items() if c + 1800 - A[m][0][0] < 86400]; ok = [z for z in ok if END - z[1] > 15 * 3600]
print("(c) vus seulement par copy.top", len(C), "| tirés", len(E), "| encore un vrai pool", len(pool), "| achetables dans les 24 h", len(ok), flush=True)
rr.shuffle(ok); out, ko = [], 0
for m, t, pa in ok[:100]:
    if time.time() - DEB > 1300: break
    g = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pa}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&before_timestamp={int(t + 54000)}", 1); time.sleep(7)
    c = sorted((((g or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []); av = [q for q in c if q[0] + 60 <= t]
    if not av: ko += 1; continue
    p0 = last = av[-1][4]; k, sn = len(av), []
    for u in range(int(t), int(t + 54000), 60):
        while k < len(c) and c[k][0] + 60 <= u: last = c[k][4]; k += 1
        sn.append((float(u), last, None))
    SNAP[m] = sn; TS[m] = [z[0] for z in sn]; q = M.replay(None, m, t, p0, {}, RULES, t + 54000)
    if q: out.append((t, q[0], max(z[1] for z in sn) >= 2 * p0))
    else: ko += 1
y = [z[1] for z in out]
print(f"    lisibles {len(y)}, illisibles {ko}" + (f" | net {moy(y):+.1f}% | médiane {st.median(y):+.1f}% | gagnants {100*moy([z>0 for z in y]):.0f}% | doublent en 15 h {100*moy([z[2] for z in out]):.0f}% | sans 5 meilleurs {moy(sorted(y)[:-5]):+.1f}% | P(<=0) {p_jour([z[:2] for z in out]):.3f}" if len(y) > 5 else ""))
