from h4 import *
E_=pickle.load(open("prem.pkl","rb"));FE=np.full((T,N),np.nan)
for s,d in E_.items():
    if s in syms:
        for k,v in d.items():
            if 0<=k-d0<T:FE[k-d0,syms.index(s)]=v
A,B=PC["EXAMEN"];a=F[A:B];b=FE[A:B];ok=np.isfinite(a)&np.isfinite(b)
print("taux : couverture %.3f corr %.3f écart médian/an %.2f%% moyenne vraie %.2f%% estimée %.2f%%"%(ok.sum()/np.isfinite(a).sum(),np.corrcoef(a[ok],b[ok])[0,1],100*365*np.median(np.abs(a-b)[ok]),365*100*a[ok].mean(),365*100*b[ok].mean()))
def daily(Fx):
    f7=roll(Fx,7,np.mean);w=np.zeros((T,N))
    for t in range(60,T):
        k=np.isfinite(PO[t])&np.isfinite(f7[t])&np.isfinite(dv[t])&np.isfinite(v30[t])&np.isfinite(C[t]);j=np.where(k)[0];j=j[np.argsort(-dv[t,j])][:50]
        if len(j)>=15:o=j[np.argsort(f7[t,j],kind="stable")];q=len(j)//5;w[t,o[:q]]=.5/q;w[t,o[-q:]]=-.5/q
    m=np.zeros_like(w)
    for i in range(7):m[i:]+=w[:T-i]/7
    return m
def sim(w,Fp,cost=.002,delay=1,delist=0.,lev=2.):
    W=np.vstack([np.zeros((delay,N)),w[:T-delay]]) if delay else w
    r=np.zeros(T);raw=np.zeros(T);h=np.zeros(N);tv=0
    for t in range(T-2):
        ok=np.isfinite(PO[t+1]);g=np.where(ok&np.isfinite(pr[t+1]),pr[t+1],0);fu=np.where(np.isfinite(Fp[t+1]),Fp[t+1],0)
        raw[t+1]=(W[t]*ok*(g-fu)).sum();sd=raw[max(0,t-59):t+1].std()*365**.5;k=min(lev,.15/sd) if sd>.01 else 1.
        new=W[t]*ok*k;c=np.abs(new-h).sum()*cost+np.abs(h[~ok]).sum()*delist;tv+=np.abs(new-h).sum();p=(new*(g-fu)).sum()-c;r[t+1]=p;h=new*(1+g)/(1+p)
    return r
if __name__=="__main__":
    S=lambda n,r:print(f"{n:32s} CONSTR {f(st(r,*PC['CONSTR']))} | VALID {f(st(r,*PC['VALID']))} | EXAMEN {f(st(r,A,B))}",flush=True)
    w=daily(F);S("étalé, sans retard",sim(w,F,delay=0));r=sim(w,F);S("FORME DIRECTE, vrais taux",r);S(" frais doublés",sim(w,F,cost=.004));S(" retrait -30 %",sim(w,F,delist=.3));S(" sans levier",sim(w,F,lev=1.))
    wE=daily(FE);x=sim(wE,FE);print("signal ET taux estimés EXAMEN",f(st(x,A,B)));x=sim(wE,F);print("signal estimé, vrais taux EXAMEN",f(st(x,A,B)))
    a0=PC["CONSTR"][0];print("depuis mi-2020 :",f(st(r,a0,B)),"| frais x2",f(st(sim(w,F,cost=.004),a0,B)))
    print({y:f"{100*(np.prod(1+r[[i for i in range(T-2) if dates[i].year==y and i>=a0]])-1):+.0f}%" for y in range(2020,2027)})
    e=np.cumprod(1+r[a0:B]);pk=np.maximum.accumulate(e);u=0;mx=0
    for v in e<pk:u=u+1 if v else 0;mx=max(mx,u)
    print("plus longue attente sous un sommet :",mx,"jours")
    rng=np.random.default_rng(2);z=r[a0:B];L=20;k=len(z)//L+1;i=(rng.integers(0,len(z)-L,(4000,k))[...,None]+np.arange(L)).reshape(4000,-1)[:,:len(z)];g=np.exp(np.log1p(z[i]).sum(1)*365/len(z))-1;print("IC95 annuel depuis 2020 %+.0f..%+.0f"%tuple(100*np.percentile(g,[2.5,97.5])),"P(<=0) %.4f"%(g<=0).mean())
    np.save("live_r.npy",r)
