from e1_hilf import *; rng=np.random.default_rng(3); f=lambda x:x.mean()/x.std()*252**.5
S0,S1='2018-01-01','2026-11-13'; L={}
for p,e,g in (('nsxusd','QQQ',.2),('spxusd','SPY',.2)): d=yahoo(e); d=d[(d.h>0)&(d.l>0)]['2010-06':'2026-11-12']; L[p]=(lage(p,ibs_signale(d),S0,S1),6e-5,g,True)
L['xauusd']=(lage('xauusd',schnitt_signale(gold_an(yahoo('GDX').ac[:'2026-11-12'],yahoo('GLD').ac[:'2026-11-12'])),S0,S1),1e-4,.4,True)
for b in ('BTC','ETH'): L[b]=(lage(b,schnitt_signale(K.an[b]),S0,S1,True),.0028,.05,False)
M=pd.read_pickle(B+'out/pruef/nq_m.pkl'); T,_=N.rechne(M,delay_ein=2,stop=.008); O=M[0]; ix={t:i for i,t in enumerate(O.index)}; dd=np.array([ix[t] for t in T.tag]); a_,b_,r_=T.ein.values,np.minimum(T.aus.values,390),T.r.values; OV=O.values; D=len(O)
tage=pd.date_range(S0,S1,freq='D'); fr=pd.Series(tage,index=tage).where(tage.dayofweek<5).ffill().bfill().values
def mix(zuf,fin=True):
    P=pd.Series(0.,index=tage); kb=int(rng.integers(30,3000))
    for n,((al,w,r,z),k,g,fi) in L.items():
        v=0 if not zuf else (kb if n in('BTC','ETH') else int(rng.integers(20,len(w)-20))); x=ertrag(np.roll(w,v),r,z,k,fi and fin); P=P.add(pd.Series(x*g,index=al).reindex(tage).fillna(0))
    v=0 if not zuf else int(rng.integers(5,D-5)); q=(dd+v)%D; g=T.netto.values if v==0 else r_*(OV[q,b_]/OV[q,a_]-1)-.8e-4; s=pd.Series(np.bincount(q,g,minlength=D),index=O.index); P=P.add(s.reindex(tage).fillna(0)*.5); return (1+P).groupby(fr).prod()-1
from regeln import bilanz
for fin in (True,False):
    e=mix(False,fin); z=[mix(True,fin) for _ in range(500)]; sh=np.array([f(x) for x in z]); pa=np.array([(1+x).prod()**(252/len(x))-1 for x in z]); print('Haltekosten' if fin else '1:1','Mischung',bilanz(e),'| Zufalls-Timing: Sharpe Mittel',round(sh.mean(),2),'95%-Wert',round(np.percentile(sh,95),2),'max',round(sh.max(),2),'Ertrag Mittel %',round(pa.mean()*100,1),'-> Vorsprung Timing',round(bilanz(e)['pa']-pa.mean()*100,1),'Punkte, p',(np.sum(sh>=f(e))+1)/501,flush=True)
