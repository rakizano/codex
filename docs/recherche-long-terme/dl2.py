import pickle,time
src=open("dl.py").read().split("syms=[p.split")[0];exec(src)
D=pickle.load(open("daily.pkl","rb"));spot={s for s in D if D[s]}
al=lambda s:s if s in spot else next((s[len(p):] for p in("1000000","1000","1M") if s.startswith(p) and s[len(p):] in spot),None)
fs=[p.split("/")[-2] for p in ls("data/futures/um/monthly/fundingRate/",1)]
fs=[s for s in fs if s.endswith("USDT") and al(s)];print(len(fs),"perpétuels",flush=True)
def rd(k):
    r=get(f"{B}/{k}")
    if not r:return []
    z=zipfile.ZipFile(io.BytesIO(r.content));return [l.split(",") for l in z.read(z.namelist()[0]).decode().splitlines() if l[:1].isdigit()]
def one(s):
    fr,kl={},{}
    for k in ls(f"data/futures/um/monthly/fundingRate/{s}/"):
        if k.endswith(".zip"):
            for f in rd(k):d=int(f[0])//86400000;fr[d]=fr.get(d,0)+float(f[2])
    for k in ls(f"data/futures/um/monthly/klines/{s}/1d/"):
        if k.endswith(".zip"):
            for f in rd(k):kl[int(f[0])//86400000]=float(f[1])
    return al(s),fr,kl
R={};t0=time.time()
with T(32) as ex:
    for i,(s,a,b) in enumerate(ex.map(one,fs)):
        if s not in R or len(a)>len(R[s][0]):R[s]=(a,b)
        if i%100==0:print(i,round(time.time()-t0),flush=True)
pickle.dump(R,open("perp.pkl","wb"));print("fini",len(R))
