from live import *
f=roll(F,7,np.mean);g_=roll(FE,7,np.mean);w,wE=daily(F),daily(FE)
top=np.zeros((T,N),bool)
for t in range(A,B):
    k=np.isfinite(PO[t])&np.isfinite(f[t])&np.isfinite(dv[t])&np.isfinite(v30[t]);j=np.where(k)[0];top[t,j[np.argsort(-dv[t,j])][:50]]=1
m=top[A:B]&np.isfinite(FE[A:B]);x,y=F[A:B][m],FE[A:B][m];print("dans l'univers : n",m.sum(),"manquants",(top[A:B]&~np.isfinite(FE[A:B])).sum(),"corr %.3f"%np.corrcoef(x,y)[0,1],"écart>0,1%/j",(abs(x-y)>.001).sum())
mm=top[A:B]&~np.isfinite(FE[A:B]);import collections;print("manquants par crypto",collections.Counter(np.array(base)[np.where(mm)[1]]).most_common(12));print("manquants par mois",sorted(collections.Counter(str(dates[A+i])[:7] for i in np.where(mm)[0]).items()))
ov=(np.abs(w[A:B]-wE[A:B]).sum(1)/2);print("différence de portefeuille moyenne %.2f (0=identique,1=opposé)"%ov.mean())
