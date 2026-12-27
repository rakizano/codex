from bt import *
print(N,"paires, jusqu'au",dates[-1],"memes",[b for b in base if b in MEME])
for k,w in [("garder BTC",hold(btc)),*strategies().items()]:
    r,tv=run(w);a,b=st(r,*P["CONSTR"]),st(r,*P["VALID"])
    print(f"{k:14s} CONSTR {f(a)} | VALID {f(b)} | min Sh {min(a['sh'],b['sh']):+.2f} rotation/an {tv[P['CONSTR'][0]:P['VALID'][1]].mean()*365:.0f}")
