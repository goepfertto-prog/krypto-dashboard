import requests,lzma,struct,time,datetime as dt,numpy as np
UA={'User-Agent':'Mozilla/5.0'}; S=requests.Session(); S.headers.update(UA)
PKT={'XAUUSD':1e3,'USATECHIDXUSD':1e3,'USA500IDXUSD':1e3,'BTCUSD':10,'ETHUSD':10,'EURUSD':1e5}
def stunde(sym,t,versuche=6,pause=2.):
    """Ticks einer Stunde (UTC): Array [ms, ask, bid]"""
    u=f'https://datafeed.dukascopy.com/datafeed/{sym}/{t.year}/{t.month-1:02d}/{t.day:02d}/{t.hour:02d}h_ticks.bi5'
    for n in range(versuche):
        try:
            r=S.get(u,timeout=30)
            if r.status_code==200:
                if not r.content: return np.zeros((0,3))
                x=np.frombuffer(lzma.decompress(r.content),dtype=np.dtype([('ms','>u4'),('a','>u4'),('b','>u4'),('va','>f4'),('vb','>f4')])); return np.c_[x['ms'].astype(float),x['a']/PKT[sym],x['b']/PKT[sym]]
            if r.status_code==404: return np.zeros((0,3))
        except Exception: S.close()
        time.sleep(pause*(n+1))
    return None
if __name__=='__main__':
    for sym in ('USATECHIDXUSD','USA500IDXUSD','XAUUSD','BTCUSD'):
        for t in (dt.datetime(2026,12,24,6),dt.datetime(2023,4,12,14),dt.datetime(2012,5,9,6)):
            t0=time.time(); x=stunde(sym,t); print(sym,t,None if x is None else (len(x),x[0].tolist() if len(x) else '', 'Spread Median',round(float(np.median(x[:,1]-x[:,2])),3) if len(x) else ''),round(time.time()-t0,1),'s',flush=True); time.sleep(2)
