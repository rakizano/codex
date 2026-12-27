"""Réplication de H4 sur Gate : télécharge l'historique public puis rejoue la règle figée."""
import datetime as dt,json,re,sys,time,urllib.error,urllib.parse,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
B="https://api.gateio.ws/api/v4/futures/usdt/";NOW=int(time.time())//86400*86400
def get(p,**q):
    u=B+p+"?"+urllib.parse.urlencode(q)
    for i in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research","Accept":"application/json"}),timeout=25) as r:return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in(400,404):return None
        except Exception:pass
        time.sleep(1.5*(i+1))
    raise RuntimeError("abandon "+u)
def one(name):
    base=re.sub(r"^(1000000|1000|1M)(?=[A-Z])","",name);c=base+"_USDT"
    k=get("candlesticks",contract=c,interval="1d",**{"from":NOW-1990*86400,"to":NOW})
    if not k:return base,None,None
    K={int(x["t"])//86400:(float(x["o"]),float(x["c"]),float(x.get("sum") or 0)) for x in k if float(x["o"])>0}
    F={};first=min(K)*86400;lo=max(first,NOW-1990*86400)
    for a in range(lo,NOW,STEP):
        for x in get("funding_rate",contract=c,limit=1000,**{"from":a,"to":min(NOW,a+STEP)-1}) or []:F[int(x["t"])]=float(x["r"])
    return base,K,F
STEP=0
for jours in(160,90,30,10):   # plus longue fenêtre servie, sur des dates anciennes
    a=NOW-1000*86400;z=get("funding_rate",contract="BTC_USDT",limit=1000,**{"from":a,"to":a+jours*86400-1});print("fenêtre",jours,"j :",None if z is None else len(z),flush=True)
    if z and len(z)>=jours*3-3 and not STEP:STEP=min(jours,40)*86400
if not STEP:
    u=B+"funding_rate?contract=BTC_USDT&limit=5&from=%d&to=%d"%(NOW-1000*86400,NOW-990*86400)
    try:print(urllib.request.urlopen(u).read()[:300])
    except urllib.error.HTTPError as e:print(e.code,e.read()[:300])
    sys.exit("pas d'historique ancien")
names=Path(__file__).with_name("noms.txt").read_text().split();t0=time.time()
with ThreadPoolExecutor(10) as ex:res=list(ex.map(one,names))
got={b:(k,f) for b,k,f in res if k};miss=[b for b,k,_ in res if not k]
print("noms",len(names),"servis",len(got),"absents",len(miss),miss[:40],round(time.time()-t0),"s")
cur={x["name"]:x for x in get("contracts")};ret=[b for b in got if b+"_USDT" not in cur or cur[b+"_USDT"].get("in_delisting")];print("servis mais retirés",len(ret),ret[:20])
base=sorted(got);d0=min(min(k) for k,_ in got.values());d1=NOW//86400-1;T=d1-d0+1;N=len(base);dates=[dt.date(1970,1,1)+dt.timedelta(d0+i) for i in range(T)]
O,C,V,F=(np.full((T,N),np.nan) for _ in range(4))
for j,b in enumerate(base):
    k,f=got[b]
    for d,(o,c,v) in k.items():
        if d<=d1:O[d-d0,j],C[d-d0,j],V[d-d0,j]=o,c,v
    s={}
    for t,r in f.items():s[t//86400]=s.get(t//86400,0)+r
    for d,r in s.items():
        if d0<=d<=d1:F[d-d0,j]=r
print("bougies",dates[0],dates[-1],"cryptos par année",{y:int(np.isfinite(C[[i for i in range(T) if dates[i].year==y]]).any(0).sum()) for y in range(2021,2027)},"taux présents %.3f"%(np.isfinite(F)&np.isfinite(C)).sum().__truediv__(np.isfinite(C).sum()),"volume médian BTC/j %.0f"%np.nanmedian(V[:,base.index("BTC")]),"")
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
r=sim(w);S("GATE règle figée",r);S("frais doublés",sim(w,.004));S("variation/j bornée 30 %",sim(w,cap=.3));S("sans intérêts",sim(w,fund=False))
print("positions tenues pendant un saut neutralisé :",int((np.abs(w[:-1])[BAD[1:]]>0).sum()))
print({y:"%+.0f%%"%(100*(np.prod(1+r[[i for i in range(a,b) if dates[i].year==y]])-1)) for y in range(2021,2027)})
z=r[a:b];L=20;rng=np.random.default_rng(1);k=len(z)//L+1;i=(rng.integers(0,len(z)-L,(4000,k))[...,None]+np.arange(L)).reshape(4000,-1)[:,:len(z)];g=np.exp(np.log1p(z[i]).sum(1)*365/len(z))-1
print("IC95 %+.0f..%+.0f"%tuple(100*np.percentile(g,[2.5,97.5])),"P(<=0) %.3f"%(g<=0).mean())
Z=[]
for s in range(30):q=sim(book(np.random.default_rng(s).random(N)>.25));Z.append([st(q,a,b)[0]*100,st(q,x,b)[0]*100])
Z=np.array(Z);print("30 tirages : TOUT médiane %+.1f (10-90 %% %+.1f..%+.1f) positifs %.0f%% | depuis 2024-07 médiane %+.1f positifs %.0f%%"%(np.median(Z[:,0]),*np.percentile(Z[:,0],[10,90]),100*(Z[:,0]>0).mean(),np.median(Z[:,1]),100*(Z[:,1]>0).mean()))
