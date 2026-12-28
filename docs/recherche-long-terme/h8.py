import json,numpy as np,ml,ml8,datetime as dt
R=[json.loads(l) for l in open("smug/calls.jsonl")];t=np.array([r["t"] for r in R]);pk=np.array([r["peak"] for r in R],float);mc=np.array([r["mc"] for r in R],float)
print("alertes",len(R),dt.datetime.fromtimestamp(t.min(),dt.UTC).date(),dt.datetime.fromtimestamp(t.max(),dt.UTC).date(),"capitalisation médiane %.0f $"%np.median(mc))
for K in(1.5,2,3,5,10):
    p=(pk>=K).mean();print(f"vente à x{K}: atteint {p:.0%} | gain moyen si perdants à 0 : {100*(K*p*.955-1):+.0f}% ; perdants à -50 % : {100*((K*p+.5*(1-p))*.955-1):+.0f}%")
C={}
for r in R:C.setdefault(r["mint"],r["t"])
for H_ in(30,120):
  for c in(.0225,.04):
    out=[];day=[]
    for m in(ml8,ml):
        G=m.g;vw,last=m.vw,m.last
        for i,(mint,t0) in enumerate(zip(G.mint,G.t0)):
            if mint not in C:continue
            k=int((C[mint]-t0)//60)+1
            if k<1 or k+H_+2>=240 or not np.isfinite(vw[i,k]):continue
            e=vw[i,k];g=None
            for q in range(k+1,k+H_):
                x=last[i,q]/e-1
                if x>=1 or x<=-.25:g=vw[i,q+1]/e;break
            out.append(((g if g else vw[i,k+H_]/e)*(1-c)**2-1)*100);day.append(C[mint]//86400)
    y=np.array(out);d=np.array(day)
    if len(y)<10:print("achats exploitables",len(y));continue
    Gp=[y[d==z] for z in np.unique(d)];q=np.random.default_rng(0);b=np.array([np.concatenate([Gp[j] for j in q.integers(0,len(Gp),len(Gp))]).mean() for _ in range(3000)])
    print(f"achat réel après alerte, {H_} min, frais {c}: n={len(y)} moy {y.mean():+.1f} IC95 {np.percentile(b,2.5):+.1f}..{np.percentile(b,97.5):+.1f} gagnants {(y>0).mean():.0%}")
