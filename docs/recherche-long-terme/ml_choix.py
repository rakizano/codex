from ml import *
import pickle
q50,q70=np.quantile(g.t0,[.5,.7]);t=g.t0.to_numpy();TR=t<q50-H*60;VA=(t>=q50)&(t<q70-H*60);EX=t>=q70
C,CS=.0225,.04
def model():return M(max_iter=300,learning_rate=.04,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=5,random_state=0)
if __name__=="__main__":
    print("jetons",n,"construction",TR.sum(),"validation",VA.sum(),"examen",EX.sum(),"jours",round((t.max()-t.min())/86400,1))
    if len(sys.argv)>1:
        k=30;X=feats(k);y=outcome(k,1.,30,C);print("forme",X.shape,np.isfinite(y).mean());sys.exit()
    best=None
    for k in(5,15,30,60):
        X=feats(k)
        for tp in(0,1.):
            for hold in(30,120):
                y=outcome(k,tp,hold,C);ok=np.isfinite(y);a,b=TR&ok,VA&ok
                mo=model().fit(X[a],np.clip(y[a],-100,200));p=mo.predict(X);line=f"m={k:2d} tp={tp} h={hold:3d} tout: constr {y[a].mean():+6.1f} valid {y[b].mean():+6.1f}"
                for top in(.01,.05):
                    c=np.quantile(p[b],1-top);s=b&(p>=c);v=y[s].mean();line+=f" | top{100*top:.0f}% n={s.sum()} {v:+6.1f} (sans 5 meilleurs {np.sort(y[s])[:-5].mean():+.1f})"
                    if s.sum()>=60 and(best is None or v>best[0]):best=(v,k,tp,hold,top,c);pickle.dump((best,mo),open("ml_best.pkl","wb"))
                print(line,flush=True)
    print("CHOIX",best)
