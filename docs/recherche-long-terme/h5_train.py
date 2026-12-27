from ml import *
import pickle
def model():return M(max_iter=300,learning_rate=.04,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=5,random_state=0)
X=feats(15);y=outcome(15,1.,30,.0225);t=g.t0.to_numpy();ok=np.isfinite(y);e=np.quantile(t,np.linspace(0,1,6));p=np.full(n,np.nan)
for a,b in zip(e,e[1:]):
    te=(t>=a)&(t<=b);tr=ok&((t<a-H*60)|(t>b+H*60));p[te]=model().fit(X[tr],np.clip(y[tr],-100,200)).predict(X[te])
c=np.quantile(p[ok],.95);v=y[ok&(p>=c)];print("hors échantillon sept.-oct. (déjà vu) n",len(v),"moy %+.1f"%v.mean(),"sans 5 meilleurs %+.1f"%np.sort(v)[:-5].mean(),"seuil %.2f"%c)
pickle.dump((model().fit(X[ok],np.clip(y[ok],-100,200)),c),open("h5.pkl","wb"))
