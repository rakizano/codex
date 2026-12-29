# Essai réel du module Base/BNB sur des paires d'environ 30 à 90 min (lecture seule, base en mémoire).
import asyncio, collections, sys, time
sys.path.insert(0, "src")
import httpx
import autres
from fetchers import DexScreener
from fetchers.base import ApiClient, TokenBucket
async def main():
    c = httpx.AsyncClient(timeout=15)
    g = ApiClient("https://api.geckoterminal.com/api/v2", TokenBucket(6, 60, burst=2), c)
    a = autres.AutresChaines(":memory:", DexScreener(c), g, c, 30.0, 90.0); print("fenêtre")
    raw = []; get = a.goplus.get
    async def spy(p, **k):
        d = await get(p, **k); r = ((d or {}).get("result") or {}).get(k["contract_addresses"]) or {}
        raw.append((k["contract_addresses"][:8], [(x["address"][:8], x["percent"][:5], x.get("is_contract"), x.get("is_locked"), x.get("tag")) for x in (r.get("holders") or [])[:4]], [(x["address"][:8], x["percent"][:5], x.get("is_locked")) for x in (r.get("lp_holders") or [])[:2]], r.get("lp_total_supply"), {k: v for k, v in r.items() if k in ("is_open_source", "is_honeypot", "is_mintable", "is_proxy", "transfer_pausable", "is_blacklisted", "slippage_modifiable", "hidden_owner", "can_take_back_ownership", "buy_tax", "sell_tax", "holder_count") and v != "0"})); return d
    a.goplus.get = spy
    pg = a._pairs
    async def pspy(ch, toks):
        d = await pg(ch, toks)
        for t, ps in (d or {}).items():
            b = max(ps, key=lambda p: (p.get("liquidity") or {}).get("usd") or 0, default=None)
            if b and b.get("txns", {}).get("h1", {}).get("sells", 0) >= 5: info[t[:8]] = (ch, b["baseToken"]["symbol"][:12], b["dexId"], b.get("labels"), round((b.get("liquidity") or {}).get("usd") or 0), b["txns"]["h1"], round((time.time() - min([p["pairCreatedAt"] for p in ps if p.get("pairCreatedAt")] or [0]) / 1000) / 60))
        return d
    info = {}; a._pairs = pspy
    await a.discover(); print("découverte", a.db.execute("SELECT chain, COUNT(*) FROM autres GROUP BY 1").fetchall())
    for page in (6, 8, 10):
        for ch in autres.CHAINS:
            for q in ("1h", "24h") if page == 6 else ():
                for p in ((await g.get(f"/networks/{ch}/trending_pools", page=1, duration=q)) or {}).get("data") or []: a.add(ch, p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1], 0)
            for p in ((await g.get(f"/networks/{ch}/new_pools", page=page)) or {}).get("data") or []:
                a.add(ch, p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1], 0)
    print("ajoutés", a.db.execute("SELECT chain, COUNT(*) FROM autres GROUP BY 1").fetchall()); hget = a.honeypot.get
    async def hspy(p, **k):
        d = await hget(p, **k); raw.append(("   honeypot", k["address"][:8], (d or {}).get("summary"), (d or {}).get("simulationSuccess"), (d or {}).get("simulationResult"), ((d or {}).get("pair") or {}).get("pair", {}).get("type"))); return d
    a.honeypot.get = hspy
    end = time.time() + 330
    while time.time() < end and a.db.execute("SELECT COUNT(*) FROM autres WHERE status='WAIT' AND next_at<=?", (time.time(),)).fetchone()[0]: await a.examine()
    await a.follow()
    for r in a.db.execute("SELECT chain, status, note, tries, COUNT(*) FROM autres GROUP BY 1,2,3,4 ORDER BY 1,2,5 DESC"): print(r)
    for r in a.db.execute("SELECT chain, substr(token,1,8), status, note, p0, tax, lp_known, length(pair) FROM autres WHERE note NOT IN ('liquidité insuffisante','pas de vrais échanges','jeton ancien') AND (status!='WAIT' OR tries>0)"): print(r)
    print("prix", a.db.execute("SELECT chain, substr(token,1,8), price, liq FROM autres_prix").fetchall())
    for r in raw: print(*r, info.get(r[0]) or '')
    print({k: v for k, v in a.report()["chains"][0].items()})
asyncio.run(main())
