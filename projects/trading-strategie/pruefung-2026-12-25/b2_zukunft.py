"""B2: Darf keine Zukunft kennen. Live-Funktionen mit abgeschnittenen Daten aufrufen und mit dem Lauf auf allen Daten vergleichen. A3/A4: zweite Datenquelle"""
import sys,warnings; warnings.filterwarnings('ignore'); sys.path.insert(0,'/home/claude/repo/krypto-dashboard/projects/trading-strategie'); import numpy as np,pandas as pd,signal_zentrale as Z; from daten import *; from echt import preis,reihe,morgen; from regeln import *
rng=np.random.default_rng(1); y=lambda s:yahoo(s)[lambda d:(d.h>0)&(d.l>0)]
bad={}
for s in ('QQQ','SPY'):
    d=y(s)['2005':]; v=Z.pos_ruecksetzer(d.o,d.h,d.l,d.c)[0]; n=0
    for k in rng.integers(300,len(d),400): e=d.iloc[:k]; n+=Z.pos_ruecksetzer(e.o,e.h,e.l,e.c)[0][-1]!=v[k-1]
    bad[s]=n
g,m=y('GLD').ac,y('GDX').ac; v=Z.pos_goldminen(g,m); n=0
for k in rng.integers(100,len(v),400): t=v.index[k]; n+=Z.pos_goldminen(g[:t],m[:t]).iloc[-1]!=v.iloc[k]
bad['Gold']=n
D={b:pd.read_pickle(B+f'data/binance/1d/{b}USDT.pkl') for b in ('BTC','ETH')}; v=Z.pos_krypto(D['ETH'].c,D['BTC'].c); n=0
for k in rng.integers(250,len(v),400): t=D['ETH'].index[k]; n+=Z.pos_krypto(D['ETH'].c[:t],D['BTC'].c[:t])[-1]!=v[k]
bad['ETH']=n
P=pd.read_pickle(B+'out/pruef/nq_m.pkl')[0][[30*s for s in range(14)]].values; T=Z.tagestrend(P); n=0; A={}
for t in T: A.setdefault(t[0],[]).append(t)
for k in rng.integers(40,len(P),400): X=[t for t in Z.tagestrend(P[:k+1]) if t[0]==k]; n+=X!=A.get(k,[])
bad['Tagestrend (ganze Tage)']=n
# innerhalb des Tages: spaetere Marken aendern fruehere Entscheidungen nicht
n=0
for k in rng.integers(40,len(P),300):
    s=int(rng.integers(3,12)); Q=P[:k+1].copy(); Q[k,s+1:]=Q[k,s+1:]*(1+rng.normal(0,.02)); a=[(t[1],t[3]) for t in A.get(k,[]) if t[1]<=s]; b=[(t[1],t[3]) for t in Z.tagestrend(Q) if t[0]==k and t[1]<=s]; n+=a!=b
bad['Tagestrend (im Tag)']=n; print('Abweichungen bei abgeschnittenen Daten (soll 0):',bad)
# A3: IBS aus CFD-Minuten gegen ETF-Tageskerze
for p,e in (('nsxusd','QQQ'),('spxusd','SPY')):
    d=m1(p); t=d.index; k=(t.hour*60+t.minute>=570)&(t.hour*60+t.minute<960); z=d[k]; q=z.groupby(z.index.normalize()).agg(h=('h','max'),l=('l','min'),c=('c','last'),n=('c','size')); q=q[q.n>350]; x=y(e)['2010-11-15':'2026-11-13']; i=x.index.intersection(q.index); a=((x.c-x.l)/(x.h-x.l))[i]; b=((q.c-q.l)/(q.h-q.l))[i]; print(e,'IBS ETF gegen CFD: Tage',len(i),'Korrelation',round(a.corr(b),3),'gleiche Seite von 0,2:',f"{((a<.2)==(b<.2)).mean()*100:.1f}%",'0,8:',f"{((a>.8)==(b>.8)).mean()*100:.1f}%")
# A4: Binance gegen Yahoo
for b in ('BTC','ETH'):
    Y=pd.read_pickle(B+f'data/yahoo_{b.lower()}.pkl'); i=D[b].index.intersection(Y.index); r=(D[b].c[i]/Y.c[i]-1).abs(); f=pd.date_range(D[b].index[0],D[b].index[-1]).difference(D[b].index); print(b,'Tage',len(i),'mittlere Abweichung %',round(r.mean()*100,2),'max',round(r.max()*100,1),r.idxmax().date(),'fehlende Tage Binance',len(f)); L=pd.concat([Y.c[Y.index<D['BTC'].index[0]],D[b].c]) if b=='BTC' else D[b].c
a=krypto_an(D['BTC'].c,pd.concat([pd.read_pickle(B+'data/yahoo_btc.pkl').c[:'2017-08-16'],D['BTC'].c]))['2018':]; yb=pd.read_pickle(B+'data/yahoo_btc.pkl').c; b=krypto_an(yb,yb)['2018':'2026-11-30']; i=a.index.intersection(b.index); print('Krypto-Regel BTC: Binance und Yahoo gleich an',f"{(a[i]==b[i]).mean()*100:.1f}% der Tage")
