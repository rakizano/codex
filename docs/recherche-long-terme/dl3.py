src=open("dl.py").read().split("syms=[p.split")[0];exec(src)
R=pickle.load(open("perp.pkl","rb"));spot=set(R)
def al(s):return s if s in spot else next((s[len(p):] for p in("1000000","1000","1M") if s.startswith(p) and s[len(p):] in spot),None)
fs=[p.split("/")[-2] for p in ls("data/futures/um/monthly/premiumIndexKlines/",1)];fs=[s for s in fs if s.endswith("USDT") and al(s)]
def one(s):
    out={}
    for k in ls(f"data/futures/um/monthly/premiumIndexKlines/{s}/1h/"):
        if not k.endswith(".zip") or k[-11:-4]<"2024-05":continue
        r=get(f"{B}/{k}")
        if not r:continue
        z=zipfile.ZipFile(io.BytesIO(r.content))
        for l in z.read(z.namelist()[0]).decode().splitlines():
            if l[:1].isdigit():
                f=l.split(",");out.setdefault(int(f[0])//28800000,[]).append(sum(map(float,f[1:5]))/4)
    d={}
    for b,v in out.items():
        p=sum(v)/len(v);e=p+max(-.0005,min(.0005,.0001-p));d.setdefault((b+1)*28800//86400,[]).append(e)   # payé à la fin du bloc
    return al(s),{k:sum(v)*3/len(v) for k,v in d.items() if len(v)==3}
E_={}
with T(32) as ex:
    for i,(s,d) in enumerate(ex.map(one,fs)):
        if s not in E_ or len(d)>len(E_[s]):E_[s]=d
        if i%100==0:print(i,flush=True)
pickle.dump(E_,open("prem.pkl","wb"));print("fini",len(E_))
