"""E5: Nachbar-Einstellungen in echter Ausfuehrung"""
from echt import *; import b1_nasdaq as N,b1_krypto as K; from regeln import *
f=lambda x,a=252:x.mean()/x.std()*a**.5
for p,e in (('nsxusd','QQQ'),('spxusd','SPY')):
    d=yahoo(e); d=d[(d.h>0)&(d.l>0)]['2010-06':'2026-11-12']; print(e,{f'{a}/{b}':round(f(lauf(p,ibs_signale(d,a,b),'2010-11-15','2026-11-13')[1]),2) for a,b in ((.1,.8),(.15,.85),(.2,.8),(.2,.7),(.2,.6),(.2,.5),(.2,.9),(.25,.75),(.3,.7),(.3,.8))})
G,L=yahoo('GDX').ac[:'2026-11-12'],yahoo('GLD').ac[:'2026-11-12']; print('Gold 1:1',{n:round(f(lauf('xauusd',schnitt_signale(gold_an(G,L,n)),'2009-06-01','2026-11-13',kosten=1e-4,fin=None)[1]),2) for n in (10,20,30,40,50,60,75,100,150,200)},'halten .56')
def kr(a,b,m):
    R=[]
    for c in ('BTC','ETH'):
        x=K.D[c].c; s,l=ema_einfach(x.values,a),ema_einfach(x.values,b); g=K.lang.rolling(m,min_periods=m).mean() if m else None; o=pd.Series((s>l)&((K.lang>g).reindex(x.index).fillna(False).values if m else True),index=x.index); R.append(lauf(c,schnitt_signale(o['2017-10':]),'2018-01-01','2026-11-29',wochenende=True,fin=None,kosten=.0028)[1])
    i=R[0].index.intersection(R[1].index); q=(R[0].reindex(i).fillna(0)+R[1].reindex(i).fillna(0))/2; return (round(f(q,365),2),round(f(q['2022':],365),2))
for m in (0,100,150,200,250,300): print('Krypto Filter',m,{f'{a}/{b}':kr(a,b,m) for a,b in ((9,21),(10,30),(20,50),(30,60),(50,100),(50,200))},flush=True)
M=pd.read_pickle(B+'out/pruef/nq_m.pkl'); print('Tagestrend Vergleichstage',{r:round(f(N.rechne(M,rueck=r,delay_ein=2,stop=.008)[1]),2) for r in (5,7,10,14,20,30,60,90)})
