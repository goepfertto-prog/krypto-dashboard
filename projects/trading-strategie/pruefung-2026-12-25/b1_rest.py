from echt import *
# Quervergleich Index mit ETF-Eroeffnungskursen (andere Quelle)
for e,p in (('QQQ','nsxusd'),('SPY','spxusd')):
    d=yahoo(e); d=d[(d.h>0)&(d.l>0)]['2010-06':'2026-11-12']; o=d.o; D=d.index; r=[]
    for a,b in ibs_signale(d):
        if a<pd.Timestamp('2010-11-15') or b is None: continue
        i,j=D.get_loc(a)+1,D.get_loc(b)+1
        if j<len(D): r.append(o.iloc[j]/o.iloc[i]-1)
    r=np.array(r); T,_=lauf(p,ibs_signale(d),'2010-11-15','2026-11-13',std=15.5,kosten=0,fin=None); print(e,'ETF-Eroeffnung (Yahoo) Trades',len(r),'Schnitt %',round(r.mean()*100,3),'| CFD 15:30 Berlin',len(T),round((T.pa/T.pe-1).mean()*100,3))
# Gold: Signal GDX/GLD (Adj Close, 16:00 NY), Handel XAU/USD ab 07:00 Berlin
gdx,gld=yahoo('GDX').ac,yahoo('GLD').ac; g=gold_an(gdx[:'2026-11-12'],gld[:'2026-11-12']); s=schnitt_signale(g)
print('--- Gold seit Maerz 2009 (XAU/USD-Minutenkurse)')
for nm,kw in (('07:00, 0,01 %/Seite, SOFR+4 %',dict(kosten=1e-4)),('07:00, Hebel 1:1 ohne Haltekosten',dict(kosten=1e-4,fin=None)),('07:00, 1:1, Notstop 6 %',dict(kosten=1e-4,fin=None,stop=.06)),('07:00, SOFR+4 %, Notstop 6 %',dict(kosten=1e-4,stop=.06)),('09:00, 1:1',dict(kosten=1e-4,fin=None,std=9.)),('12:00, 1:1',dict(kosten=1e-4,fin=None,std=12.)),('15:35, 1:1',dict(kosten=1e-4,fin=None,std=15.6)),('20:00, 1:1',dict(kosten=1e-4,fin=None,std=20.)),('ETC 0,05 %/Seite 15:35',dict(kosten=5e-4,fin=None,std=15.6))): T,R=lauf('xauusd',s,'2009-03-16','2026-11-13',**kw); zeig('Gold '+nm,T,R)
al=[(pd.Timestamp('2009-03-15'),None)]; T,R=lauf('xauusd',al,'2009-03-15','2026-11-13',kosten=0,fin=None); zeig('Gold halten (Spot)',T,R)
# GLD-Test seit 2006 zur Kontrolle mit dem alten Ergebnis (6,4 %/J, 0,61)
q=yahoo('GLD'); o=q.o*q.ac/q.c; D=q.index; R=pd.Series(0.,index=D); nT=0
for a,b in s:
    if a<pd.Timestamp('2006-08-01'): continue
    i=D.get_loc(a)+1; j=(D.get_loc(b)+1) if b is not None else len(D)-1; nT+=1
    for m in range(i+1,j+1): R.iloc[m]+=o.iloc[m]/o.iloc[m-1]-1
    R.iloc[i]-=5e-4; R.iloc[j]-=5e-4
R=R['2006-08':'2026-11-13']; print('GLD naechste Eroeffnung seit 08/2006',bilanz(R),'Trades',nT)
