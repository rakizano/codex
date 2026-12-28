from load import load
import json,re,numpy as np
P=load();S=set()
for l in open("mentions.txt"):
    if l.startswith("AVANT "):S|=set(json.loads(l.split(" ",2)[2]))
C={}
for l in open("smug/calls.jsonl"):
    r=json.loads(l);C[r["mint"]]=min(r["t"],C.get(r["mint"],9e18))
A={p.mint for p in P if C.get(p.mint,9e18)<p.t0}
def tr(p):
    s=[(t,x) for t,x,l in p.snaps if x and x>0 and t>p.t0]
    if len(s)<3:return None
    t0,e=s[0]
    for t,x in s[1:]:
        g=x/e
        if g>=2 or g<=.75 or t-t0>=10800:return min(g,2) if g>=2 else g
    return s[-1][1]/e
G={p.mint:tr(p) for p in P};q=np.random.default_rng(0)
for nm,f in(("mentionné (Bluesky/Farcaster/4chan)",lambda m:m[:8] in S),("signalé par le canal Telegram",lambda m:m in A),("l'un ou l'autre",lambda m:m[:8] in S or m in A)):
    a=np.array([g for m,g in G.items() if g and f(m)]);b=np.array([g for m,g in G.items() if g and not f(m)])
    if len(a)<3:print(nm,"n",len(a));continue
    d=np.array([q.choice(a,len(a)).mean()-q.choice(b,len(b)).mean() for _ in range(5000)])
    print(f"{nm}: n={len(a)} doublent {100*(a>=2).mean():.0f}% sans frais {100*a.mean()-100:+.1f} avec 4,5 % {100*a.mean()*.955-100:+.1f} avec 9 % {100*a.mean()*.91-100:+.1f} | autres n={len(b)} doublent {100*(b>=2).mean():.0f}% {100*b.mean()-100:+.1f} | écart IC95 {100*np.percentile(d,2.5):+.1f}..{100*np.percentile(d,97.5):+.1f} P(<=0) {(d<=0).mean():.3f}")
