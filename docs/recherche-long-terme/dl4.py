src=open("dl3.py").read().split("def one(s):")[0];exec(src)
def one(s):
    pr,iv={}, {}
    for k in ls(f"data/futures/um/monthly/premiumIndexKlines/{s}/1h/"):
        if not k.endswith(".zip") or k[-11:-4]<"2024-05":continue
        r=get(f"{B}/{k}")
        if r:
            z=zipfile.ZipFile(io.BytesIO(r.content))
            for l in z.read(z.namelist()[0]).decode().splitlines():
                if l[:1].isdigit():f=l.split(",");pr[int(f[0])//3600000]=(float(f[1])+float(f[4]))/2
    for k in ls(f"data/futures/um/monthly/fundingRate/{s}/"):
        if not k.endswith(".zip") or k[-11:-4]<"2024-05":continue
        r=get(f"{B}/{k}")
        if r:
            z=zipfile.ZipFile(io.BytesIO(r.content))
            for l in z.read(z.namelist()[0]).decode().splitlines():
                if l[:1].isdigit():f=l.split(",");iv[round(int(f[0])/3600000)]=(int(f[1]),float(f[2]))
    return al(s),pr,iv
Q={}
with T(32) as ex:
    for i,(s,p,v) in enumerate(ex.map(one,fs)):
        if s not in Q or len(p)>len(Q[s][0]):Q[s]=(p,v)
        if i%100==0:print(i,flush=True)
pickle.dump(Q,open("prem1h.pkl","wb"));print("fini",len(Q))
