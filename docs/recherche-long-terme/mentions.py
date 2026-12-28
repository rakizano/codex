"""Mentions publiques datées des jetons (adresse exacte), en lecture seule et à débit lent."""
import datetime as dt,html,json,re,time,urllib.error,urllib.parse,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
def get(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (compatible; research)"}),timeout=15) as r:return r.read().decode("utf8","replace")
        except urllib.error.HTTPError as e:
            if e.code in(400,404):return ""
        except Exception:pass
        time.sleep(4*(i+1))
    return None
J=[l.split() for l in Path(__file__).with_name("jetons.txt").read_text().splitlines()]
def bsky(m):
    t=get("https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?limit=100&q="+m);
    return None if t is None else [int(dt.datetime.fromisoformat(p["indexedAt"].replace("Z","+00:00")).timestamp()) for p in (json.loads(t or "{}").get("posts") or [])]
def cast(m):
    t=get("https://api.warpcast.com/v2/search-casts?limit=50&q="+m)
    return None if t is None else [c["timestamp"]//1000 for c in (json.loads(t or "{}").get("result") or {}).get("casts",[]) if m in json.dumps(c)]
def chan(m):
    t=get("https://warosu.org/biz/?task=search&ghost=yes&search_text="+m)
    return None if t is None else [int(x)//1000 for x in re.findall(r'class="posttime" title="(\d{13})"',t)]
def run(a):
    n,f,d=a;out={}
    fin=time.time()+720
    for m,_ in J:
        if time.time()>fin:break
        out[m]=f(m);time.sleep(d)
    b={m[:8]:sum(x<int(t) for x in out[m]) for m,t in J if out.get(m)}
    print("fenêtre",n,"consultés",len(out),"illisibles",sum(v is None for v in out.values()),"mentionnés un jour",sum(bool(v) for v in out.values()),"avant l'audit",sum(x>0 for x in b.values()),round(720-fin+time.time()),"s",flush=True)
    print("LUS",n,json.dumps([m[:8] for m in out if out[m] is not None],separators=(",",":")),flush=True)
    print("AVANT",n,json.dumps({k:x for k,x in b.items() if x},separators=(",",":")),flush=True)
with ThreadPoolExecutor(3) as ex:list(ex.map(run,[("bluesky",bsky,.3),("farcaster",cast,.4),("4chan",chan,.8)]))
