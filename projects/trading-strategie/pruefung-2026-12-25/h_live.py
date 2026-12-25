import requests,pandas as pd,numpy as np,json
UA={'User-Agent':'Mozilla/5.0'}
def y(s,r='6mo',i='1d'):
    j=requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{s}',headers=UA,timeout=30,params=dict(interval=i,range=r,events='div,split')).json()['chart']['result'][0]; q=j['indicators']['quote'][0]; ac=(j['indicators'].get('adjclose') or [{}])[0].get('adjclose') or q['close']; d=pd.DataFrame({k[0]:q[k] for k in('open','high','low','close')}|{'ac':ac},index=pd.to_datetime(j['timestamp'],unit='s',utc=True)); d.columns=['o','h','l','c','ac']; return d.dropna(),j.get('events',{}),j['meta']
g,eg,_=y('GDX','2y'); l,el,_=y('GLD','2y'); D=lambda d:d.set_axis(pd.DatetimeIndex(d.index.tz_convert('America/New_York').date))
g,l=D(g),D(l); print('GDX Dividenden',[(str(pd.to_datetime(v['date'],unit='s').date()),v['amount']) for v in eg.get('dividends',{}).values()]); print('GDX letzte Tage\n',g.tail(6).round(3).to_string()); print('GLD\n',l.tail(4).round(2).to_string())
for nm,a in (('bereinigt',g.ac),('unbereinigt',g.c)):
    q=(a/l.ac.reindex(a.index)).dropna(); m=q.rolling(50).mean(); on=(q>m); w=on.astype(int).diff(); print(nm,'letzte Verhaeltnisse',(q/m-1).tail(8).mul(100).round(2).to_dict(),'| an seit',str(on[::-1][~on[::-1]].index[0].date()) if (~on).any() else '','(letzter Tag aus)')
for s in ('GC=F','XAUUSD=X','MGC=F','PAXG-USD','XAUT-USD'):
    try: d,_,m=y(s,'5d','1h'); print(s,'letzter',round(d.c.iloc[-1],1),d.index[-1],m.get('instrumentType'),m.get('shortName'))
    except Exception as e: print(s,type(e).__name__,str(e)[:60])
for u in ('https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD','https://api.gold-api.com/price/XAU'):
    try: r=requests.get(u,headers=UA,timeout=20); print(u[:50],r.status_code,r.text[:300])
    except Exception as e: print(u[:50],type(e).__name__)
r=requests.get('https://data-api.binance.vision/api/v3/klines',params=dict(symbol='PAXGUSDT',interval='1h',limit=3),timeout=20); print('PAXG Binance',r.status_code,r.text[:200])
