import pandas as pd,numpy as np,glob,sys,itertools
H=240;K=85*206.9e6
def load(d):
    g=pd.read_pickle(f"{d}/grad.pkl");g["t0"]=g.block_time.astype("datetime64[ns, UTC]").astype("int64")//10**9
    D=pd.concat([x for x in(pd.read_pickle(f) for f in sorted(glob.glob(d+"/swap_*.pkl"))) if len(x)])
    D=D.groupby(["pool","m"],sort=False).agg(last=("last","last"),lo=("lo","min"),hi=("hi","max"),sol=("sol","sum"),tok=("tok","sum"),bs=("bs","sum"),ub=("ub","sum")).reset_index()
    end=(g.set_index("pool").t0.reindex(D.pool).to_numpy()+D.m.to_numpy()*60).max()
    g=g[g.pool.isin(D.pool)&(g.t0+H*60<end)].sort_values("t0").reset_index(drop=True);n=len(g);ix=dict(zip(g.pool,range(n)));D=D[D.pool.isin(ix)]
    i=D.pool.map(ix).to_numpy();m=D.m.to_numpy().astype(int);S={}
    for c in("last","lo","hi","sol","tok","bs","ub"):a=np.zeros((n,H));a[i,m]=D[c].to_numpy();S[c]=a
    L=np.where(S["last"]>0,S["last"],np.nan);vw=np.where(S["tok"]>0,S["sol"]/np.maximum(S["tok"],1e-12),np.nan);lo=np.where(S["lo"]>0,S["lo"],np.nan);hi=np.where(S["hi"]>0,S["hi"],np.nan)
    for t in range(1,H):   # prix propagés, hausses plafonnées par l'argent entré (réserve à produit constant)
        p=L[:,t-1];cap=np.where(np.isfinite(p),p*(1+S["bs"][:,t]/np.sqrt(K*p))**2*1.05,np.inf)
        L[:,t]=np.where(np.isfinite(L[:,t]),np.minimum(L[:,t],cap),p);vw[:,t]=np.where(np.isfinite(vw[:,t]),np.minimum(vw[:,t],cap),L[:,t]);hi[:,t]=np.minimum(hi[:,t],cap)
    return dict(n=n,t0=g.t0.to_numpy(),L=L,vw=vw,lo=lo,hi=hi,sol=S["sol"],ub=S["ub"])
def run(d,dd,tp,sl,att,c):
    n=d["n"];L,vw,lo,hi=d["L"],d["vw"],d["lo"],d["hi"];ath=np.maximum.accumulate(np.nan_to_num(L),1);u5=np.cumsum(d["ub"],1)
    e=np.full(n,np.nan);te=np.full(n,-1);r=np.full(n,np.nan);used=np.zeros(n,bool);op=np.zeros(n,bool);pend=np.zeros(n,bool)
    for t in range(2,H-1):
        if op.any():
            j=pend&op;r[j]=vw[j,t]/e[j];op&=~j;pend&=~j
            h=op&(te<t)&(hi[:,t]>=e*(1+tp)*1.03);r[h]=1+tp;op&=~h
            if sl:pend|=op&(L[:,t]/e-1<=-sl)
            z=op&~pend&(t-te>=30);pend|=z
        if t<H-35:
            lim=ath[:,t-1]*(1-dd);q=~used&(lo[:,t]<=lim*.97)&(L[:,t-1]>lim*.9)&(d["sol"][:,t]>=1)
            if att:
                a=u5[:,t-1]-(u5[:,t-6] if t>=6 else 0);ok=a>=10;used|=q&~ok;q&=ok
            e[q]=lim[q];te[q]=t;used|=q;op|=q
    return (r*(1-c)**2-1)*100,te,ath
def boot(x,day,n=4000):
    G=[x[day==z] for z in np.unique(day)];rng=np.random.default_rng(0);return np.array([np.concatenate([G[j] for j in rng.integers(0,len(G),len(G))]).mean() for _ in range(n)])
if __name__=="__main__":
    A=load("pa8");print("août",A["n"]);best=None
    for p in itertools.product((.8,.85,.9),(.15,.3,.5),(.2,0),(1,0)):
        y=run(A,*p,.0225)[0];v=y[np.isfinite(y)];print(p,"n",len(v),"moy %+.1f gagnants %.0f%%"%(v.mean(),100*(v>0).mean()))
        if len(v)>=200 and(best is None or v.mean()>best[0]):best=(v.mean(),p)
    print("CHOIX",best);E=load("pf")
    for nm,c in(("normal",.0225),("stress",.04)):
        y,te,ath=run(E,*best[1],c);k=np.isfinite(y);v=y[k];b=boot(v,E["t0"][k]//86400);print("EXAMEN",nm,"n",len(v),"moy %+.1f IC95 %+.1f..%+.1f P(<=0) %.3f gagnants %.0f%% sans 5 meilleurs %+.1f"%(v.mean(),*np.percentile(b,[2.5,97.5]),(b<=0).mean(),100*(v>0).mean(),np.sort(v)[:-5].mean()))
        big=k&(ath[np.arange(E["n"]),np.maximum(te-1,0)]>5*85/206.9e6);print("   gros sommets (>x5) n",big.sum(),"moy %+.1f"%(y[big].mean() if big.any() else np.nan))
