import importlib,numpy as np,pickle,sys
from sklearn.ensemble import HistGradientBoostingRegressor as M
import ml,ml8
def X(m,k=15):
    L,S=m.last,m.S;P0=85/206.9e6;l=np.log(np.maximum(L,1e-12))
    return np.nan_to_num(np.stack([np.log1p(S["sol"][:,k-5:k].sum(1)),np.log1p(S["sol"][:,:k].sum(1)),l[:,k-1]-l[:,k-6],l[:,k-1]-l[:,k-11],l[:,k-1]-np.log(P0)],1),nan=-99)
mk=lambda:M(max_iter=300,learning_rate=.04,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=5,random_state=0)
D={"août":ml8,"sept-oct":ml}
F={k:(X(m),m.outcome(15,1.,30,.0225),m.outcome(15,1.,30,.04),m.g.t0.to_numpy()//86400) for k,m in D.items()}
for a,b in(("sept-oct","août"),("août","sept-oct")):
    x,y,_,_=F[a];ok=np.isfinite(y);mo=mk().fit(x[ok],np.clip(y[ok],-100,200));c=np.quantile(mo.predict(x[ok]),.95)
    x,y,ys,d=F[b];ok=np.isfinite(y);p=mo.predict(x)
    for nm,q in(("5 % (seuil appris)",ok&(p>=c)),("5 % du mois",ok&(p>=np.quantile(p[ok],.95))),("20 % du mois",ok&(p>=np.quantile(p[ok],.8)))):
        v=y[q];G=[v[d[q]==z] for z in np.unique(d[q])];r=np.random.default_rng(0);bo=np.array([np.concatenate([G[j] for j in r.integers(0,len(G),len(G))]).mean() for _ in range(3000)])
        print(f"appris {a} -> {b} {nm}: n={len(v)} moy {v.mean():+.1f} IC95 {np.percentile(bo,2.5):+.1f}..{np.percentile(bo,97.5):+.1f} stress {ys[q].mean():+.1f} sans 5 meilleurs {np.sort(v)[:-5].mean():+.1f} | tout {y[ok].mean():+.1f}")
