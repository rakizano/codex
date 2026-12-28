import re,httpx,io,zipfile,json,pickle,time,sys
from concurrent.futures import ThreadPoolExecutor as T
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
c=httpx.Client(timeout=30,limits=httpx.Limits(max_connections=40))
def get(u,**k):
    for i in range(5):
        try:
            r=c.get(u,**k)
            if r.status_code==200:return r
            if r.status_code==404:return None
        except httpx.HTTPError:pass
        time.sleep(1+i)
def ls(prefix,delim=""):
    out,m=[], ""
    while True:
        t=get(B,params={"prefix":prefix,"marker":m,**({"delimiter":"/"} if delim else {})}).text
        k=re.findall(r"<CommonPrefixes><Prefix>([^<]+)",t) if delim else re.findall(r"<Key>([^<]+)</Key>",t)
        out+=k
        if "<IsTruncated>true" not in t or not k:return out
        m=k[-1]
syms=[p.split("/")[-2] for p in ls("data/spot/monthly/klines/",1)]
syms=[s for s in syms if s.endswith("USDT") and not re.search(r"(UP|DOWN|BULL|BEAR)USDT$",s) or s in("JUPUSDT","SYRUPUSDT")]
print(len(syms),"paires",flush=True)
def one(s):
    rows={}
    for k in ls(f"data/spot/monthly/klines/{s}/1d/"):
        if not k.endswith(".zip"):continue
        r=get(f"{B}/{k}")
        if not r:continue
        for l in zipfile.ZipFile(io.BytesIO(r.content)).read(zipfile.ZipFile(io.BytesIO(r.content)).namelist()[0]).decode().splitlines():
            f=l.split(",")
            if not f[0].isdigit():continue
            t=int(f[0]);t=t//1000 if t>10**14 else t
            rows[t//86400000]=tuple(map(float,(f[1],f[2],f[3],f[4],f[7])))
    return s,rows
D={};t0=time.time()
with T(32) as ex:
    for i,(s,r) in enumerate(ex.map(one,syms)):
        D[s]=r
        if i%50==0:print(i,round(time.time()-t0),flush=True)
pickle.dump(D,open("daily.pkl","wb"));print("fini",len(D),sum(map(len,D.values())))
