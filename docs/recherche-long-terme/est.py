import pickle,numpy as np
Q=pickle.load(open("prem1h.pkl","rb"));out={};X=[]
for s,(p,iv) in Q.items():
    d={}
    ks=sorted(iv)
    for h in ks:
        n=iv[h][0];v=[p.get(h-n+i) for i in range(n)]
        if None in v or (n>=4 and max(v)==min(v)):continue
        w=np.arange(1,n+1)-.5;P=float(np.dot(w,v)/w.sum());e=(P+max(-.0005,min(.0005,.0001-P)))*n/8;e=max(-.02,min(.02,e))
        X.append((e,iv[h][1]));d.setdefault(h//24,[]).append((e,iv[h][1],n))
    out[s]={k:sum(z[0] for z in v) for k,v in d.items() if sum(z[2] for z in v)==24}
X=np.array(X);print("paiements",len(X),"corr %.3f"%np.corrcoef(X.T)[0,1],"bornés 1%% %.3f"%np.corrcoef(np.clip(X,-.01,.01).T)[0,1],"écart médian %.2e"%np.median(abs(X[:,0]-X[:,1])))
pickle.dump(out,open("prem.pkl","wb"))
