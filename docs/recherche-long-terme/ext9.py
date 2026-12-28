"""H9 : extraction dev / bundle / wallets. Usage : ext9.py courbe|swap <dossier de sortie>. Reprise automatique."""
import pyarrow.parquet as pq,pyarrow as pa,pyarrow.compute as pc,fsspec,time,json,urllib.request,sys,os,pandas as pd,numpy as np
from multiprocessing import Pool
A="https://huggingface.co/api/datasets/Slinky21/Pumpfun_v2_dataset/tree/main/p01_2026-08_to_2026-11?recursive=true&limit=1000"
B="https://huggingface.co/datasets/Slinky21/Pumpfun_v2_dataset/resolve/main/"
SOL="So11111111111111111111111111111111111111112";H=240
MODE,O=sys.argv[1],sys.argv[2]
def fs():return fsspec.filesystem("http",client_kwargs={"trust_env":True})
def ouvre(p):return pq.ParquetFile(fs().open(B+p,block_size=2**23,cache_type="readahead"))
hs=lambda s:pd.util.hash_array(s.to_numpy(object))
sec=lambda s:s.astype("datetime64[ns, UTC]").astype("int64")//10**9
def groupes(p,cols):
    f=ouvre(p)
    for i in range(f.num_row_groups):
        for a in range(6):
            try:x=f.read_row_group(i,columns=cols);break
            except Exception as e:
                err=e;time.sleep(2*(a+1))
                try:f=ouvre(p)
                except Exception:pass
        else:raise err
        yield x
def ecrit(d,out):d.to_parquet(out+".tmp",index=False);os.replace(out+".tmp",out)
def courbe(p):
    out=f"{O}/"+p.split("/")[-1]
    if os.path.exists(out):return "déjà"
    G=set(pd.read_parquet(f"{O}/grad.parquet",columns=["mh"]).mh);agg=[];raw=[]
    for x in groupes(p,["block_time","slot","tx_index","mint","trade_user","ix_name","sol_amount","token_amount"]):
        d=x.to_pandas();d=pd.DataFrame({"mh":hs(d.mint),"u":hs(d.trade_user),"t":sec(d.block_time),"slot":d.slot,"ix":d.tx_index.fillna(-1).astype("int32"),"b":d.ix_name.str.startswith("buy"),"s":(d.sol_amount/1e9).astype("float32"),"q":(d.token_amount/1e6).astype("float32")})
        raw.append(d[d.mh.isin(G)]);b=d.b.to_numpy()
        agg.append(d.assign(bs=np.where(b,d.s,0),ss=np.where(b,0,d.s),bq=np.where(b,d.q,0),sq=np.where(b,0,d.q)).groupby(["mh","u"],sort=False).agg(t0=("t","min"),t1=("t","max"),bs=("bs","sum"),ss=("ss","sum"),bq=("bq","sum"),sq=("sq","sum"),n=("t","size")).reset_index())
    ecrit(pd.concat(raw),out.replace("trade_","brut_"));ecrit(pd.concat(agg),out);return "ok"
def swap(p):
    out=f"{O}/"+p.split("/")[-1]
    if os.path.exists(out):return "déjà"
    g=pd.read_parquet(f"{O}/grad.parquet");pools=pa.array(g.pool);t0=dict(zip(g.pool,g.t0));mh=dict(zip(g.pool,g.mh));parts=[]
    for x in groupes(p,["block_time","trader","pool","input_mint","output_mint","input_amount","output_amount"]):
        x=x.filter(pc.is_in(x["pool"],pools))
        if not x.num_rows:continue
        d=x.to_pandas();t=sec(d.block_time)-d.pool.map(t0);b=(d.input_mint==SOL);k=(b|(d.output_mint==SOL))&(t>=0)&(t<H*60);d,t,b=d[k],t[k],b[k].to_numpy()
        if not len(d):continue
        i,o=d.input_amount.to_numpy(float),d.output_amount.to_numpy(float)
        z=pd.DataFrame({"mh":d.pool.map(mh).astype("uint64").to_numpy(),"u":hs(d.trader),"c":(t//900).astype("int8").to_numpy(),"bs":np.where(b,i,0)/1e9,"ss":np.where(b,0,o)/1e9,"bq":np.where(b,o,0)/1e6,"sq":np.where(b,0,i)/1e6})
        parts.append(z.groupby(["mh","u","c"],sort=False).sum().astype("float32").reset_index())
    d=pd.concat(parts).groupby(["mh","u","c"],sort=False).sum().reset_index() if parts else pd.DataFrame(columns=["mh","u","c","bs","ss","bq","sq"])
    ecrit(d,out);return "ok"
def go(p):
    for k in range(4):
        try:return p.split("/")[-1],{"courbe":courbe,"swap":swap}[MODE](p)
        except Exception as e:err=repr(e)[:120];time.sleep(5)
    return p.split("/")[-1],"ECHEC "+err
if __name__=="__main__":
    F=sorted((f["path"] for f in json.load(urllib.request.urlopen(A)) if f["type"]=="file" and f["path"].endswith(".parquet")),key=lambda f:f.split("_")[-1])
    if not os.path.exists(f"{O}/crea.parquet"):
        lit=lambda k,c:pd.concat([pa.concat_tables(list(groupes(f,c))).to_pandas() for f in F if f"/{k}/" in f])
        g=lit("graduate",["block_time","mint","pool","sol_amount"]);g=g[g.sol_amount>50e9].drop_duplicates("pool");g["mh"]=hs(g.mint);g["t0"]=sec(g.block_time);ecrit(g[["mint","pool","mh","t0"]],f"{O}/grad.parquet")
        c=lit("create",["block_time","slot","mint","creator","tx_signer","token_total_supply"]).drop_duplicates("mint")
        ecrit(pd.DataFrame({"mh":hs(c.mint),"dev":hs(c.creator),"sig":hs(c.tx_signer),"tc":sec(c.block_time),"slot":c.slot}),f"{O}/crea.parquet");print("créations",len(c),"migrés",len(g),flush=True)
    L=[f for f in F if f"/{'trade' if MODE=='courbe' else 'swap'}/" in f];t=time.time()
    with Pool(4 if MODE=="courbe" else 3,maxtasksperchild=1) as P:
        for i,r in enumerate(P.imap_unordered(go,L)):print(i+1,"/",len(L),*r,round(time.time()-t),flush=True)
