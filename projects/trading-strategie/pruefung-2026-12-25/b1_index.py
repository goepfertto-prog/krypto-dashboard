"""B1a: Index-Ruecksetzer als Liste echter Trades: Signal Schluss t, Kauf/Verkauf am naechsten Boersentag 07:00 Berlin (Minutenkurs), Kosten je Seite 0,006 %, Haltekosten SOFR+4 % je Kalendertag"""
import sys; from daten import *; from regeln import *
sys.path.insert(0,B+'src'); import os; os.chdir(B); import groups; zins=groups.rates()['USD']; os.chdir(B+'pruef')
def laden(e): d=yahoo(e); d=d[(d.h>0)&(d.l>0)]; return d
def trades(p,e,std=1,minute=0,naechster=True,kosten=.00006,fin=.04,start='2010-11-15',ende='2026-11-12',adj=False):
    d=laden(e); D=d.index; T=[]
    for a,b in ibs_signale(d[start:ende] if False else d['2010-06':ende]):
        def zt(t):
            i=D.get_loc(t)+(1 if naechster else 0); return D[i]+pd.Timedelta(hours=std,minutes=minute) if i<len(D) else None
        if a<pd.Timestamp(start) or b is None: continue
        x,y=zt(a),zt(b)
        if x is None or y is None: continue
        T.append((a,b,x,y))
    T=pd.DataFrame(T,columns=['sig','sigaus','ein','aus']); T['pe']=kurs(p,T.ein); T['pa']=kurs(p,T.aus); T=T.dropna(); T['tage']=(T.aus.dt.normalize()-T.ein.dt.normalize()).dt.days
    z=zins.reindex(T.ein.dt.normalize(),method='ffill').values; T['netto']=T.pa/T.pe-1-2*kosten-(z+fin)*T.tage/365 if fin is not None else T.pa/T.pe-1-2*kosten; return T
if __name__=='__main__':
    for p,e in (('nsxusd','QQQ'),('spxusd','SPY')):
        T=trades(p,e); r=T.netto; j=(T.aus.iloc[-1]-T.ein.iloc[0]).days/365.25; k=(1+r).prod(); eq=(1+r).cumprod()
        print(e,'Trades',len(T),'je Jahr',round(len(T)/j,1),'Treffer',round((r>0).mean()*100,1),'Schnitt %',round(r.mean()*100,3),'Median Tage',T.tage.median(),'pro Jahr %',round((k**(1/j)-1)*100,1),'schlechtester',round(r.min()*100,1),'DD (Trade-Ebene)',round((eq/eq.cummax()-1).min()*100,1),'brutto Schnitt',round((T.pa/T.pe-1).mean()*100,3))
        T.to_pickle(f'/home/claude/lab/out/pruef/ibs_{e}.pkl')
