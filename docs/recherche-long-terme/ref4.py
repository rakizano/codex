from h4 import *
A,B=PC["EXAMEN"]
def sim(w,cost=.002,delay=0,nofirst=False,delist=0.,cap=None,mask=None,fund=True,lev=2.,detail=False,wd=6,tv=.15):
    W=w if not delay else np.vstack([np.zeros((delay,N)),w[:-delay]]);wd=(wd+delay)%7
    r=np.zeros(T);raw=np.zeros(T);h=np.zeros(N);CP=np.zeros((T,N));CF=np.zeros((T,N))
    for t in range(T-2):
        ok=np.isfinite(PO[t+1]);g=np.where(ok&np.isfinite(pr[t+1]),pr[t+1],0)
        if cap:g=np.clip(g,-cap,cap)
        fu=np.where(np.isfinite(F[t+1]),F[t+1],0)*(1 if fund else 0)
        raw[t+1]=(W[t]*ok*(g-fu)).sum();sd=raw[max(0,t-59):t+1].std()*365**.5;k=min(lev,tv/sd) if sd>.01 else 1.
        reb=dates[t].weekday()==wd;new=W[t]*ok*k if reb else h*ok
        pf=-new*fu
        if nofirst and reb:pf=np.minimum(pf,0)
        c=np.abs(new-h).sum()*cost+np.abs(h[~ok]).sum()*delist
        if not ok[h!=0].all():pass
        CP[t+1]=new*g;CF[t+1]=pf;p=CP[t+1].sum()+pf.sum()-c;r[t+1]=p;h=new*(1+g)/(1+p)
    return (r,CP,CF) if detail else r
w=book(SG["FUND"]);S=lambda n,r:print(f"{n:34s} CONSTR {f(st(r,*PC['CONSTR']))} | VALID {f(st(r,*PC['VALID']))} | EXAMEN {f(st(r,A,B))}",flush=True)
r,CP,CF=sim(w,detail=True);S("base (recalculée)",r)
S("sans 1er intérêt du jour d'achat",sim(w,nofirst=True));S("exécution 1 jour plus tard",sim(w,delay=1));S("exécution 2 jours plus tard",sim(w,delay=2))
S("retrait de contrat : -30 %",sim(w,delist=.3));S("variation/jour bornée à 30 %",sim(w,cap=.3));S("coût x3",sim(w,cost=.006));S("sans intérêts (prix seul)",sim(w,fund=False));S("sans levier (<=100 %)",sim(w,lev=1.))
S("tout ensemble (pessimiste)",sim(w,delay=1,nofirst=True,delist=.3,cap=.3,cost=.004))
L=np.where(w[:-1]>0,1,0);print("examen, somme simple : prix achats %.2f ventes %.2f | intérêts achats %.2f ventes %.2f"%(CP[A:B][CP[A:B]*0==0].reshape(B-A,N)[w[A-1:B-1]>0].sum(),CP[A:B][w[A-1:B-1]<0].sum(),CF[A:B][w[A-1:B-1]>0].sum(),CF[A:B][w[A-1:B-1]<0].sum()))
tot=(CP+CF)[A:B].sum(0);o=np.argsort(-tot);print("meilleurs",[(base[j],round(tot[j],3)) for j in o[:8]],"pires",[(base[j],round(tot[j],3)) for j in o[-5:]],"total %.2f"%tot.sum(),"cryptos",(tot!=0).sum())
w2=w.copy();w2[:,o[:5]]=0;S("sans les 5 meilleures cryptos",sim(w2))
x=pr[A:B][w[A-1:B-1]!=0];print("variations >50%/j détenues",(np.abs(x)>.5).sum(),"max",np.nanmax(x),"nan",np.isnan(x).sum(),"n",len(x))
b=np.nan_to_num(ret[A:B,btc]);print("corrélation BTC %.2f"%np.corrcoef(np.nan_to_num(ret[A+0:B+0,btc]),r[A:B])[0,1],"positions moyennes",(w[A:B]!=0).sum(1).mean(),"exposition brute",round(np.abs(CP).sum()and float(np.mean([1])),2))
np.save("base4.npy",r)
