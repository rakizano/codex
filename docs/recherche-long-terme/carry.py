from bt import *
R=pickle.load(open("perp.pkl","rb"))
F=np.full((T,N),np.nan);PO=np.full((T,N),np.nan)
for s,(a,b) in R.items():
    j=syms.index(s) if s in syms else None
    if j is None:continue
    for k,v in a.items():
        if 0<=k-d0<T:F[k-d0,j]=v
    for k,v in b.items():
        if 0<=k-d0<T and v>0:PO[k-d0,j]=v
maj=np.zeros(N,bool);maj[[btc,eth]]=1
slip=np.where(maj,.0005,np.where(meme,.0030,.0015));fee=.0015+2*slip   # deux jambes, par côté
def carry(u,Lb,cap):
    A=roll(F,Lb,np.mean)*365;p=np.zeros(N,bool);w=np.zeros((T,N))
    for t in range(T):
        if dates[t].weekday()==6:
            a=np.where(np.isfinite(A[t]),A[t],-9);p=u[t]&(((a>.10))|(p&(a>.03)))
        p=p&np.isfinite(F[t])&np.isfinite(PO[t])&np.isfinite(O[t])
        n=p.sum();w[t]=p*min(cap,.75/n) if n else 0
    return w
def runc(w,mult=1.0):
    r=np.zeros(T);h=np.zeros(N);fund=np.zeros(T)
    for t in range(T-2):
        ok=np.isfinite(O[t+1])&np.isfinite(PO[t+1]);new=np.where(ok,w[t],0)
        c=(np.abs(new-h)*fee*mult).sum()+(h[~ok]*.02).sum()
        nx=np.isfinite(O[t+2])&np.isfinite(PO[t+2])
        s=np.where(ok&nx,O[t+2]/O[t+1]-1,0);q=np.where(ok&nx,PO[t+2]/PO[t+1]-1,0)
        c+=(new*np.abs(s)*fee*mult*.5).sum()
        fr=np.where(np.isfinite(F[t+1]),F[t+1],0);fund[t+1]=(new*fr).sum()
        r[t+1]=(new*(s-q+fr)).sum()-c;h=new
    return r,fund
PC={"CONSTR":(ix(2020,1),ix(2023,1)),"VALID":(ix(2023,1),ix(2024,7)),"EXAMEN":P["EXAMEN"]}
def cands():return {f"{u}/{l}":carry(U[u],l,.375 if u=="BTCETH" else .25) for u in U for l in(7,30)}
if __name__=="__main__":
    print("perpétuels",np.isfinite(F).any(0).sum(),"memes",[base[j] for j in range(N) if meme[j] and np.isfinite(F[:,j]).any()])
    for k,w in cands().items():
        r,g=runc(w);a,b=(st(r,*PC[x]) for x in("CONSTR","VALID"))
        print(f"{k:10s} CONSTR {f(a)} | VALID {f(b)} | min {100*min(a['cagr'],b['cagr']):+.1f} investi {w[PC['CONSTR'][0]:PC['VALID'][1]].sum(1).mean():.2f}")
