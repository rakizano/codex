"""Mentions publiques datées des jetons (adresse exacte), en lecture seule et à débit lent."""
import datetime as dt,html,json,re,time,urllib.error,urllib.parse,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
def get(u):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (compatible; research)"}),timeout=25) as r:return r.read().decode("utf8","replace")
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
    for m,_ in J:out[m]=f(m);time.sleep(d)
    return n,out
with ThreadPoolExecutor(3) as ex:R=dict(ex.map(run,[("bluesky",bsky,.4),("farcaster",cast,.6),("4chan",chan,1.2)]))
for n,o in R.items():
    b=[sum(x<int(t) for x in (o[m] or [])) for m,t in J];print("fenêtre",n,"illisibles",sum(v is None for v in o.values()),"jetons mentionnés un jour",sum(bool(v) for v in o.values()),"avant l'audit",sum(x>0 for x in b))
    print("AVANT",n,json.dumps({m[:8]:x for (m,_),x in zip(J,b) if x},separators=(",",":")))
