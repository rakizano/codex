from commun16 import *
import urllib.request
DEBUT = time.time()
def get(u, essais=3):
    for k in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "memecoin-audit/0.1", "Accept": "application/json"}), timeout=20) as r: return json.load(r)
        except Exception as e:
            err = e; time.sleep(8 * (k + 1))
    print("  lecture impossible", type(err).__name__, getattr(err, "code", "")); return None
L = [(t, n) for m, t, p, f in TOK if (n := net_regles(m, t, p, f)) is not None]
print("fenêtre : diagnostic 18, jetons", len(L))
# (a) ressemblance selon l'écart de temps
rk = [x for x in (lambda s: [(bisect.bisect_left(s, a) + bisect.bisect_right(s, a)) / 2 for a in [n for _, n in L]])(sorted(n for _, n in L))]
mu, sd = moy(rk), st.pstdev(rk); z = [(a - mu) / sd for a in rk]; n = len(z)
def paires(z, a, b): 
    s = c = 0
    for i in range(n):
        for j in range(i + 1, n):
            d = L[j][0] - L[i][0]
            if d >= b: break
            if d >= a: s += z[i] * z[j]; c += 1
    return s / c if c else float("nan"), c
r = random.Random(18)
for a, b, nom in ((0, 900, "< 15 min"), (900, 3600, "15-60 min"), (3600, 14400, "1-4 h"), (14400, 86400, "4-24 h")):
    v, c = paires(z, a, b); h = []
    for _ in range(200): y = z[:]; r.shuffle(y); h.append(paires(y, a, b)[0])
    print(f"  ressemblance des résultats, écart {nom:9} : {v:+.3f} ({c} paires), P {moy([x >= v for x in h]):.3f}")
# (b) réel fictif contre rejoué
F = {m: f for m, _, _, f in TOK}; E = []
for m, t, p, pnl, why, src in db.execute("SELECT mint, opened_at, entry_price_usd, pnl_pct, exit_reason, source FROM positions WHERE status='CLOSED'"):
    if p and (q := M.replay(None, m, t, p, F.get(m, {}), RULES, min(END, t + 30 * 3600))): E.append((pnl, q[0], why, q[2], src))
d = [a - b for a, b, *_ in E]
print("ventes comparées", len(E), "| bot", round(moy([e[0] for e in E]), 1), "% | rejoué", round(moy([e[1] for e in E]), 1), "% | écart moyen", round(moy(d), 1), "médian", round(st.median(d), 1), "| corrélation", round(st.correlation([e[0] for e in E], [e[1] for e in E]), 2))
print("  plus gros écarts :", [(round(a), round(b), w, x, s) for a, b, w, x, s in sorted(E, key=lambda e: -abs(e[0] - e[1]))[:7]])
print("  motifs réels", {w: sum(e[2] == w for e in E) for w in {e[2] for e in E}})
# (c) jetons vus avant leur vrai pool
A = defaultdict(list)
for t, m, v, f in db.execute("SELECT ts, mint, verdict, flags FROM audits ORDER BY ts"): A[m].append((t, v, f or ""))
FJ = lambda s: json.loads(s) if s.startswith("[") else [x for x in s.split(",") if x]
att = {m: a for m, a in A.items() if (f := FJ(a[0][2])) and a[0][1] == "REJECT" and all(x.startswith("UNKNOWN_") for x in f)}
ms = list(att); P = defaultdict(list); lus = 0
for i in range(0, len(ms), 30):
    g = get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(ms[i:i + 30])); time.sleep(.3)
    if isinstance(g, list):
        lus += len(ms[i:i + 30])
        for q in g: P[(q.get("baseToken") or {}).get("address")].append(q)
pool = {}
for m in ms:
    v = [q for q in P.get(m, []) if q.get("dexId") != "pumpfun" and q.get("pairCreatedAt")]
    if v: q = min(v, key=lambda q: q["pairCreatedAt"]); pool[m] = (q["pairCreatedAt"] / 1000, q["pairAddress"], float((q.get("liquidity") or {}).get("usd") or 0), q["dexId"])
MIN = {m for m, *_ in TOK}
apres = {m: c for m, c in pool.items() if c[0] > att[m][0][0]}
print("rejetés seulement faute de données", len(ms), "| lus sur DexScreener", lus, "| encore une paire quelconque", sum(m in P for m in ms), "| ont un vrai pool", len(pool), "| pool créé APRES le 1er rejet", len(apres))
dl = sorted((c[0] - att[m][0][0]) / 60 for m, c in apres.items())
if len(dl) > 4: print("  délai rejet -> pool, minutes, quartiles", [round(x) for x in st.quantiles(dl, n=4)], "| dans les 10 min", sum(x <= 10 for x in dl), "| 10 min-6 h", sum(10 < x <= 360 for x in dl), "| après 6 h", sum(x > 360 for x in dl))
revu = {m for m, c in apres.items() if any(t > c[0] for t, *_ in att[m])}
print("  revus par le bot après création du pool", len(revu), "| jugés sains un jour", len(set(apres) & MIN), "| jamais revus", len(apres) - len(revu), "| jamais revus et >= 15 000 $ aujourd'hui", sum(apres[m][2] >= 15000 for m in set(apres) - revu))
deja = set(pool) - set(apres); print("  avaient déjà un pool au moment du rejet (donnée vraiment manquante)", len(deja), "| dont jugés sains un jour", len(deja & MIN))
cand = sorted(m for m in set(apres) - revu if END - apres[m][0] > 12 * 3600); random.Random(18).shuffle(cand); out, ko = [], 0
for m in cand[:90]:
    if time.time() - DEBUT > 1100: break
    c0, pa, liq, dx = apres[m]; t = c0 + 1800
    g = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pa}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&before_timestamp={int(t + 900 * 60)}", 1); time.sleep(6.5)
    c = sorted((((g or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or [])
    av = [x for x in c if x[0] + 60 <= t]
    if not av: ko += 1; continue
    p0, last, k, sn = av[-1][4], av[-1][4], len(av), []
    for u in range(int(t), int(t + 900 * 60), 60):
        while k < len(c) and c[k][0] + 60 <= u: last = c[k][4]; k += 1
        sn.append((float(u), last, None))
    SNAP[m] = sn; TS[m] = [x[0] for x in sn]; q = M.replay(None, m, t, p0, {}, RULES, t + 900 * 60)
    if q: out.append((t, q[0], max(x[1] for x in sn) >= 2 * p0, sn[120][1] / p0 - 1))
    else: ko += 1
if len(out) > 9:
    v = [x[1] for x in out]
    print(f"  achat 30 min après le pool, jamais revus : n {len(v)} (illisibles {ko}) | net {moy(v):+.1f}% | médiane {st.median(v):+.1f}% | gagnants {100*moy([x>0 for x in v]):.0f}% | x2 en 15 h {100*moy([x[2] for x in out]):.0f}% | brut à 2 h médian {100*st.median(x[3] for x in out):+.0f}% | sans 5 meilleurs {moy(sorted(v)[:-5]):+.1f}% | P(<=0) {p_jour([(x[0], x[1]) for x in out]):.3f}")
print("  pools essayés", len(out) + ko, "sur", len(cand))
if len(out) <= 9: print("  trop peu de pools lisibles", len(out), ko, "sur", len(cand))
