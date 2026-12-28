import pandas as pd,numpy as np,glob,sys,json
from sklearn.ensemble import HistGradientBoostingRegressor as M
H=240
g=pd.read_pickle("pf/grad.pkl");g["t0"]=g.block_time.astype("datetime64[ns, UTC]").astype("int64")//10**9
D=pd.concat([x for x in(pd.read_pickle(f) for f in sorted(glob.glob("pf/swap_*.pkl"))) if len(x)])
D=D.groupby(["pool","m"],sort=False).agg(last=("last","last"),sol=("sol","sum"),tok=("tok","sum"),bs=("bs","sum"),nb=("nb","sum"),ub=("ub","sum"),mb=("mb","max"),ss=("ss","sum"),ns=("ns","sum"),us=("us","sum")).reset_index()
# bornes de couverture : seulement les jetons dont les 4 h sont entièrement couvertes
end=(g.set_index("pool").t0.reindex(D.pool).to_numpy()+D.m.to_numpy()*60).max()
g=g[g.pool.isin(D.pool)&(g.t0+H*60<end)].sort_values("t0").reset_index(drop=True);n=len(g);ix=dict(zip(g.pool,range(n)));D=D[D.pool.isin(ix)]
i=D.pool.map(ix).to_numpy();m=D.m.to_numpy().astype(int)
def mat(c):
    a=np.zeros((n,H));a[i,m]=D[c].to_numpy();return a
S={c:mat(c) for c in("sol","tok","bs","nb","ub","mb","ss","ns","us","last")}
def ff(a):
    a=a.copy();
    for t in range(1,H):a[:,t]=np.where(np.isfinite(a[:,t]),a[:,t],a[:,t-1])
    return a
last=ff(np.where(S["last"]>0,S["last"],np.nan));vw=np.where(S["tok"]>0,S["sol"]/np.maximum(S["tok"],1e-12),np.nan);vw=np.where(np.isfinite(vw),vw,last)
K=85*206.9e6
for _t in range(1,H):
    _p=last[:,_t-1];_cap=_p*(1+S["bs"][:,_t]/np.sqrt(K*_p))**2*1.05
    last[:,_t]=np.fmin(last[:,_t],np.where(np.isfinite(_p),_cap,np.inf));vw[:,_t]=np.fmin(vw[:,_t],np.where(np.isfinite(_p),_cap,np.inf))
def feats(k):
    L=lambda t:np.log(last[:,t]);X=[]
    for w in(1,3,5,15,30,60):
        if w<=k:
            a=slice(k-w,k);b,s=S["bs"][:,a].sum(1),S["ss"][:,a].sum(1)
            X+=[np.log1p(b),np.log1p(s),(b-s)/(b+s+1e-9),np.log1p(S["nb"][:,a].sum(1)),np.log1p(S["ns"][:,a].sum(1)),np.log1p(S["ub"][:,a].sum(1)),S["ub"][:,a].sum(1)/(S["nb"][:,a].sum(1)+1),S["mb"][:,a].max(1)/(b+1e-9)]
            if w<k:X.append(L(k-1)-L(k-1-w))
    X+=[L(k-1),L(k-1)-np.log(np.nanmax(last[:,:k],1)),L(k-1)-np.log(np.nanmin(last[:,:k],1)),np.nanstd(np.diff(np.log(last[:,:k]),axis=1),axis=1),(S["sol"][:,:k]>0).sum(1)]
    h=(g.t0.to_numpy()%86400)/3600;X+=[np.sin(h/24*6.283),np.cos(h/24*6.283)]
    return np.nan_to_num(np.stack(X,1),nan=-99,posinf=99,neginf=-99)
def outcome(k,tp,hold,c):
    e=vw[:,k+1];r=np.full(n,np.nan);op=np.isfinite(e)&(e>0)&np.isfinite(last[:,k-1])&(S["sol"][:,k-1]>=1)&(S["sol"][:,k+1]>=1)
    for t in range(k+2,k+2+hold):
        x=last[:,t]/e-1;hit=op&((x<=-.25)|((x>=tp) if tp else False)|(t==k+1+hold))
        r[hit]=vw[hit,t+1]/e[hit];op&=~hit
    return (r*(1-c)**2-1)*100
