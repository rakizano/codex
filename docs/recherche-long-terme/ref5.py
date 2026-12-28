from ref4 import *
import contextlib
print("=====")
tot=(CP+CF)[A:B].sum(0);o=np.argsort(-tot)
for k in(1,5):
    w2=w.copy();w2[:,o[:k]]=0;w2[:,o[len(o)-0-k:]]=0;S(f"sans {k} meilleures ET {k} pires",sim(w2))
j=base.index("ALPACA");d=(CP+CF)[A:B,j];q=np.argsort(-d)[:4];print("ALPACA",[(str(dates[A+i]),round(CP[A+i,j],3),round(CF[A+i,j],3),round(float(pr[A+i,j]),2)) for i in q])
# voisinage : jour de rééquilibrage
rs=[]
for wd in range(7):
    src=np.zeros((T,N));cur=np.zeros(N)
    for t in range(60,T):
        if dates[t].weekday()==wd:
            ok=np.isfinite(PO[t])&np.isfinite(F7[t])&np.isfinite(dv[t])&np.isfinite(v30[t])&np.isfinite(C[t]);jj=np.where(ok)[0];jj=jj[np.argsort(-dv[t,jj])][:50];cur=np.zeros(N)
            if len(jj)>=15:oo=jj[np.argsort(F7[t,jj],kind="stable")];qq=len(jj)//5;cur[oo[:qq]]=.5/qq;cur[oo[-qq:]]=-.5/qq
        src[t]=cur
    x=sim(src,wd=wd);rs.append(x);S("jour %d"%wd,x)
mix=np.mean(rs,0);S("7 jours étalés (moyenne)",mix)
