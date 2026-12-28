# Jetons Solana qui marchent en ce moment, comparés au journal du bot (lecture seule).
import collections, glob, json, sqlite3, time, urllib.request
B = "https://api.geckoterminal.com/api/v2/networks/solana"
def get(u):
    for k in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "research"}), timeout=20))["data"]
        except Exception as e: err = e; time.sleep(15)
    print("échec", u.split("solana")[1], type(err).__name__); return []
pools, now = {}, time.time()
for q in ("/trending_pools?duration=24h&", "/trending_pools?duration=6h&", "/pools?sort=h24_volume_usd_desc&", "/dexes/pumpswap/pools?sort=h24_volume_usd_desc&", "/dexes/pumpswap/pools?sort=h24_tx_count_desc&"):
    for page in range(1, 11):
        for p in get(f"{B}{q}page={page}"):
            a = p["attributes"]; m = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
            t = a.get("pool_created_at")
            if not t: continue
            t = time.mktime(time.strptime(t, "%Y-%m-%dT%H:%M:%SZ")); f, l = float(a.get("fdv_usd") or 0), float(a.get("reserve_in_usd") or 0)
            o = pools.get(m)
            pools[m] = (min(t, o[0]) if o else t, max(f, o[1]) if o else f, max(l, o[2]) if o else l, a["name"])
        time.sleep(2.5)
dbs = [f for f in glob.glob("data/**/*", recursive=True) if f.endswith((".db", ".sqlite", ".sqlite3"))]
con = {}
for f in dbs:
    c = sqlite3.connect(f"file:{f}?mode=ro", uri=True); con.update({t: c for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table'")})
print("fenêtre bases", len(dbs), "| audits :", con["audits"].execute("SELECT COUNT(*), COUNT(DISTINCT mint) FROM audits").fetchone(), "dernier il y a min", round((now - con["audits"].execute("SELECT MAX(ts) FROM audits").fetchone()[0]) / 60))
print("jetons lus", len(pools))
for days, fdv in ((14, 1e6), (14, 3e5)):
    W = {m: v for m, v in pools.items() if now - v[0] < days * 86400 and v[1] >= fdv and v[2] >= 30000}
    why, flags, ages = collections.Counter(), collections.Counter(), []
    for m, v in sorted(W.items(), key=lambda x: -x[1][1]):
        A = con["audits"].execute("SELECT ts, verdict, flags FROM audits WHERE mint=? ORDER BY ts", (m,)).fetchall()
        seen = con["observations"].execute("SELECT MIN(ts), price_usd FROM observations WHERE mint=?", (m,)).fetchone()[0]
        last = con["snapshots"].execute("SELECT price_usd FROM snapshots WHERE mint=? ORDER BY ts DESC LIMIT 1", (m,)).fetchone()
        k = "JAMAIS VU" if not A else "SAIN, écarté par la sélection" if seen else "REFUS SECURITE"
        why[k] += 1
        fl = sorted({x.split("(")[0].split("<")[0] for a in A for x in (a[2] or "").split(",") if x})
        if k != "JAMAIS VU": flags.update(fl); ages.append((A[0][0] - v[0]) / 3600)
        print(f"  {m[:6]} {v[3][:22]:22} cap {v[1]/1e6:6.1f} M liq {v[2]/1e3:5.0f} k âge {(now-v[0])/86400:4.1f} j | {k} | 1er regard à {(A[0][0]-v[0])/3600:.1f} h" if A else f"  {m[:6]} {v[3][:22]:22} cap {v[1]/1e6:6.1f} M liq {v[2]/1e3:5.0f} k âge {(now-v[0])/86400:4.1f} j | {k}", fl[:6] if A else "") if fdv == 1e6 else None
    print(f"BILAN capitalisation >= {fdv:.0f} $, moins de {days} j :", len(W), dict(why)); print("motifs", flags.most_common(14))
