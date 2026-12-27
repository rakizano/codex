import pyarrow.parquet as pq,pyarrow as pa,fsspec,time,json,urllib.request,sys,os,pandas as pd,numpy as np
from multiprocessing import Pool
A="https://huggingface.co/api/datasets/Slinky21/Pumpfun_v2_dataset/tree/main/p01_2026-08_to_2026-11?recursive=true&limit=1000"
B="https://huggingface.co/datasets/Slinky21/Pumpfun_v2_dataset/resolve/main/"
H=240
def fs():return fsspec.filesystem("http",client_kwargs={"trust_env":True})
files=[f["path"] for f in json.load(urllib.request.urlopen(A)) if f["type"]=="file"]
files=[f for f in files if any(d in f for d in("2026-09_","2026-10_"))]
def rd(p,cols):
    for k in range(5):
        try:return pq.ParquetFile(fs().open(B+p,block_size=2**22)).read(columns=cols).to_pandas()
        except Exception as e:err=e;time.sleep(3*(k+1))
    raise err
def grads():
    if os.path.exists("pf/grad.pkl"):return pd.read_pickle("pf/grad.pkl")
    g=pd.concat([rd(f,["block_time","mint","pool","sol_amount"]) for f in files if "/graduate/" in f])
    g=g[g.sol_amount>50e9].drop_duplicates("pool").sort_values("block_time");g.to_pickle("pf/grad.pkl");return g
SOL="So11111111111111111111111111111111111111112"
def one(p):
    out="pf/"+p.split("/")[-1].replace(".parquet",".pkl")
    if os.path.exists(out):return out
    g=pd.read_pickle("pf/grad.pkl");t0=dict(zip(g.pool,g.block_time.astype("datetime64[ns, UTC]").astype("int64")//10**9));pools=pa.array(list(t0));names=np.array(list(t0),object);idx={q:i for i,q in enumerate(t0)}
    import pyarrow.compute as pc
    for k in range(6):
        try:
            f=pq.ParquetFile(fs().open(B+p,block_size=2**23,cache_type="readahead"));parts=[]
            for i in range(f.num_row_groups):
                for a in range(4):
                    try:x=f.read_row_group(i,columns=["block_time","trader","pool","input_mint","output_mint","input_amount","output_amount"]);break
                    except Exception:
                        time.sleep(2*(a+1));f=pq.ParquetFile(fs().open(B+p,block_size=2**23,cache_type="readahead"))
                else:raise RuntimeError("lecture")
                x=x.filter(pc.is_in(x["pool"],pools))
                if x.num_rows:
                    d=x.to_pandas();d["trader"]=pd.util.hash_array(d.trader.to_numpy(object));d["b"]=(d.input_mint==SOL);d=d[d.b|(d.output_mint==SOL)].copy();d["t"]=d.block_time.astype("datetime64[ns, UTC]").astype("int64")//10**9-d.pool.map(t0)
                    d=d[(d.t>=0)&(d.t<H*60)]
                    d["pool"]=d.pool.map(idx).astype("int32")
                    if len(d):parts.append(d[["trader","pool","input_amount","output_amount","t","b"]])
            break
        except Exception as e:print("reprise",p[-24:],repr(e)[:80],flush=True);time.sleep(5)
    else:return "ECHEC "+p
    if not parts:pd.DataFrame().to_pickle(out);return out
    d=pd.concat(parts);b=d.b.to_numpy()
    inp=d.input_amount.astype(float).to_numpy();o=d.output_amount.astype(float).to_numpy()
    s=np.where(b,inp,o)/1e9;q=np.where(b,o,inp)/1e6;d=d.assign(m=(d.t//60).astype("int16"),b=b,s=s,q=q);d=d[(d.q>0)&(d.s>0)]
    big=d[d.s>=.01].copy();big["px"]=big.s/big.q;big["r"]=big.t%60>=0
    k=["pool","m"];G=big.groupby(k)
    r=pd.DataFrame({"last":G.px.last(),"lo":G.px.quantile(.05),"hi":G.px.quantile(.95),"sol":G.s.sum(),"tok":G.q.sum()})
    y=big[big.b].groupby(k);z=big[~big.b].groupby(k)
    r["bs"]=y.s.sum();r["nb"]=y.size();r["ub"]=y.trader.nunique();r["mb"]=y.s.max();r["ss"]=z.s.sum();r["ns"]=z.size();r["us"]=z.trader.nunique()
    r.fillna({c:0 for c in("bs","nb","ub","mb","ss","ns","us")}).reset_index().assign(pool=lambda z:names[z.pool.to_numpy()]).to_pickle(out+".tmp");os.replace(out+".tmp",out);return out
if __name__=="__main__":
    g=grads();print("diplômés",len(g),g.block_time.min(),g.block_time.max(),flush=True)
    sw=sorted((f for f in files if "/swap/" in f),key=lambda f:f.split("_")[-1]);print(len(sw),flush=True);t=time.time()
    with Pool(3,maxtasksperchild=1) as P:
        for i,o in enumerate(P.imap(one,sw)):print(i,o,round(time.time()-t),flush=True)
