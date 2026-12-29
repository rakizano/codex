# Les contrôles deviennent-ils lisibles après quelques minutes ? (lecture seule)
import json, time, urllib.request, collections
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0 research"}), timeout=20); return r.status, json.load(r)
    except urllib.error.HTTPError as e: return e.code, e.read()[:120]
    except Exception as e: return type(e).__name__, None
print("fenêtre"); T = {}
for page in (8, 9, 10):
    for ch in ("base", "bsc"):
        s, d = get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/new_pools?page={page}")
        if s == 200:
            for p in d["data"]: T[p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]] = ch
        else: print(ch, page, s)
        time.sleep(11)
sel = []
for ch in ("base", "bsc"):
    m = [t for t in T if T[t] == ch]
    for i in range(0, len(m), 30):
        s, d = get(f"https://api.dexscreener.com/tokens/v1/{ch}/{','.join(m[i:i+30])}")
        best = {}
        for p in d or []:
            a = p["baseToken"]["address"].lower(); l = (p.get("liquidity") or {}).get("usd") or 0
            if a in m and l > best.get(a, (0,))[0]: best[a] = (l, p)
        for a, (l, p) in best.items():
            if l >= 15000 and time.time() - p["pairCreatedAt"] / 1000 < 7 * 86400: sel.append((ch, a, p))
print("candidats", len(sel))
sel = sel[:16]
for turn in range(3):
    print("PASSAGE", turn)
    for ch, a, p in sel:
        cid = 8453 if ch == "base" else 56
        s, d = get(f"https://api.gopluslabs.io/api/v1/token_security/{cid}?contract_addresses={a}")
        r = ((d or {}).get("result") or {}).get(a) or {} if isinstance(d, dict) else {}
        line = [ch, a[:8], p["baseToken"]["symbol"][:10], p["dexId"], p.get("labels"), "liq", round(p["liquidity"]["usd"]), "gp", s, d.get("code") if isinstance(d, dict) else d, len(r), "dét", r.get("holder_count"), len(r.get("holders") or []), "lp", len(r.get("lp_holders") or []), [(x["address"][:10], x["percent"][:5], x.get("tag"), x.get("is_locked")) for x in (r.get("holders") or [])[:3]]]
        if turn == 0:
            s, h = get(f"https://api.honeypot.is/v2/IsHoneypot?address={a}&chainID={cid}")
            line += ["| hp", s, h if isinstance(h, bytes) else ((h.get("summary") or {}).get("risk"), h.get("simulationSuccess"))]
            s, h = get(f"https://api.honeypot.is/v2/IsHoneypot?address={a}&chainID={cid}&pair={p['pairAddress']}")
            line += ["| hp pair", s, h if isinstance(h, bytes) else (h.get("summary") or {}).get("risk"), "| ventes 1 h", p["txns"]["h1"]]
            if ch == "base":
                s, b = get(f"https://base.blockscout.com/api/v2/tokens/{a}/holders"); line += ["| blockscout", s, len(b.get("items", [])) if isinstance(b, dict) else b]
        print(*line); time.sleep(4)
    if turn < 2: time.sleep(80)
