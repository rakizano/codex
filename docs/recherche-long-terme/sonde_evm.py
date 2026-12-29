# Sources gratuites pour Base et BNB : répondent-elles depuis les serveurs du bot ? (lecture seule)
import json, time, urllib.request, collections
def get(u):
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0 research"}), timeout=20)
        return r.status, json.load(r), round(time.time() - t, 1)
    except Exception as e: return getattr(e, "code", type(e).__name__), None, round(time.time() - t, 1)
print("fenêtre")
for net, cid, ds in (("base", 8453, "base"), ("bsc", 56, "bsc")):
    mints = {}
    for q in (*(f"new_pools?page={i}" for i in range(1, 11)), "trending_pools?duration=1h&page=1"):
        s, d, t = get(f"https://api.geckoterminal.com/api/v2/networks/{net}/{q}")
        rows = (d or {}).get("data") or []
        for p in rows:
            a = p["attributes"]; mints[p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]] = (a["name"], a.get("pool_created_at"), float(a.get("reserve_in_usd") or 0), p["relationships"]["dex"]["data"]["id"])
        print(net, "gecko", q, s, t, "s", len(rows), "liq>=15k", sum(float(p["attributes"].get("reserve_in_usd") or 0) >= 15000 for p in rows), "créés de", min([p["attributes"].get("pool_created_at") or "" for p in rows], default=""), "à", max([p["attributes"].get("pool_created_at") or "" for p in rows], default="")); time.sleep(3)
    print(net, "dex", collections.Counter(v[3] for v in mints.values()).most_common(8))
    now = time.time(); old = lambda m: (now - time.mktime(time.strptime(mints[m][1], "%Y-%m-%dT%H:%M:%SZ"))) / 60
    top = [m for m in sorted(mints, key=lambda m: -mints[m][2]) if mints[m][2] >= 15000 and old(m) < 7 * 1440][:12]; print(net, "candidats", len(top), "âges min", [round(old(m)) for m in top])
    s, d, t = get(f"https://api.dexscreener.com/tokens/v1/{ds}/{','.join(top)}"); print(net, "dexscreener", s, t, len(d or []))
    for m in top:
        s, d, t = get(f"https://api.gopluslabs.io/api/v1/token_security/{cid}?contract_addresses={m}")
        r = next(iter(((d or {}).get("result") or {}).values()), {}) if d else {}
        print(net, mints[m][0][:22], round(mints[m][2]), "goplus", s, t, (d or {}).get("code"), {k: r.get(k) for k in ("is_open_source", "is_honeypot", "buy_tax", "sell_tax", "is_mintable", "is_proxy", "transfer_pausable", "is_blacklisted", "slippage_modifiable", "owner_address", "hidden_owner", "can_take_back_ownership", "cannot_sell_all", "holder_count", "creator_percent", "owner_percent")}, "lp", [(x.get("percent", "")[:5], x.get("is_locked"), x.get("tag")) for x in (r.get("lp_holders") or [])[:3]], "nft" if any(x.get("NFT_list") for x in (r.get("lp_holders") or [])) else "", "top", [(x.get("percent", "")[:5], x.get("is_contract"), x.get("tag"), x.get("is_locked")) for x in (r.get("holders") or [])[:4]])
        s, d, t = get(f"https://api.honeypot.is/v2/IsHoneypot?address={m}&chainID={cid}")
        d = d or {}; print("   honeypot", s, t, (d.get("summary") or {}).get("risk"), (d.get("honeypotResult") or {}).get("isHoneypot"), d.get("simulationResult"), (d.get("flags") or [])[:5], d.get("simulationError")); time.sleep(1.5)
