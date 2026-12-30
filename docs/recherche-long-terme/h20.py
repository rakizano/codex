from commun16 import *
import re, unicodedata, urllib.parse, urllib.request, urllib.error, datetime as dt
from concurrent.futures import ThreadPoolExecutor
def get(u, k=3):
    for i in range(k):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; research)"}), timeout=20) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return None
        except Exception: pass
        time.sleep(4 * (i + 1))
def norm(s): return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()))
def nom(m):
    d = get(f"https://api.rugcheck.xyz/v1/tokens/{m}/report"); time.sleep(.35)
    return norm(((d or {}).get("tokenMeta") or {}).get("name"))
CRYPTO = re.compile(r"solana|pump\.?fun|memecoin|meme coin|crypto|token|airdrop|dexscreener|raydium|\bca:|\$[a-z]{2,}|[1-9A-HJ-NP-Za-km-z]{40,44}|\bcoin\b|\bsol\b", re.I)
iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def rythme(n, a, b):
    """(auteurs distincts, auteurs par heure) entre a et b ; None si illisible."""
    d = get("https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?" + urllib.parse.urlencode({"q": f'"{n}"', "since": iso(a), "until": iso(b), "limit": 100, "sort": "latest"})); time.sleep(.2)
    if not isinstance((d or {}).get("posts"), list): return None
    P = d["posts"]; A = set(); vieux = b
    for p in P:
        x = (p.get("record") or {}).get("text") or ""
        try: t = dt.datetime.fromisoformat(p["indexedAt"].replace("Z", "+00:00")).timestamp()
        except Exception: continue
        vieux = min(vieux, t)
        if a <= t < b and f" {n} " in f" {norm(x)} " and not CRYPTO.search(x): A.add(p["author"]["did"])
    h = (b - (vieux if len(P) >= 95 else a)) / 3600
    return len(A), len(A) / max(h, 1 / 60)
def etat(n, t):
    x, y = rythme(n, t - 21600, t), rythme(n, t - 54 * 3600, t - 21600)
    if x is None or y is None: return None
    return x[0], x[1], y[1], x[0] >= 5 and x[1] >= 3 * max(y[1], 1 / 48)
if __name__ == "__main__":
    print("fenêtre : H20, jetons sains", len(TOK), flush=True)
    with ThreadPoolExecutor(2) as ex: N = dict(zip([m for m, *_ in TOK], ex.map(nom, [m for m, *_ in TOK])))
    bons = [(m, t, p, f) for m, t, p, f in TOK if len(N[m].replace(" ", "")) >= 4]
    print("noms lus", sum(bool(v) for v in N.values()), "| utilisables", len(bons), flush=True)
    with ThreadPoolExecutor(4) as ex:
        V = list(ex.map(lambda z: etat(N[z[0]], z[1]), bons)); W = list(ex.map(lambda z: etat(N[z[0]], z[1] - 7 * 86400), bons))
    print("illisibles", sum(v is None for v in V), sum(v is None for v in W), flush=True)
    c = [(v, w) for v, w in zip(V, W) if v and w]
    a, b = sum(v[3] for v, _ in c), sum(w[3] for _, w in c); s1, s2 = sum(v[3] and not w[3] for v, w in c), sum(w[3] and not v[3] for v, w in c)
    print(f"(a) émergents à la vraie date {a} sur {len(c)}, 7 jours plus tôt {b} | seulement vrai {s1}, seulement témoin {s2} | noms sans aucun auteur sur 6 h {sum(v[0] == 0 for v, _ in c)}")
    G = {True: [], False: []}; ex_ = []
    for (m, t, p, f), v in zip(bons, V):
        if v and (n := net_regles(m, t, p, f)) is not None:
            x2 = max((r[1] for r in M.readings(None, m, t, t + 86400) if r[1]), default=0) >= 2 * p
            G[v[3]].append((t, n, x2)); ex_.append((N[m], v, n)) if v[3] else None
    for k, lab in ((True, "émergents"), (False, "autres")):
        g = G[k]; x = [z[1] for z in g]
        if x: print(f"(b) {lab:10} n {len(x)} | net {moy(x):+.1f}% | médiane {st.median(x):+.1f}% | doublent {100*moy([z[2] for z in g]):.0f}% | sans 5 meilleurs {moy(sorted(x)[:-5]) if len(x) > 5 else float('nan'):+.1f}% | P(<=0) {p_jour([z[:2] for z in g]):.3f}")
    J = defaultdict(lambda: ([], []))
    for k in G:
        for t, n, _ in G[k]: J[int(t // 86400)][0 if k else 1].append(n)
    r, g, k = random.Random(20), list(J.values()), 0
    for _ in range(10000):
        s = r.choices(g, k=len(g)); u = [n for q in s for n in q[0]]; v = [n for q in s for n in q[1]]; k += not u or moy(u) <= moy(v)
    print("    écart P(<=0)", k / 10000, "| exemples (nom, auteurs 6 h, net) :", [(n, v[0], round(x)) for n, v, x in ex_[:25]])
