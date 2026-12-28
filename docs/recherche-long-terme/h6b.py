from bt import *
for nm,sel in(("toutes",np.ones(N,bool)),("memecoins",meme)):
    for dd in(.8,.85,.9):
        R7,R30=[],[]
        for j in np.where(sel)[0]:
            k=np.where(np.isfinite(C[:,j]))[0]
            if len(k)<30:continue
            a=np.maximum.accumulate(H[k,j]);h=np.where(C[k,j]<=a*(1-dd))[0]
            if not len(h) or h[0]+1>=len(k):continue
            i=h[0]+1;e=O[k[i],j]
            for R,d in((R7,7),(R30,30)):R.append(C[k[min(i+d,len(k)-1)],j]/e*.995**2-1)
        x,y=np.array(R7),np.array(R30);print(nm,"-%d%%"%(100*dd),"n",len(x),"7 j moy %+.1f%% méd %+.1f%% | 30 j moy %+.1f%% méd %+.1f%% gagnants %.0f%%"%(100*x.mean(),100*np.median(x),100*y.mean(),100*np.median(y),100*(y>0).mean()))
