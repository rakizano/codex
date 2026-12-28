"""H9 : controle | reglage | examen. L'examen n'est lancé qu'une fois, après enregistrement du choix."""
import sys,pickle,os;MODE=sys.argv[1]
from ml import *
import h6,h6c,h9_notes as N
t=g.t0.to_numpy();T=lambda s:int(pd.Timestamp(s,tz="UTC").timestamp())
RE=(t>=T("2026-09-01"))&(t<T("2026-09-21"));EX=(t>=T("2026-09-23"))&(t<T("2026-10-09"));C1,C2=.0225,.04
def model():return M(max_iter=300,learning_rate=.04,max_leaf_nodes=15,min_samples_leaf=100,l2_regularization=5,random_state=0)
def boot(v,d,B=20000):
    r=np.random.default_rng(0);u=np.unique(d);s=np.array([v[d==z].sum() for z in u]);k=np.array([(d==z).sum() for z in u]);i=r.integers(0,len(u),(B,len(u)));return s[i].sum(1)/k[i].sum(1)
def dit(nm,v,d):
    if len(v)<8:print(nm,"n",len(v),"trop peu");return
    b=boot(v,d);print(nm,"n",len(v),"moy %+.1f IC95 %+.1f..%+.1f P(<=0) %.4f gagnants %.0f%% sans 5 meilleurs %+.1f"%(v.mean(),*np.percentile(b,[2.5,97.5]),(b<=0).mean(),100*(v>0).mean(),np.sort(v)[:-5].mean()),flush=True)
c=N.con();E=h6.load("pf");assert (E["t0"]==t).all()
def notes(masque,minute,k,**kw):
    j=np.where(masque)[0];d=pd.DataFrame({"pool":g.pool.to_numpy()[j],"t":t[j]+np.broadcast_to(minute,n)[j]*60,"k":np.broadcast_to(k,n)[j]});r=N.mesures(d,c,**kw);r=r.reindex(g.pool);return r
def candidats():
    # entrée H6b (15 min, >=10 acheteurs, +50 %) ; te = minute d'achat, décision à la fin de te-1
    y,te,_=h6c.runs(E,15,10,.5,C1);return y,te
def filtre(F,part,kb):
    dev=(F.dev_lances<=5)|(F.dev_part_migres>=.2)
    return (dev&(F.dev_vendu>=.95)&(F.bun_vendu>=.8)&(F.bun_part<=part)&(F.bon_n>=kb)).to_numpy()
y15=outcome(15,1.,30,C1);y15s=outcome(15,1.,30,C2);X0=feats(15);ok=np.isfinite(y15)
def oof(X,m):
    e=np.quantile(t[m],np.linspace(0,1,6));p=np.full(n,np.nan)
    for a,b in zip(e,e[1:]):
        te=m&(t>=a)&(t<=b);tr=m&ok&((t<a-H*60)|(t>b+H*60));p[te]=model().fit(X[tr],np.clip(y15[tr],-100,200)).predict(X[te])
    return p
def cache(nm,f):
    p=f"h9/{nm}.pkl"
    if not os.path.exists(p):f().to_pickle(p)
    return pd.read_pickle(p)
if MODE=="controle":
    v=h6c.runs(E,15,10,.5,C1)[0];v=v[np.isfinite(v)];print("H6b refait (attendu n 2056, -11.4) :",len(v),round(v.mean(),1))
    r=np.random.default_rng(3);j=np.zeros(n,bool);j[r.choice(np.where(RE)[0],600,False)]=1
    a=notes(j,15,1);b=notes(j,15,1,coupe=True);A,Bb=a[j[:]].to_numpy(float),b[j].to_numpy(float);print("effacement du futur : valeurs différentes",int((~np.isclose(A,Bb,equal_nan=True,rtol=1e-6)).sum()),"sur",A.size)
    print(a[j].describe(percentiles=[.1,.5,.9]).T[["count","mean","10%","50%","90%"]].round(3).to_string())
elif MODE=="reglage":
    F=cache("f15r",lambda:notes(RE,15,1));X1=np.hstack([X0,F.to_numpy(float)]);d=t//86400;r=np.random.default_rng(5);Xm=X1.copy();j=np.where(RE)[0];Xm[j,X0.shape[1]:]=X1[r.permutation(j),X0.shape[1]:]
    res={}
    for nm,X in(("sans",X0),("avec",X1),("mélangé",Xm)):
        p=oof(X,RE);s=np.quantile(p[RE&ok],.95);k=RE&ok&(p>=s);res[nm]=s;dit("H9a réglage "+nm,y15[k],d[k]);print("   corrélation de rang",round(pd.Series(p[RE&ok]).corr(pd.Series(y15[RE&ok]),"spearman"),3))
    yb,te=candidats();cb=RE&np.isfinite(yb);Fb=cache("fbr",lambda:notes(cb,te,te//15));best=None;dit("H9b sans filtre",yb[cb],d[cb])
    for a in(.2,.3):
        for kb in(1,2):
            k=cb&filtre(Fb,a,kb);dit(f"H9b bundle<={a} bons>={kb}",yb[k],d[k])
            if k.sum()>=50 and(best is None or yb[k].mean()>best[0]):best=(yb[k].mean(),a,kb)
    print("filtres un par un (n restants) :",{q:int((cb&np.nan_to_num(z,nan=0).astype(bool)).sum()) for q,z in dict(dev=((Fb.dev_lances<=5)|(Fb.dev_part_migres>=.2)).to_numpy(),dev_vendu=(Fb.dev_vendu>=.95).to_numpy(),bun_vendu=(Fb.bun_vendu>=.8).to_numpy(),bun20=(Fb.bun_part<=.2).to_numpy(),bon1=(Fb.bon_n>=1).to_numpy()).items()})
    print("CHOIX H9b",best);mo={nm:model().fit(X[RE&ok],np.clip(y15[RE&ok],-100,200)) for nm,X in(("sans",X0),("avec",X1))};pickle.dump((res,best,mo),open("h9/choix.pkl","wb"))
elif MODE=="examen":
    res,best,mo=pickle.load(open("h9/choix.pkl","rb"));F=cache("f15e",lambda:notes(EX,15,1));X1=np.hstack([X0,F.to_numpy(float)]);d=t//86400;q={}
    for nm,X in(("sans",X0),("avec",X1)):
        p=mo[nm].predict(X);k=EX&ok&(p>=res[nm]);q[nm]=y15[k];dit("EXAMEN H9a "+nm+" normal",y15[k],d[k]);dit("EXAMEN H9a "+nm+" stress",y15s[k],d[k])
    if best:
        yb,te=candidats();ys=h6c.runs(E,15,10,.5,C2)[0];cb=EX&np.isfinite(yb);Fb=cache("fbe",lambda:notes(cb,te,te//15));k=cb&filtre(Fb,*best[1:]);dit("EXAMEN H9b normal",yb[k],d[k]);dit("EXAMEN H9b stress",ys[k],d[k]);dit("EXAMEN H9b sans filtre",yb[cb],d[cb])
