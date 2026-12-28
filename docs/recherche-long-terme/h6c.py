from h6 import *
def runs(d,S,nb,tp,c,sl=.2):
    n=d["n"];L,vw,hi=d["L"],d["vw"],d["hi"];ath=np.maximum.accumulate(np.nan_to_num(L),1);ub=np.cumsum(d["ub"],1);so=np.cumsum(d["sol"],1)
    e=np.full(n,np.nan);te=np.full(n,-1);r=np.full(n,np.nan);used=np.zeros(n,bool);op=used.copy();pend=used.copy();buy=used.copy()
    for t in range(S+1,H-1):
        if buy.any():e[buy]=vw[buy,t];te[buy]=t;op|=buy;buy[:]=False
        j=pend&op;r[j]=vw[j,t]/e[j];op&=~j;pend&=~j
        h=op&(te<t)&(hi[:,t]>=e*(1+tp)*1.03);r[h]=1+tp;op&=~h
        pend|=op&((L[:,t]/e-1<=-sl)|(t-te>=30))
        if t<H-35:
            w=L[:,t-S+1:t+1];x=w/ath[:,t-S:t-S+1]
            q=~used&(x>=.07).all(1)&(x<=.2).all(1)&(w[:,1:].min(1)>=w[:,0]*.95)&(ub[:,t]-ub[:,t-S]>=nb)&(so[:,t]-so[:,t-S]>=5)
            buy=q.copy();used|=q
    return (r*(1-c)**2-1)*100,te,ath
if __name__=="__main__":
    A=load("pa8");y,te,ath=run(A,.8,.3,.2,0,.0225);k=np.where(np.isfinite(y))[0];lim=ath[k,te[k]-1]*.2
    for q in(0,1,5,15,30):print(f"contrôle : prix {q} min après l'achat / prix payé, quantiles 10/50/90",np.round(np.nanquantile(A["L"][k,te[k]+q]/lim,[.1,.5,.9]),2))
    print("minute médiane d'achat",np.median(te[k]),"chute d'une seule minute (>60 %)",round(float((A["L"][k,te[k]]/A["L"][k,te[k]-1]<.4).mean()),2))
    best=None
    for p in itertools.product((5,15),(10,30),(.15,.3,.5)):
        v=runs(A,*p,.0225)[0];v=v[np.isfinite(v)];print(p,"n",len(v),"moy %+.1f gagnants %.0f%% | sans aucun frais %+.1f"%(v.mean(),100*(v>0).mean(),((v/100+1)/.9775**2-1).mean()*100))
        if len(v)>=100 and(best is None or v.mean()>best[0]):best=(v.mean(),p)
    print("CHOIX",best);E=load("pf")
    for nm,c in(("normal",.0225),("stress",.04)):
        y=runs(E,*best[1],c)[0];k=np.isfinite(y);v=y[k];b=boot(v,E["t0"][k]//86400);print("EXAMEN",nm,"n",len(v),"moy %+.1f IC95 %+.1f..%+.1f P(<=0) %.3f gagnants %.0f%% sans 5 meilleurs %+.1f"%(v.mean(),*np.percentile(b,[2.5,97.5]),(b<=0).mean(),100*(v>0).mean(),np.sort(v)[:-5].mean()))
