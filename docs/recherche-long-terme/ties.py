from live import *
A,B=PC["EXAMEN"];f7=roll(F,7,np.mean)
def bk(mode,seed=0):
    rng=np.random.default_rng(seed);w=np.zeros((T,N));te=[]
    for t in range(60,T):
        k=np.isfinite(PO[t])&np.isfinite(f7[t])&np.isfinite(dv[t])&np.isfinite(v30[t])&np.isfinite(C[t]);j=np.where(k)[0];j=j[np.argsort(-dv[t,j])][:50]
        if len(j)<15:continue
        q=len(j)//5;x=np.round(f7[t,j],9)
        if mode=="hasard":p=rng.permutation(len(j));o=j[p][np.argsort(x[p],kind="stable")]
        elif mode=="inverse":p=np.arange(len(j))[::-1];o=j[p][np.argsort(x[p],kind="stable")]
        elif mode=="volume seul":o=j
        s=np.sort(x);te.append((s[-q]==s[-q-1],(x==s[-q]).sum()))
        w[t,o[:q]]=.5/q;w[t,o[-q:]]=-.5/q
    m=np.zeros_like(w)
    for i in range(7):m[i:]+=w[:T-i]/7
    return m,te
S=lambda n,r:print(f"{n:22s} CONSTR {f(st(r,*PC['CONSTR']))} | VALID {f(st(r,*PC['VALID']))} | EXAMEN {f(st(r,A,B))}",flush=True)
for s in range(5):
    m,te=bk("hasard",s)
    if not s:print("jours où le seuil de vente tombe sur une égalité : %.0f%%"%(100*np.mean([x[0] for x in te])),"taille moyenne du groupe %.0f"%np.mean([x[1] for x in te]))
    S(f"égalités au hasard {s}",sim(m,F))
S("égalités inversées",sim(bk("inverse")[0],F));S("volume seul",sim(bk("volume seul")[0],F))
