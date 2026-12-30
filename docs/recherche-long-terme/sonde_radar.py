"""Sonde technique des sources du radar social, sans clé. Aucun résultat de prix n'est lu."""
import asyncio, json, time, urllib.request
import websockets
print("fenêtre : sonde des sources sociales", flush=True)
U = "wss://{}/subscribe?wantedCollections=app.bsky.feed.post"
async def lire(hote, retour_h, duree=25):
    u = U.format(hote) + (f"&cursor={int((time.time() - retour_h * 3600) * 1e6)}" if retour_h else ""); n = o = cree = 0; premier = der = None; lang = {}
    try:
        async with websockets.connect(u, max_size=2**22, open_timeout=15) as ws:
            d = time.time()
            while time.time() - d < duree:
                m = await asyncio.wait_for(ws.recv(), 15); n += 1; o += len(m); j = json.loads(m); der = j["time_us"] / 1e6; premier = premier or der
                c = j.get("commit") or {}
                if c.get("operation") == "create":
                    cree += 1; r = c.get("record") or {}
                    for l in (r.get("langs") or ["?"])[:1]: lang[l] = lang.get(l, 0) + 1
        print(f"  {hote} retour demandé {retour_h} h | obtenu {(d - premier) / 3600:.2f} h | {n / duree:.0f} messages/s | {o / n:.0f} octets | {(der - premier) / duree:.1f} s relues par seconde | en {100 * lang.get('en', 0) / max(1, cree):.0f}%", flush=True)
    except Exception as e: print("  ", hote, retour_h, "échec", type(e).__name__, str(e)[:150], flush=True)
async def tout():
    for h in ("jetstream2.us-east.bsky.network", "jetstream1.us-west.bsky.network"):
        for r in (0, 6, 24, 48, 72, 168): await lire(h, r)
asyncio.run(tout())
def web(nom, u, f):
    try:
        t = time.time()
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "memecoin-audit/0.1"}), timeout=30) as r: b = r.read()
        print(f"  {nom} : {len(b)} octets en {time.time() - t:.1f} s |", f(b), flush=True)
    except Exception as e: print("  ", nom, "échec", type(e).__name__, getattr(e, "code", ""), str(e)[:120], flush=True)
web("GDELT fichiers 15 min", "http://data.gdeltproject.org/gdeltv2/lastupdate.txt", lambda b: b.decode()[:160].replace("\n", " ; "))
time.sleep(6)
web("GDELT recherche", "https://api.gdeltproject.org/api/v2/doc/doc?query=viral%20meme&mode=artlist&maxrecords=5&format=json&timespan=1d", lambda b: b[:160])
for h in ("mastodon.social", "mstdn.social"):
    web("Mastodon " + h, f"https://{h}/api/v1/trends/tags?limit=20", lambda b: [x["name"] for x in json.loads(b)][:20])
web("Google Trends flux", "https://trends.google.com/trending/rss?geo=US", lambda b: b.count(b"<item>"))
web("Wikipedia pages vues", "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/2026/12/28", lambda b: len(json.loads(b)["items"][0]["articles"]))
web("Pump.fun derniers jetons", "https://frontend-api-v3.pump.fun/coins?offset=0&limit=5&sort=created_timestamp&order=DESC&includeNsfw=false", lambda b: [(x.get("name"), x.get("symbol"), x.get("created_timestamp")) for x in json.loads(b)][:3])
