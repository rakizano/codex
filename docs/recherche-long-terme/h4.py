from carry import *
from scipy.stats import rankdata
PC={"CONSTR":(ix(2020,7),ix(2023,1)),"VALID":(ix(2023,1),ix(2024,7)),"EXAMEN":P["EXAMEN"]}
mom=lambda n:np.vstack([np.full((n,N),np.nan),C[n:]/C[:-n]-1]);F7=roll(F,7,np.mean);v30=roll(ret,30,np.std)
SG={"MOM28":[mom(28)],"MOM7":[mom(7)],"FUND":[-F7],"LOWVOL":[-v30],"COMBO":[mom(28),-F7,-v30]}
pr=np.full((T,N),np.nan);pr[:-1]=PO[1:]/PO[:-1]-1   # ouverture t -> t+1
def book(sig):
    w=np.zeros((T,N));cur=np.zeros(N)
    for t in range(60,T):
        if dates[t].weekday()==6:
            ok=np.isfinite(PO[t])&np.isfinite(F7[t])&np.isfinite(dv[t])&np.isfinite(v30[t])&np.isfinite(C[t])
            for s in sig:ok=ok&np.isfinite(s[t])
            j=np.where(ok)[0];j=j[np.argsort(-dv[t,j])][:50];cur=np.zeros(N)
            if len(j)>=15:
                r=sum(rankdata(s[t,j]) for s in sig);o=j[np.argsort(-r,kind="stable")];q=len(j)//5;cur[o[:q]]=.5/q;cur[o[-q:]]=-.5/q
        w[t]=cur
    return w
def runls(w,mult=1.):
    r=np.zeros(T);raw=np.zeros(T);h=np.zeros(N)
    for t in range(T-2):
        ok=np.isfinite(PO[t+1]);g=np.where(ok&np.isfinite(pr[t+1]),pr[t+1],0);fu=np.where(np.isfinite(F[t+1]),F[t+1],0)
        raw[t+1]=(w[t]*ok*(g-fu)).sum()
        sd=raw[max(0,t-59):t+1].std()*365**.5;k=min(2.,.15/sd) if sd>.01 else 1.
        new=w[t]*ok*k if dates[t].weekday()==6 else h*ok
        c=(np.abs(new-h)).sum()*.002*mult;p=(new*(g-fu)).sum()-c;r[t+1]=p;h=new*(1+g)/(1+p)
    return r
if __name__=="__main__":
    for k,s in SG.items():
        r=runls(book(s));a,b=(st(r,*PC[x]) for x in("CONSTR","VALID"));print(f"{k:7s} CONSTR {f(a)} | VALID {f(b)} | min Sh {min(a['sh'],b['sh']):+.2f}")
