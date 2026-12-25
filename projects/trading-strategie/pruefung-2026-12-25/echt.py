"""Nachbau so, wie Tobias wirklich handeln wuerde: Bewertung taeglich 07:00 Uhr Berlin, Ausfuehrung ab 07:00 nach dem Signal, echte Minutenkurse, Notstops, Haltekosten. Neu geschrieben."""
import sys,os; from daten import *; from regeln import *
sys.path.insert(0,B+'src'); os.chdir(B); import groups; ZINS=groups.rates()['USD']; os.chdir(B+'pruef')
BER,NYZ='Europe/Berlin','America/New_York'
@functools.lru_cache(None)
def reihe(p):
    """Zeit in UTC (int64 ns), o,h,l,c"""
    if p in ('BTC','ETH'): d=pd.read_pickle(B+f'data/binance/5m/{p}USDT.pkl'); u=d.index.as_unit('ns').asi8
    else: d=m1(p); u=d.index.tz_localize(NYZ,ambiguous='NaT',nonexistent='NaT').tz_convert('UTC'); g=~u.isna(); d=d[g]; u=u[g].as_unit('ns').asi8
    o=np.argsort(u,kind='stable'); return u[o],d.o.values.astype(float)[o],d.h.values.astype(float)[o],d.l.values.astype(float)[o],d.c.values.astype(float)[o]
H=3600*10**9
def preis(p,t,max_h=12):
    """erster Kurs ab Zeitpunkt t (UTC ns)"""
    u,o,*_=reihe(p); i=np.searchsorted(u,t); j=np.minimum(i,len(u)-1); x=o[j].copy(); x[(i>=len(u))|(u[j]-t>max_h*H)]=np.nan; return x,u[j]
def morgen(tag,std=7.): 
    """07:00 Berlin (oder andere Uhrzeit) am Kalendertag -> UTC ns"""
    t=pd.DatetimeIndex(np.atleast_1d(tag)).tz_localize(None).normalize()+pd.Timedelta(hours=std); return t.tz_localize(BER,ambiguous=True,nonexistent='shift_forward').tz_convert('UTC').as_unit('ns').asi8
def lauf(p,sig,start,ende,std=7.,kosten=6e-5,fin=.04,stop=None,slip=2e-4,wochenende=False,versatz=1,sperre=True):
    """sig: Liste (Tag Einstieg, Tag Ausstieg) am Tagesschluss. Ausfuehrung: 'versatz' Tage spaeter um 'std' Berlin, sonst erster handelbarer Kurs. Rueckgabe Trades und Tagesertraege (07:00 bis 07:00, Positionswert beim Einstieg = 1, taeglich auf Tageswert umgerechnet)"""
    alle=pd.date_range(start,ende,freq='D' if wochenende else 'B'); M=morgen(alle,std); P,_=preis(p,M,12); ok=~np.isnan(P); alle,M,P=alle[ok],M[ok],P[ok]; u,o,h,l,c=reihe(p); R=np.zeros(len(P)); Tr=[]
    for a,b in sig:
        i=alle.searchsorted(a+pd.Timedelta(days=versatz)); 
        if i>=len(P): continue
        j=alle.searchsorted(b+pd.Timedelta(days=versatz)) if b is not None else len(P)-1
        if a<pd.Timestamp(start) or i>=j: continue
        j=min(j,len(P)-1); e=P[i]; aus=P[j]; ta=M[j]; gest=False
        if stop:
            s=e*(1-stop); q0,q1=np.searchsorted(u,M[i]),np.searchsorted(u,M[j]); k=np.argmax(l[q0:q1]<=s) if q1>q0 else 0
            if q1>q0 and l[q0+k]<=s: gest=True; aus=min(s,o[q0+k])*(1-slip); ta=u[q0+k]; j=np.searchsorted(M,ta,side='left')
        # Tagesertraege
        v=e; 
        for m in range(i+1,j+1):
            w=aus if m==j else P[m]; tage=(M[m]-M[m-1])/(24*H); z=(ZINS.asof(alle[m-1])+fin)*tage/365 if fin is not None else 0; R[m-1]+=w/v-1-z; v=w
        R[i]-=kosten; R[j-1]-=kosten; dt=(ta-M[i])/(24*H); net=aus/e-1-2*kosten-((ZINS.asof(alle[i])+fin)*dt/365 if fin is not None else 0); Tr.append((a,alle[i],pd.Timestamp(ta),e,aus,dt,net,gest))
    return pd.DataFrame(Tr,columns=['sig','ein','aus','pe','pa','tage','netto','stop']),pd.Series(R,index=alle)
def zeig(nm,T,R,tage=252):
    b=bilanz(R,tage); h=len(R)//2; g=lambda x:round(x.mean()/x.std()*tage**.5,2); print(f"{nm:46s} {b['pa']:6.1f} %/J  Sh {b['sh']:.2f} ({g(R[:h])}/{g(R[h:])}) DD {b['dd']:6.1f}% | {len(T)} Trades, {(T.netto>0).mean()*100:.0f}% Treffer, Schnitt {T.netto.mean()*100:+.3f}%, schlechtester {T.netto.min()*100:.1f}%, Stops {int(T.stop.sum())}",flush=True)
if __name__=='__main__':
    sig={}
    for p,e in (('nsxusd','QQQ'),('spxusd','SPY')):
        d=yahoo(e); d=d[(d.h>0)&(d.l>0)]['2010-06':'2026-11-12']; s=ibs_signale(d); sig[p]=s
        for nm,kw in (('07:00, SOFR+4 %',{}),('07:00, Hebel 1:1 ohne Haltekosten',dict(fin=None)),('09:00',dict(std=9.)),('12:00',dict(std=12.)),('15:35',dict(std=15.6)),('18:00',dict(std=18.)),('20:00',dict(std=20.))): T,R=lauf(p,s,'2010-11-15','2026-11-13',**kw); zeig(f'{e} {nm}',T,R)
