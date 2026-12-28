from load import load
import json,numpy as np
P=load();O=json.load(open("data/orders.json"))
def paid(m,t):
    o=O.get(m) or {};return any(x.get("type")=="tokenProfile" and (x.get("paymentTimestamp") or 9e15)/1000<=t for x in (o.get("orders") if isinstance(o,dict) else []) or [])
def trade(p,lo,hi,W=900):
    s=[(t,x,l) for t,x,l in p.snaps if x and x>0 and l and l>=5000]
    pk=0
    for i,(t,x,l) in enumerate(s):
        w=[y for y in s[max(0,i-40):i+1] if y[0]>=t-W];
        if pk and t-s[0][0]>=W and len(w)>=8 and all(lo<=y[1]/pk<=hi for y in w) and min(y[1] for y in w[1:])>=w[0][1]*.95 and i+1<len(s) and s[i+1][0]-t<=300:
            t0,e,_=s[i+1]
            for tt,y,_ in s[i+2:]:
                g=y/e
                if g>=1.5 or g<=.8 or tt-t0>=1800:return (min(g,1.5) if g>=1.5 else g,t,paid(p.mint,t))
            return None if s[-1][0]-t0<1800 else (s[-1][1]/e,t,paid(p.mint,t))
        pk=max(pk,x)
    return None
for nm,lo,hi in(("-80 à -93 %",.07,.2),("-50 à -80 %",.2,.5)):
    R=[r for r in(trade(p,lo,hi) for p in P) if r]
    for lab,Q in(("tous",R),("DEX payé avant",[r for r in R if r[2]])):
        if len(Q)<5:print(nm,lab,"n",len(Q));continue
        g=np.array([r[0] for r in Q]);d=np.array([r[1]//86400 for r in Q]);G=[g[d==z] for z in np.unique(d)];q=np.random.default_rng(0);b=np.array([np.concatenate([G[j] for j in q.integers(0,len(G),len(G))]).mean() for _ in range(3000)])*100-100
        print(f"{nm} {lab}: n={len(g)} gagnants {100*(g>1).mean():.0f}% sans frais {100*g.mean()-100:+.1f} (IC95 {np.percentile(b,2.5):+.1f}..{np.percentile(b,97.5):+.1f}) | frais 4,5 % {100*g.mean()*.955-100:+.1f} | frais mesurés 9 % {100*g.mean()*.91-100:+.1f}")
