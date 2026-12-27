from h4 import *
A,B=PC["EXAMEN"];w=book(SG["FUND"]);r=runls(w);s=runls(w,2.);x=r[A:B];mo={}
for i in range(A,B):mo.setdefault((dates[i].year,dates[i].month),[]).append(r[i])
m=[np.prod(1+np.array(v))-1 for v in mo.values()];rng=np.random.default_rng(1);L=20;k=len(x)//L+1
i=(rng.integers(0,len(x)-L,(8000,k))[...,None]+np.arange(L)).reshape(8000,-1)[:,:len(x)];g=np.exp(np.log1p(x[i]).sum(1)*365/len(x))-1
print("EXAMEN",f(st(r,A,B)),"| x2",f(st(s,A,B)),"| sans meilleur mois x%.2f"%(np.prod(1+x)/(1+max(m))),"| IC95 %+.0f..%+.0f"%tuple(100*np.percentile(g,[2.5,97.5])),"P(<=0) %.3f"%(g<=0).mean(),"mois +",sum(v>0 for v in m),len(m))
print({y:f"{100*(np.prod(1+r[[i for i in range(T-2) if dates[i].year==y]])-1):+.0f}%" for y in range(2020,2027)})
