from ml8 import *
import pickle
mo,c=pickle.load(open("h5.pkl","rb"));p=mo.predict(feats(15));t=g.t0.to_numpy();rng=np.random.default_rng(0);print("jetons d'août",n)
for nm,co in(("normal",.0225),("stress",.04)):
    y=outcome(15,1.,30,co);s=np.isfinite(y)&(p>=c);r=y[s];d=t[s]//86400;G=[r[d==z] for z in np.unique(d)]
    bo=np.array([np.concatenate([G[j] for j in rng.integers(0,len(G),len(G))]).mean() for _ in range(8000)])
    print(nm,"n",len(r),"moy %+.1f"%r.mean(),"IC95 %+.1f..%+.1f"%tuple(np.percentile(bo,[2.5,97.5])),"P(<=0) %.3f"%(bo<=0).mean(),"sans 5 meilleurs %+.1f"%np.sort(r)[:-5].mean(),"| tout acheter %+.1f"%np.nanmean(y))
