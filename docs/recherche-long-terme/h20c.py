"""Relecture de 36 h de Bluesky : sujets émergents contre noms des jetons vus par le bot."""
import asyncio, websockets
from h20 import *
from collections import Counter
STOP = set("the a an and or of to in on for is it its this that with you your i my me we our he she they them his her at be are was were as by from not no but if so just have has had do does did will would can could all one out up what when who how why there their then than about into over more some any new now get got like im dont".split())
async def lire():
    heures, cpt, h0, n, vus = {}, Counter(), None, 0, Counter(); fin = time.time(); hote = "jetstream1.us-west.bsky.network"; cur = int((fin - 37 * 3600) * 1e6); essais = 0
    def clore():
        heures[h0] = {k: v for k, v in cpt.items() if v >= 3}; cpt.clear(); vus.clear()
    while essais < 8:
        try:
            async with websockets.connect(f"wss://{hote}/subscribe?wantedCollections=app.bsky.feed.post&cursor={cur}", max_size=2**22) as ws:
                while True:
                    j = json.loads(await asyncio.wait_for(ws.recv(), 20)); cur = j["time_us"]; h = int(cur / 1e6 // 3600)
                    if h0 is None: h0 = h
                    if h > h0: clore(); h0 = h
                    if cur / 1e6 > fin: return heures, n
                    c = j.get("commit") or {}; r = c.get("record") or {}
                    if c.get("operation") != "create" or "reply" in r or (r.get("langs") or [""])[0][:2] != "en": continue
                    vus[j["did"]] += 1
                    if vus[j["did"]] > 2: continue                # comptes très bavards : 2 messages par heure au plus
                    n += 1; w = norm((r.get("text") or "")[:400]).split()
                    cpt.update({a for a in w if len(a) >= 5 and a not in STOP} | {a + " " + b for a, b in zip(w, w[1:]) if a not in STOP and b not in STOP})
        except (websockets.ConnectionClosed, asyncio.TimeoutError, OSError): essais += 1; await asyncio.sleep(2)
    return heures, n
H, n = asyncio.run(lire()); hs = sorted(H)[1:]
print("fenêtre : H20c, heures relues", len(hs), "| messages", n, flush=True)
S = {}
for i, h in enumerate(hs):
    if i < 12: continue
    for k, v in H[h].items():
        if v >= 15 and k not in S and v >= 5 * max(1, moy([H[g].get(k, 0) for g in hs[i - 12:i]])): S[k] = (h + 1) * 3600
print("sujets émergents", len(S), "en", len(hs) - 12, "h | exemples au hasard", random.Random(20).sample(sorted(S), min(40, len(S))), flush=True)
A = dict(db.execute("SELECT mint, MIN(ts) t FROM audits GROUP BY mint HAVING t>=?", (hs[12] * 3600,)).fetchall())
with ThreadPoolExecutor(3) as ex: N = dict(zip(A, ex.map(nom, A)))
MIN = {m for m, *_ in TOK}; ap, av = [], []
for m, t in A.items():
    x = N[m]; c = [k for k in {x, *x.split(), *(" ".join(z) for z in zip(x.split(), x.split()[1:]))} if k in S]
    for k in c[:1]: (ap if t > S[k] else av).append((k, x, round((t - S[k]) / 60), m in MIN))
print("jetons vus par le bot sur la période", len(A), "| noms lus", sum(bool(v) for v in N.values()), "| nom entier émergent APRES", sum(a[0] == a[1] for a in ap), "AVANT", sum(a[0] == a[1] for a in av), "| un mot du nom APRES", len(ap), "AVANT", len(av))
print("  après, exemples (sujet, jeton, minutes, sain) :", ap[:25]); print("  avant :", av[:12])
