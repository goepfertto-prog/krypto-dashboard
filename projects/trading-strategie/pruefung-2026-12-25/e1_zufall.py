"""E1: Sind die Regeln besser als Zufall? Dieselben Trades (Dauer, Anzahl, Richtung), aber um zufaellig viele Tage verschoben. Mit echter Ausfuehrung, Kosten und Haltekosten."""
from echt import *; import b1_nasdaq as N, b1_krypto as K, numba as nb
rng=np.random.default_rng(42); f=lambda x,a=252:x.mean()/x.std()*a**.5
def index_p(p,s,start,fin,kosten,n=4000,a=252,wochenende=False):
    alle=pd.date_range(start,'2026-11-13' if not wochenende else '2026-11-29',freq='D' if wochenende else 'B'); M=morgen(alle); P,_=preis(p,M,12); ok=~np.isnan(P); alle,M,P=alle[ok],M[ok],P[ok]; r=np.r_[P[1:]/P[:-1]-1,0]; tg=np.r_[np.diff(M)/(24*H),1]; z=(ZINS.reindex(alle,method='ffill').values+fin)*tg/365 if fin is not None else 0*tg
    w=np.zeros(len(P))
    for x,y in s:
        i=alle.searchsorted(x+pd.Timedelta(days=1)); j=alle.searchsorted(y+pd.Timedelta(days=1)) if y is not None else len(P)
        if x>=pd.Timestamp(start) and i<j: w[i:j]=1
    q=lambda w:w*r-w*z-np.abs(np.diff(np.r_[0,w]))*kosten
    e=f(q(w),a); k=np.array([f(q(np.roll(w,int(v))),a) for v in rng.integers(20,len(w)-20,n)]); h=len(w)//2; return round(e,2),round((np.sum(k>=e)+1)/(n+1),4),round(k.mean(),2),w,r,z
for p,e in (('nsxusd','QQQ'),('spxusd','SPY')):
    d=yahoo(e); d=d[(d.h>0)&(d.l>0)]['2010-06':'2026-11-12']; s=ibs_signale(d)
    for nm,fi in (('SOFR+4 %',.04),('1:1',None)): x=index_p(p,s,'2010-11-15',fi,6e-5); print(e,nm,'Sharpe',x[0],'p',x[1],'Zufall im Mittel',x[2],flush=True)
gdx,gld=yahoo('GDX').ac,yahoo('GLD').ac; s=schnitt_signale(gold_an(gdx[:'2026-11-12'],gld[:'2026-11-12']))
for nm,fi in (('SOFR+4 %',.04),('1:1',None)): x=index_p('xauusd',s,'2009-03-16',fi,1e-4); print('Gold-Minen',nm,'Sharpe',x[0],'p',x[1],'Zufall',x[2],flush=True)
# Krypto: BTC und ETH gemeinsam verschoben
R={b:index_p(b,schnitt_signale(K.an[b]),'2018-01-01',None,.0028,n=1,a=365,wochenende=True) for b in ('BTC','ETH')}; m=min(len(R[b][3]) for b in R); W=[R[b][3][:m] for b in R]; X=[R[b][4][:m] for b in R]; q=lambda k:sum(.5*(np.roll(w,k)*x-np.abs(np.diff(np.r_[0,np.roll(w,k)]))*.0028) for w,x in zip(W,X)); e=f(q(0),365); z=np.array([f(q(int(v)),365) for v in rng.integers(30,m-30,4000)]); print('Krypto Sharpe',round(e,2),'p',round((np.sum(z>=e)+1)/4001,4),'Zufall',round(z.mean(),2)); i0=(pd.Timestamp('2022-01-01')-pd.Timestamp('2018-01-01')).days; e=f(q(0)[i0:],365); z=np.array([f(q(int(v))[i0:],365) for v in rng.integers(30,m-30,4000)]); print('  ab 2022',round(e,2),'p',round((np.sum(z>=e)+1)/4001,4))
# Nasdaq-Tagestrend: Trades des Tages d auf den Tag d+k gelegt
M=pd.read_pickle(B+'out/pruef/nq_m.pkl')
for nm,kw in (('sofort',{}),('2 Min.',dict(delay_ein=2)),('2 Min., ab 17:30',dict(delay_ein=2,erste=120))):
    T,Rn=N.rechne(M,**kw); O=M[0].values; ix={t:i for i,t in enumerate(M[0].index)}; d=np.array([ix[t] for t in T.tag]); a,b,r=T.ein.values,T.aus.values,T.r.values; D=len(O)
    def sh(k): dd=(d+k)%D; g=r*(O[dd,b]/O[dd,a]-1)-.8e-4; s=np.bincount(dd,g,minlength=D); return f(s)
    e=sh(0); z=np.array([sh(int(v)) for v in rng.integers(5,D-5,4000)]); y=np.array([sh(int(v)) for v in range(1,2)]); t=Rn.mean()/Rn.std()*len(Rn)**.5; print('Tagestrend',nm,'Sharpe',round(e,2),'p Verschiebung',round((np.sum(z>=e)+1)/4001,4),'Zufall',round(z.mean(),2),'t-Wert',round(t,2),flush=True)
