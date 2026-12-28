from live import *
import live
from multiprocessing import Pool
f7=roll(F,7,np.mean);v30_=v30
def one(a):
    seed,mode=a;rng=np.random.default_rng(seed);keep=rng.random(N)>.25 if mode=="crypto" else np.ones(N,bool)
    noise=rng.normal(0,1,(T,N))*.0001 if mode=="bruit" else 0
    w=np.zeros((T,N))
    for t in range(60,T):
        k=keep&np.isfinite(PO[t])&np.isfinite(f7[t])&np.isfinite(dv[t])&np.isfinite(v30[t])&np.isfinite(C[t]);j=np.where(k)[0];j=j[np.argsort(-dv[t,j])][:50]
        if len(j)>=15:
            x=f7[t,j]+(noise[t,j] if mode=="bruit" else 0);o=j[np.argsort(x,kind="stable")];q=len(j)//5;w[t,o[:q]]=.5/q;w[t,o[-q:]]=-.5/q
    m=np.zeros_like(w)
    for i in range(7):m[i:]+=w[:T-i]/7
    r=sim(m,F);r2=sim(m,F,cost=.004)
    return [st(r,*PC[x])["cagr"]*100 for x in PC]+[st(r,PC["CONSTR"][0],B)["cagr"]*100,st(r2,PC["CONSTR"][0],B)["cagr"]*100,st(r,PC["CONSTR"][0],B)["dd"]*100]
if __name__=="__main__":
    with Pool(4) as p:
        for mode in("crypto","bruit"):
            Z=np.array(p.map(one,[(s,mode) for s in range(30)]))
            print(mode)
            for n,c in zip(("CONSTR","VALID","EXAMEN","tout 2020-26","tout, frais x2","pire baisse"),Z.T):print(f"  {n:15s} médiane {np.median(c):+.1f} | 10-90 % {np.percentile(c,10):+.1f}..{np.percentile(c,90):+.1f} | positifs {(c>0).mean():.0%}")
