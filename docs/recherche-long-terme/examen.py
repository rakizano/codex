from bt import *
S=strategies();a,b=S["BTCETH/DONCH"],S["MEMES/XS"]
rng=np.random.default_rng(1);A,B=P["EXAMEN"]
def boot(x,n=4000,L=20):
    k=len(x)//L+1;i=(rng.integers(0,len(x)-L,(n,k))[...,None]+np.arange(L)).reshape(n,-1)[:,:len(x)]
    y=x[i];g=np.exp(np.log1p(y).sum(1)*365/len(x))-1;return np.percentile(g,[2.5,50,97.5]),(g>0).mean()
for k,w in {"garder BTC":hold(btc),"garder DOGE":hold(base.index("DOGE")),"PRINCIPALE":a,"MEMES/XS":b,"MELANGE":(a+b)/2}.items():
    r,_=run(w);s=run(w,2.0)[0];x=r[A:B]
    mo={}
    for i in range(A,B):mo.setdefault((dates[i].year,dates[i].month),[]).append(r[i])
    m={k2:np.prod(1+np.array(v))-1 for k2,v in mo.items()};best=max(m.values());sans=np.prod(1+x)/(1+best)
    q,p=boot(x)
    print(f"{k:12s} {f(st(r,A,B))} | coûts x2 {f(st(s,A,B))} | sans meilleur mois x{sans:.2f} | IC95 {100*q[0]:+.0f}..{100*q[2]:+.0f}% P(>0) {p:.2f} | mois + {sum(v>0 for v in m.values())}/{len(m)}")
    print("     par an:",{y:f"{100*(np.prod(1+r[[i for i in range(T-2) if dates[i].year==y]])-1):+.0f}%" for y in range(2018,2027)}, "depuis 2018 x%.1f"%st(r,P['CONSTR'][0],B)['x'])
