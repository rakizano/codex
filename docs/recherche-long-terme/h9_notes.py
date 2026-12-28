"""H9 : mesures dev / bundle / wallets, connues au moment de la décision. A lancer dans le dossier de travail (h9/, pf/, pa8/)."""
import duckdb,pandas as pd,numpy as np,os,sys
J=86400;NOMS=["dev_lances","dev_migres","dev_part_migres","dev_sort_median","dev_mise","dev_vendu","dev_tient",
 "bun_part","bun_vendu","bun_n","bun_non_rond","copie_suite","acheteurs",
 "bon_n","bon_part","bon_vendu","farm_n","farm_part","farm_vendu","dorm_n","dorm_part","dorm_vendu","connus_n","gain_median"]
def con():
    c=duckdb.connect("h9/h9.duckdb");c.execute("SET memory_limit='9GB'");c.execute("SET threads=4");c.execute("SET temp_directory='h9/tmp'");c.execute("SET preserve_insertion_order=false");return c
def prepare():
    c=con();c.execute("CREATE OR REPLACE TABLE grad AS SELECT DISTINCT ON(mh) mh,pool,t0 FROM 'h9/grad.parquet' ORDER BY mh,t0")
    c.execute("CREATE OR REPLACE TABLE crea AS SELECT * FROM 'h9/crea.parquet'")
    c.execute("CREATE OR REPLACE TABLE sw AS SELECT mh,u,c,sum(bs)bs,sum(ss)ss,sum(bq)bq,sum(sq)sq FROM 'h9/swap_*.parquet' GROUP BY ALL")
    c.execute("CREATE OR REPLACE TABLE brut AS SELECT b.*,row_number() OVER() rn FROM 'h9/brut_*.parquet' b")
    c.execute("CREATE OR REPLACE TABLE rel AS SELECT DISTINCT u FROM(SELECT u FROM brut JOIN grad USING(mh) WHERE t0>=1788134400 UNION ALL SELECT u FROM sw JOIN grad USING(mh) WHERE t0>=1788134400)")
    # flux par jeton et wallet, un enregistrement par fichier (12 h) ou tranche de 15 min, daté de sa FIN : filtrable à n'importe quelle date
    c.execute("""CREATE OR REPLACE TABLE flux AS SELECT u,mh,t0 a,t1 z,bs,ss FROM 'h9/trade_*.parquet' SEMI JOIN rel USING(u)
     UNION ALL SELECT u,mh,g.t0+c*900 a,g.t0+c*900+900 z,bs,ss FROM sw JOIN grad g USING(mh) SEMI JOIN rel USING(u)""")
    for t in("grad","crea","sw","brut","rel","flux"):print(t,c.execute(f"SELECT count(*) FROM {t}").fetchone()[0],flush=True)
def sorts():
    """Prix 4 h après migration / prix de la 1re minute, par jeton migré."""
    from h6 import load
    o=[]
    for d in("pa8","pf"):
        x=load(d);g=pd.read_pickle(f"{d}/grad.pkl");g["t0"]=g.block_time.astype("datetime64[ns, UTC]").astype("int64")//10**9;D=set().union(*[set(z.pool) for z in(pd.read_pickle(f"{d}/{f}") for f in sorted(os.listdir(d)) if f.startswith("swap_")) if len(z)])
        g=g[g.pool.isin(D)].sort_values("t0");assert len(g)>=x["n"];g=g.iloc[:x["n"]] if len(g)>x["n"] else g
        assert (g.t0.to_numpy()==x["t0"]).all();o.append(pd.DataFrame({"pool":g.pool.to_numpy(),"r":x["L"][:,239]/x["L"][:,0]}))
    pd.concat(o).to_parquet("h9/sorts.parquet")
def mesures(dec,c,coupe=False):
    """dec : pool, t (instant de décision), k (tranches de 15 min complètes). coupe=True : efface physiquement tout ce qui suit la décision."""
    c.register("dec_",dec.assign(d=dec.t//J));c.execute("CREATE OR REPLACE TEMP TABLE q AS SELECT row_number() OVER(ORDER BY p.t,p.pool) i,p.*,g.mh,g.t0,cr.dev,cr.sig,cr.tc,cr.slot s0 FROM dec_ p JOIN grad g USING(pool) JOIN crea cr USING(mh)")
    out=[]
    for (d,) in c.execute("SELECT DISTINCT d FROM q ORDER BY d").fetchall():
        d=int(d);X0=d*J;fl,br,sw,gr="flux","brut","sw","grad"
        if coupe:  # copies où tout ce qui suit la décision la plus tardive du jour (ou 0 h UTC pour les notes) est physiquement effacé
            m=c.execute(f"SELECT max(t) FROM q WHERE d={d}").fetchone()[0]
            c.execute(f"CREATE OR REPLACE TEMP TABLE flc AS SELECT * FROM flux WHERE z<{X0}");c.execute(f"CREATE OR REPLACE TEMP TABLE grc AS SELECT * FROM grad WHERE t0<{X0}");fl,gr="flc","grc"
            c.execute(f"CREATE OR REPLACE TEMP TABLE brc AS SELECT * FROM brut WHERE t<={m}");c.execute(f"CREATE OR REPLACE TEMP TABLE swc AS SELECT s.* FROM sw s JOIN grad g USING(mh) WHERE g.t0+s.c*900+900<={m}");br,sw="brc","swc"
        c.execute(f"CREATE OR REPLACE TEMP TABLE qd AS SELECT * FROM q WHERE d={d}")
        c.execute(f"""CREATE OR REPLACE TEMP TABLE pos AS SELECT i,u,sum(bs)bs,sum(ss)ss,sum(bq)bq,sum(sq)sq,max(bun)bun,max(cur)cur FROM(
          SELECT i,b.u,CASE WHEN b.b THEN s ELSE 0 END bs,CASE WHEN b.b THEN 0 ELSE s END ss,CASE WHEN b.b THEN q ELSE 0 END bq,CASE WHEN b.b THEN 0 ELSE q END sq,(b.b AND b.slot<=s0+2)::INT bun,1 cur FROM qd JOIN {br} b USING(mh) WHERE b.t<=qd.t
          UNION ALL SELECT i,s.u,bs,ss,bq,sq,0,0 FROM qd JOIN {sw} s USING(mh) WHERE s.c<qd.k) GROUP BY i,u""")
        # jeton clos à la date X0 : migré depuis plus de 4 h, ou créé depuis plus de 24 h sans avoir migré à cette date
        c.execute(f"""CREATE OR REPLACE TEMP TABLE no AS WITH p AS(SELECT DISTINCT u FROM pos),
          x AS(SELECT u,mh,min(a)a,sum(bs)bs,sum(ss)ss FROM {fl} SEMI JOIN p USING(u) WHERE z<{X0} GROUP BY u,mh),
          y AS(SELECT x.*,CASE WHEN g.t0 IS NOT NULL THEN g.t0+14400<{X0} ELSE coalesce(cr.tc,x.a)<{X0}-{J} END clos FROM x LEFT JOIN(SELECT * FROM {gr} WHERE t0<{X0})g USING(mh) LEFT JOIN crea cr USING(mh) WHERE bs>0),
          f AS(SELECT u,count(*)n,sum((ss>bs)::INT)w,sum(ss-bs)g,max(ss-bs)mx FROM y WHERE clos GROUP BY u),
          a AS(SELECT u,count(*)n,count(DISTINCT a//{J})j,max(a//{J})der FROM y GROUP BY u)
          SELECT u,coalesce(f.n,0)n,g,(coalesce(f.n,0)>=10 AND w>=.4*f.n AND g>=5 AND g-mx>0 AND a.n<=50*a.j)::INT bon,coalesce(a.n>100*a.j,false)::INT farm,coalesce(a.der<={d}-14,false)::INT dorm FROM p LEFT JOIN f USING(u) LEFT JOIN a USING(u)""")
        cl=",".join(f"count(*) FILTER({k}=1 AND bs>0){n}_n,coalesce(sum(bs) FILTER({k}=1),0)/nullif(sum(bs),0){n}_part,count(*) FILTER({k}=1 AND bs>0 AND sq>=.5*bq)/nullif(count(*) FILTER({k}=1 AND bs>0),0){n}_vendu" for k,n in(("bon","bon"),("farm","farm"),("dorm","dorm")))
        A=c.execute(f"""SELECT i,sum(bq) FILTER(bun=1)/1e9 bun_part,sum(least(sq,bq)) FILTER(bun=1)/nullif(sum(bq) FILTER(bun=1),0) bun_vendu,count(*) FILTER(bun=1) bun_n,count(*) FILTER(bs>0) acheteurs,{cl},
          count(*) FILTER(no.n>=5 AND bs>0) connus_n,median(g) FILTER(no.n>=5 AND bs>0) gain_median FROM pos JOIN no USING(u) GROUP BY i""").df()
        B=c.execute("""SELECT i,sum(bs) dev_mise_,sum(least(sq,bq))/nullif(sum(bq),0) dev_vendu,greatest(sum(bq)-sum(sq),0)/1e9 dev_tient FROM pos JOIN qd USING(i) WHERE u=dev OR u=sig GROUP BY i""").df()
        M=c.execute(f"SELECT i,sum(s) dev_mise FROM qd JOIN {br} b USING(mh) WHERE b.b AND b.slot=s0 AND(b.u=dev OR b.u=sig) GROUP BY i").df()
        R=c.execute(f"""SELECT i,avg((abs(s*1.0125-round(s*1.0125,2))>2e-4 AND abs(s-round(s,2))>2e-4)::INT) bun_non_rond FROM qd JOIN {br} b USING(mh) WHERE b.b AND b.slot<=s0+2 GROUP BY i""").df()
        S=c.execute(f"""WITH a AS(SELECT i,s,row_number() OVER(PARTITION BY i ORDER BY b.slot,b.ix,b.rn) r FROM qd JOIN {br} b USING(mh) WHERE b.b AND s>=.05),e AS(SELECT i,r,r-row_number() OVER(PARTITION BY i,round(s,3) ORDER BY r) z,round(s,3) m FROM a WHERE r<=300)
          SELECT i,max(n) copie_suite FROM(SELECT i,count(*)n FROM e GROUP BY i,z,m) GROUP BY i""").df()
        D=c.execute(f"""WITH v AS(SELECT DISTINCT dev FROM qd),h AS(SELECT cr.dev,cr.mh,g.t0,s.r FROM crea cr SEMI JOIN v ON v.dev=cr.dev LEFT JOIN {gr} g ON g.mh=cr.mh AND g.t0+14400<{d*J} LEFT JOIN 'h9/sorts.parquet' s ON s.pool=g.pool WHERE cr.tc<{d*J})
          SELECT i,coalesce(x.l,0) dev_lances,coalesce(x.m,0) dev_migres,x.m/x.l dev_part_migres,x.o dev_sort_median FROM qd LEFT JOIN(SELECT dev,count(*)l,count(t0)m,median(r)o FROM h GROUP BY dev)x USING(dev)""").df()
        X=c.execute("SELECT i,pool FROM qd").df()
        for y in(A,B,M,R,S,D):X=X.merge(y,on="i",how="left")
        out.append(X)
    return pd.concat(out).set_index("pool")[NOMS]
if __name__=="__main__":
    prepare();sorts()
