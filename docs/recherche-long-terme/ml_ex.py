from ml_choix import *
(b,mo)=pickle.load(open("ml_best.pkl","rb"));v,k,tp,hold,top,c=b;X=feats(k);p=mo.predict(X)
rng=np.random.default_rng(0)
for nm,co in(("normal",C),("stress",CS)):
    y=outcome(k,tp,hold,co);s=EX&np.isfinite(y)&(p>=c);r=y[s];d=(t[s]//86400);u=np.unique(d);G=[r[d==z] for z in u]
    bo=[np.concatenate([G[j] for j in rng.integers(0,len(G),len(G))]).mean() for _ in range(4000)]
    print(nm,"n",len(r),"moy %+.1f"%r.mean(),"IC95 %+.1f..%+.1f"%tuple(np.percentile(bo,[2.5,97.5])),"gagnants %.0f%%"%(100*(r>0).mean()),"sans 5 meilleurs %+.1f"%np.sort(r)[:-5].mean(),"| tout acheter %+.1f"%np.nanmean(y[EX]))
    print("  par jour",[f"{z.mean():+.0f}({len(z)})" for z in G])
