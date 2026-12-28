"""Réplication de H4 sur KuCoin : télécharge l'historique public puis rejoue la règle figée."""
import datetime as dt,json,re,sys,time,urllib.error,urllib.parse,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
B="https://api-futures.kucoin.com/api/v1/";NOW=int(time.time())//86400*86400;D0=int(dt.datetime(2020,6,1,tzinfo=dt.timezone.utc).timestamp())
def get(p,**q):
    u=B+p+"?"+urllib.parse.urlencode(q);err=None
    for i in range(9):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research"}),timeout=25) as r:j=json.load(r)
            if j.get("code")=="200000":return j.get("data") or []
            err=j
            if str(j.get("code")) in("400100","404000","100001"):return None
        except urllib.error.HTTPError as e:
            err=e.code
            if e.code in(400,404):return None
        except Exception as e:err=e
        time.sleep(2*(i+1))
    raise RuntimeError(f"abandon {u} {err}")
sym=lambda b:("XBT" if b=="BTC" else b)+"USDTM"
def candles(b):
    K={}
    for a in range(D0,NOW,190*86400):
        for x in get("kline/query",symbol=sym(b),granularity=1440,**{"from":a*1000,"to":min(NOW,a+190*86400)*1000-1}) or []:
            if float(x[1])>0:K[int(x[0])//86400000]=(float(x[1]),float(x[4]),float(x[6]) if len(x)>6 else np.nan)
    return b,K
def rates(b,a,z):
    d=get("contract/funding-rates",symbol=sym(b),**{"from":a*1000,"to":z*1000-1}) or []
    if len(d)>=100 and z-a>86400:m=(a+z)//2;return rates(b,a,m)+rates(b,m,z)
    return [(b,int(x["timepoint"])//1000,float(x["fundingRate"])) for x in d]
names=sorted({re.sub(r"^(1000000|1000|1M)(?=[A-Z])","",x) for x in Path(__file__).with_name("noms.txt").read_text().split()});t0=time.time()
with ThreadPoolExecutor(8) as ex:res=dict(ex.map(candles,names))
got={b:k for b,k in res.items() if k};miss=[b for b in names if not res[b]]
print("fenêtre noms",len(names),"servis",len(got),"absents",len(miss),miss[:60],round(time.time()-t0),"s",flush=True)
act={x["symbol"] for x in get("contracts/active")};ret=[b for b in got if sym(b) not in act];print("servis mais retirés",len(ret),ret[:30])
base=sorted(got);d0=min(min(k) for k in got.values());d1=NOW//86400-1;T=d1-d0+1;N=len(base);dates=[dt.date(1970,1,1)+dt.timedelta(d0+i) for i in range(T)]
O,C,V,F=(np.full((T,N),np.nan) for _ in range(4))
for j,b in enumerate(base):
    for d,(o,c,v) in got[b].items():
        if d<=d1:O[d-d0,j],C[d-d0,j],V[d-d0,j]=o,c,v
v30=np.full((T,N),np.nan);v30[29:]=np.lib.stride_tricks.sliding_window_view(V,30,axis=0).mean(-1)
need=np.zeros((T,N),bool)
for t in range(T):j=np.argsort(-np.where(np.isfinite(v30[t]),v30[t],-1))[:70];j=j[np.isfinite(v30[t,j])];need[max(0,t-8):t+12,j]=True
jobs=[(base[j],(d0+a)*86400,min(d0+a+30,d1+1)*86400) for j in range(N) for a in range(0,T,30) if need[a:a+30,j].any()];print("demandes de taux",len(jobs),flush=True)
with ThreadPoolExecutor(8) as ex:
    pos={b:j for j,b in enumerate(base)}
    for r in ex.map(lambda q:rates(*q),jobs):
        for b,t,x in r:
            i=t//86400-d0
            if 0<=i<T:F[i,pos[b]]=(0 if np.isnan(F[i,pos[b]]) else F[i,pos[b]])+x
print(round(time.time()-t0),"s ; bougies",dates[0],dates[-1],"cryptos par année",{y:int(np.isfinite(C[[i for i in range(T) if dates[i].year==y]]).any(0).sum()) for y in range(2020,2027)},"taux présents %.3f"%((np.isfinite(F)&need&np.isfinite(C)).sum()/(need&np.isfinite(C)).sum()),"volume médian BTC/j %.0f"%np.nanmedian(V[:,base.index("BTC")]),"taux BTC moyen/an %.1f%%"%(36500*np.nanmean(F[:,base.index("BTC")])))
def roll(A,n):
    out=np.full_like(A,np.nan);out[n-1:]=np.lib.stride_tricks.sliding_window_view(A,n,axis=0).mean(-1);return out
f7,dv=roll(F,7),roll(V,30);pr=np.full((T,N),np.nan);pr[:-1]=O[1:]/O[:-1]-1
BAD=pr>7;print("sauts > x8 en un jour neutralisés (changement de jeton) :",int(BAD.sum()),[(base[j],str(dates[t])) for t,j in zip(*np.where(BAD))][:15]);PRB=pr.copy();pr[BAD]=0
def book(keep):
    w=np.zeros((T,N));cnt=np.zeros(T)
    for t in range(30,T):
        j=np.where(keep&np.isfinite(O[t])&np.isfinite(C[t])&np.isfinite(f7[t])&np.isfinite(dv[t]))[0];j=j[np.argsort(-dv[t,j])][:50];cnt[t]=len(j)
        if len(j)>=15:o=j[np.argsort(f7[t,j],kind="stable")];q=len(j)//5;w[t,o[:q]]=.5/q;w[t,o[-q:]]=-.5/q
    m=np.zeros_like(w)
    for i in range(7):m[i:]+=w[:T-i]/7
    return m
def sim(w,cost=.002,cap=None,fund=True):
    W=np.vstack([np.zeros((1,N)),w[:-1]]);r=np.zeros(T);raw=np.zeros(T);h=np.zeros(N)
    for t in range(T-2):
        ok=np.isfinite(O[t+1]);g=np.where(ok&np.isfinite(pr[t+1]),pr[t+1],0);g=np.clip(g,-cap,cap) if cap else g
        fu=np.where(np.isfinite(F[t+1]),F[t+1],0)*fund;raw[t+1]=(W[t]*ok*(g-fu)).sum();sd=raw[max(0,t-59):t+1].std()*365**.5;k=min(2.,.15/sd) if sd>.01 else 1.
        new=W[t]*ok*k;p=(new*(g-fu)).sum()-np.abs(new-h).sum()*cost;r[t+1]=p;h=new*(1+g)/(1+p)
    return r
def st(r,a,b):
    x=r[a:b];e=np.cumprod(1+x);return e[-1]**(365/len(x))-1,x.mean()/(x.std()+1e-12)*365**.5,(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min(),e[-1]
al=np.ones(N,bool);w=book(al);a=next(i for i in range(T) if np.abs(w[i]).sum()>0)+2;b=T-2;x=next(i for i in range(T) if dates[i]>=dt.date(2024,7,1))
f=lambda z:"%+.1f%%/an Sh %+.2f DD %.0f%% x%.2f"%(100*z[0],z[1],100*z[2],z[3])
S=lambda n,r:print(f"{n:26s} TOUT ({dates[a]}) {f(st(r,a,b))} | avant 2024-07 {f(st(r,a,x))} | depuis {f(st(r,x,b))}",flush=True)
r=sim(w);S("KUCOIN règle figée",r);S("frais doublés",sim(w,.004));S("variation/j bornée 30 %",sim(w,cap=.3));S("sans intérêts",sim(w,fund=False))
print("positions tenues pendant un saut neutralisé :",int((np.abs(w[:-1])[BAD[1:]]>0).sum()))
print({y:"%+.0f%%"%(100*(np.prod(1+r[[i for i in range(a,b) if dates[i].year==y]])-1)) for y in range(2020,2027)})
z=r[a:b];L=20;rng=np.random.default_rng(1);k=len(z)//L+1;i=(rng.integers(0,len(z)-L,(4000,k))[...,None]+np.arange(L)).reshape(4000,-1)[:,:len(z)];g=np.exp(np.log1p(z[i]).sum(1)*365/len(z))-1
print("IC95 %+.0f..%+.0f"%tuple(100*np.percentile(g,[2.5,97.5])),"P(<=0) %.3f"%(g<=0).mean())
Z=[]
for s in range(30):q=sim(book(np.random.default_rng(s).random(N)>.25));Z.append([st(q,a,b)[0]*100,st(q,x,b)[0]*100])
Z=np.array(Z);print("30 tirages : TOUT médiane %+.1f (10-90 %% %+.1f..%+.1f) positifs %.0f%% | depuis 2024-07 médiane %+.1f positifs %.0f%%"%(np.median(Z[:,0]),*np.percentile(Z[:,0],[10,90]),100*(Z[:,0]>0).mean(),np.median(Z[:,1]),100*(Z[:,1]>0).mean()))
