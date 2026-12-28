from carry import *
w=cands()["BTCETH/30"];A,B=PC["EXAMEN"]
r,g=runc(w);s=runc(w,2)[0];mo={}
for i in range(A,B):mo.setdefault((dates[i].year,dates[i].month),[]).append(r[i])
m=[np.prod(1+np.array(v))-1 for v in mo.values()]
print("EXAMEN",f(st(r,A,B)),"| x2",f(st(s,A,B)),"| sans meilleur mois x%.3f"%(np.prod(1+r[A:B])/(1+max(m))),"mois +",sum(v>0 for v in m),len(m))
print({y:f"{100*(np.prod(1+r[[i for i in range(T-2) if dates[i].year==y]])-1):+.1f}%" for y in range(2020,2027)},"investi",{y:round(float(w[[i for i in range(T) if dates[i].year==y]].sum(1).mean()),2) for y in range(2020,2027)})
