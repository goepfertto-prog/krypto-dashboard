from echt import *
D={b:pd.read_pickle(B+f'data/binance/1d/{b}USDT.pkl') for b in ('BTC','ETH')}; Y=pd.read_pickle(B+'data/yahoo_btc.pkl'); lang=pd.concat([Y.c[Y.index<D['BTC'].index[0]],D['BTC'].c]); an={b:krypto_an(D[b].c,lang) for b in D}
def zwei(**kw):
    R=[];T=[]
    for b in ('BTC','ETH'): t,r=lauf(b,schnitt_signale(an[b]['2017-10':]),'2018-01-01','2026-11-29',wochenende=True,fin=None,**kw); R.append(r); T.append(t)
    i=R[0].index.intersection(R[1].index); return pd.concat(T),(R[0].reindex(i).fillna(0)+R[1].reindex(i).fillna(0))/2
if __name__=='__main__':
    for nm,kw in (('Schlusskurs 00:00 UTC (01/02 Uhr Berlin)',dict(std=2.)),('07:00 Berlin',dict()),('09:00',dict(std=9.)),('12:00',dict(std=12.)),('18:00',dict(std=18.)),('21:00',dict(std=21.)),('1 Tag spaeter 07:00',dict(versatz=2)),('2 Tage spaeter 07:00',dict(versatz=3)),('07:00 mit Notstop 20 %',dict(stop=.20,slip=1e-3)),('07:00 mit Notstop 15 %',dict(stop=.15,slip=1e-3)),('07:00 mit Notstop 10 %',dict(stop=.10,slip=1e-3))):
        T,R=zwei(kosten=.0028,**kw); zeig('Krypto '+nm,T,R,365); 
        if nm in('07:00 Berlin','07:00 mit Notstop 20 %'): print('    ab 2022',bilanz(R['2022':],365),'| je Jahr',{int(y):round(((1+v).prod()-1)*100) for y,v in R.groupby(R.index.year)},'| Stops',[(str(a.date()),str(b.date()),round(n*100,1)) for a,b,n in zip(T.ein[T.stop],T.aus[T.stop],T.netto[T.stop])])
