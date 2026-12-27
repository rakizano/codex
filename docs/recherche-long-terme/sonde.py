import json,time,urllib.request,urllib.error
N=int(time.time()*1000);O=N-1000*86400000;D=86400000
U={"bitget p1":"https://api.bitget.com/api/v2/mix/market/history-fund-rate?symbol=BTCUSDT&productType=usdt-futures&pageSize=100&pageNo=1",
"bitget p30":"https://api.bitget.com/api/v2/mix/market/history-fund-rate?symbol=BTCUSDT&productType=usdt-futures&pageSize=100&pageNo=30",
"bitget bougies":f"https://api.bitget.com/api/v2/mix/market/history-candles?symbol=BTCUSDT&productType=usdt-futures&granularity=1Dutc&limit=200&endTime={O}",
"kucoin":f"https://api-futures.kucoin.com/api/v1/contract/funding-rates?symbol=XBTUSDTM&from={O}&to={O+30*D}",
"kucoin bougies":f"https://api-futures.kucoin.com/api/v1/kline/query?symbol=XBTUSDTM&granularity=1440&from={O}&to={O+200*D}",
"mexc p1":"https://contract.mexc.com/api/v1/contract/funding_rate/history?symbol=BTC_USDT&page_num=1&page_size=1000",
"mexc p3":"https://contract.mexc.com/api/v1/contract/funding_rate/history?symbol=BTC_USDT&page_num=3&page_size=1000",
"mexc bougies":f"https://contract.mexc.com/api/v1/contract/kline/BTC_USDT?interval=Day1&start={O//1000}&end={(O+200*D)//1000}",
"kucoin retiré":f"https://api-futures.kucoin.com/api/v1/contract/funding-rates?symbol=MATICUSDTM&from={O}&to={O+30*D}",
"mexc retiré":"https://contract.mexc.com/api/v1/contract/funding_rate/history?symbol=MATIC_USDT&page_num=1&page_size=100",
"bitget retiré":"https://api.bitget.com/api/v2/mix/market/history-fund-rate?symbol=MATICUSDT&productType=usdt-futures&pageSize=100&pageNo=1"}
for n,u in U.items():
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research"}),timeout=20) as r:t=r.read().decode()
        j=json.loads(t);d=j.get("data");c=len(d) if isinstance(d,list) else {k:(len(v) if hasattr(v,"__len__") else v) for k,v in d.items()} if isinstance(d,dict) else d
        print("fenêtre",n,"|",c,"|",t[:170].replace("\n"," "),"...",t[-110:].replace("\n"," "))
    except urllib.error.HTTPError as e:print("fenêtre",n,e.code,e.read()[:150])
    except Exception as e:print("fenêtre",n,repr(e)[:120])
