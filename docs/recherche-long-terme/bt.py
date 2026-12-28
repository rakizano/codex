import pickle,numpy as np,datetime as dt,sys
D=pickle.load(open("daily.pkl","rb"))
EX=set("USDC BUSD TUSD USDP PAX FDUSD DAI USDS USDSB SUSD UST USTC EUR GBP AUD TRY BRL RUB UAH NGN BIDR IDRT BVND BKRW USD1 USDE XUSD AEUR EURI PAXG XAUT WBTC WBETH BFUSD RLUSD U BNSOL FRAX USDD GUSD VAI ZAR".split())
MEME=set("DOGE SHIB PEPE BONK WIF FLOKI MEME BOME TURBO NEIRO DOGS PNUT ACT 1MBABYDOGE 1000SATS PEOPLE 1000CAT 1000CHEEMS TST BROCCOLI714 TRUMP PENGU MUBARAK BANANAS31 MOODENG FARTCOIN MEW POPCAT BRETT GOAT CHILLGUY SPX MOG ELON BABYDOGE SNEK PUMP CAT DEGEN GIGGLE".split())
syms=sorted(s for s in D if D[s] and s[:-4] not in EX)
o0=dt.date(1970,1,1);d0=(dt.date(2017,8,17)-o0).days;d1=max(max(D[s]) for s in syms);T=d1-d0+1;N=len(syms)
O,H,L,C,V=(np.full((T,N),np.nan) for _ in range(5))
for j,s in enumerate(syms):
    for k,r in D[s].items():
        if k>=d0:
            for A,x in zip((O,H,L,C,V),r):A[k-d0,j]=x
dates=[o0+dt.timedelta(d0+i) for i in range(T)];ix=lambda y,m:(dt.date(y,m,1)-o0).days-d0
base=[s[:-4] for s in syms];meme=np.array([b in MEME for b in base]);btc=base.index("BTC");eth=base.index("ETH")
def roll(A,n,f,mn=None):
    out=np.full_like(A,np.nan)
    W=np.lib.stride_tricks.sliding_window_view(A,n,axis=0)
    ok=np.isfinite(W).all(-1);R=f(np.where(np.isfinite(W),W,0),-1);R[~ok]=np.nan;out[n-1:]=R;return out
ret=np.full((T,N),np.nan);ret[1:]=np.log(C[1:]/C[:-1])
vol=np.maximum(roll(ret,30,np.std)*np.sqrt(365),.2)
dv=roll(V,30,np.mean)
top=np.zeros((T,N),bool)
for t in range(T):
    x=np.where(np.isfinite(dv[t]),dv[t],-1);j=np.argsort(-x)[:20];top[t,j]=x[j]>1e6
U={"BTCETH":np.zeros((T,N),bool),"TOP20":top,"MEMES":np.broadcast_to(meme,(T,N))&(dv>1e6)};U["BTCETH"][:,[btc,eth]]=1
def donch():
    s=np.zeros((T,N))
    for n in(10,20,50,100):
        h,l=roll(H,n,np.max),roll(L,n,np.min);p=np.zeros(N);mid=(h+l)/2
        for t in range(1,T):
            up=C[t]>h[t-1];dn=C[t]<mid[t-1]
            p=np.where(np.isfinite(h[t-1]),np.where(up,1,np.where(dn,0,p)),0);s[t]+=p/4
    return s
def sma(): return np.nan_to_num(C>roll(C,50,np.mean)).astype(float)
reg=C[:,btc]>roll(C[:,[btc]],100,np.mean)[:,0]
def xs(u):
    m=np.full((T,N),np.nan);m[28:]=C[28:]/C[:-28]-1;s=np.zeros((T,N));p=np.zeros(N)
    for t in range(T):
        if dates[t].weekday()==6:
            x=np.where(u[t]&np.isfinite(m[t])&(m[t]>0),m[t],-9);j=np.argsort(-x)[:5];p=np.zeros(N)
            if reg[t]:p[j[x[j]>-9]]=1
        s[t]=p
    return s
def weights(sig,u,cap,tv=.30):
    """volatilité visée par jeton, corrélation supposée forte (somme des risques), jamais > 100 %."""
    s=np.where(u&np.isfinite(vol),sig,0);n=np.maximum((u&np.isfinite(vol)).sum(1,keepdims=True) if cap!="xs" else 5,1)
    lim=.25 if cap!=.5 else .5
    k=np.maximum((s>0).sum(1,keepdims=True),1)
    w=np.minimum(s*tv/np.where(np.isfinite(vol),vol,9)/np.minimum(k,8)*1.0,lim) # au plus 8 parts pleines
    g=w.sum(1,keepdims=True);return w/np.maximum(g,1)
def run(w,mult=1.0,band=.02):
    """w[t] décidé à la clôture t, tenu de l'ouverture t+1 à l'ouverture t+2. Rend le rendement quotidien net."""
    fee=(.0010+np.where(meme,.0030,.0015))*mult;r=np.zeros(T);tov=np.zeros(T);h=np.zeros(N)
    for t in range(T-2):
        live=np.isfinite(O[t+1]);tgt=np.where(live,w[t],0)
        ch=(np.abs(tgt-h)>band)|((tgt==0)&(h>0));new=np.where(ch,tgt,h);dead=(~live)&(h>0)
        c=(np.abs(new-h)*fee).sum()+(h[dead]*.10).sum();new[dead]=0;tov[t+1]=np.abs(new-h).sum()
        nx=np.where(np.isfinite(O[t+2]),O[t+2],np.where(np.isfinite(C[t+1]),C[t+1],O[t+1]))
        g=np.where(live,nx/np.where(live,O[t+1],1)-1,0);p=(new*g).sum();r[t+1]=(1-c)*(1+p)-1
        h=new*(1+g)/(1+p)
    return r,tov
def st(r,a,b):
    x=r[a:b];e=np.cumprod(1+x);y=len(x)/365;dd=(e/np.maximum.accumulate(np.r_[1,e])[1:]-1).min()
    return dict(cagr=e[-1]**(1/y)-1,sh=x.mean()/(x.std()+1e-12)*365**.5,dd=dd,x=e[-1])
P={"CONSTR":(ix(2018,1),ix(2023,1)),"VALID":(ix(2023,1),ix(2024,7)),"EXAMEN":(ix(2024,7),T-2)}
f=lambda s:f"{100*s['cagr']:+6.1f}%/an Sh {s['sh']:+.2f} DD {100*s['dd']:.0f}% x{s['x']:.2f}"
def strategies():
    S={}
    d,m=donch(),sma()
    for u in U:
        cap=.5 if u=="BTCETH" else .25
        S[u+"/DONCH"]=weights(d,U[u],cap);S[u+"/SMA50"]=weights(m,U[u],cap)
        if u!="BTCETH":S[u+"/XS"]=weights(xs(U[u]),np.ones((T,N),bool),cap)
    return S
def hold(j):
    w=np.zeros((T,N));w[:,j]=1;return w
