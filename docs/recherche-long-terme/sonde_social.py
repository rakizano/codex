"""Sonde en lecture seule : quelles sources sociales gratuites répondent, et avec des messages datés ?"""
import json,re,time,urllib.error,urllib.request
def get(u,h=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 (compatible; research)","Accept":"*/*",**(h or {})}),timeout=20) as r:return r.status,r.read().decode("utf8","replace")
    except urllib.error.HTTPError as e:return e.code,e.read()[:150].decode("utf8","replace")
    except Exception as e:return 0,repr(e)[:150]
M="FryQiSLqU7NfPvpQJRiYrVuvRRW66uB4FLorrKmjpump"
U={"pumpfun fiche":f"https://frontend-api-v3.pump.fun/coins/{M}","pumpfun commentaires":f"https://frontend-api-v3.pump.fun/replies/{M}?limit=5&offset=0&reverseOrder=true",
"pumpfun lives":"https://frontend-api-v3.pump.fun/coins/currently-live?offset=0&limit=3&sort=currently_live&order=DESC&includeNsfw=false",
"4chan biz":"https://a.4cdn.org/biz/catalog.json","4chan archives":"https://warosu.org/biz/?task=search&ghost=yes&search_text=pump.fun",
"bluesky recherche":"https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=pump.fun&limit=5","bluesky public":"https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=pump.fun&limit=5",
"stocktwits":"https://api.stocktwits.com/api/2/streams/symbol/BONK.X.json","reddit":"https://www.reddit.com/r/solana/new.json?limit=3","reddit rss":"https://www.reddit.com/r/CryptoMoonShots/new/.rss?limit=3",
"telegram canal":"https://t.me/s/solana","youtube rss":"https://www.youtube.com/feeds/videos.xml?channel_id=UCX6OQ3DkcsbYNE6H8uQQuVA",
"farcaster":"https://api.warpcast.com/v2/search-casts?q=pump.fun&limit=3","coingecko tendances":"https://api.coingecko.com/api/v3/search/trending",
"wikipedia vues":"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Dogecoin/daily/20261201/20261205","gdelt":"https://api.gdeltproject.org/api/v2/doc/doc?query=memecoin&mode=artlist&maxrecords=3&format=json"}
for n,u in U.items():
    c,t=get(u);print("fenêtre",n,c,len(t),"|",re.sub(r"\s+"," ",t[:420]));time.sleep(.5)
