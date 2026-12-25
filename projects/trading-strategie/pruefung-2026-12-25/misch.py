from echt import *; import b1_nasdaq as N, b1_krypto as K
M=pd.read_pickle(B+'out/pruef/nq_m.pkl')
def teile(fin=None,delay=2,ab_min=0,nqstop=.008,kstop=None,gstop=.06,std=7.,kk=.0028,start='2010-11-15'):
    X={}
    for p,e in (('nsxusd','QQQ'),('spxusd','SPY')):
        d=yahoo(e); d=d[(d.h>0)&(d.l>0)]['2010-06':'2026-11-12']; T,R=lauf(p,ibs_signale(d),start,'2026-11-13',fin=fin,std=std); X['US100' if e=='QQQ' else 'US500']=(T,R)
    gdx,gld=yahoo('GDX').ac,yahoo('GLD').ac; X['Gold']=lauf('xauusd',schnitt_signale(gold_an(gdx[:'2026-11-12'],gld[:'2026-11-12'])),start,'2026-11-13',kosten=1e-4,fin=fin,stop=gstop,std=std)
    X['Tag']=N.rechne(M,delay_ein=delay,stop=nqstop,erste=ab_min)
    X['Krypto']=K.zwei(kosten=kk,stop=kstop,slip=1e-3 if kstop else 2e-4,std=std); return X
GEW={'Krypto':.10,'Tag':.5,'US100':.2,'US500':.2,'Gold':.4}
def mische(X,g=GEW,ab='2018-01-01',bis='2026-11-13'):
    i=pd.date_range(ab,bis,freq='D'); Z=pd.DataFrame({k:X[k][1].reindex(i).fillna(0) for k in g}); P=(Z*pd.Series(g)).sum(axis=1); wk=i.dayofweek>=5
    # Wochenende (nur Krypto) dem Freitag zuschlagen
    f=pd.Series(i,index=i).where(~wk).ffill().bfill(); return (1+P).groupby(f.values).prod()-1,(1+Z).groupby(f.values).prod()-1
f=lambda x:x.mean()/x.std()*252**.5
def kurz(nm,P): b=bilanz(P); print(f"{nm:58s} {b['pa']:5.1f} %/J Sh {b['sh']:.2f} ab 2022 {f(P['2022':]):.2f} DD {b['dd']:.1f}% | {({int(y):round(((1+v).prod()-1)*100) for y,v in P.groupby(P.index.year)})}",flush=True)
if __name__=='__main__':
    o=pd.read_pickle(B+'out/final_ret.pkl'); n=pd.read_pickle(B+'out/noise30.pkl'); o['NasdaqTag']=n.reindex(o.index); o=o['2018':'2026-11-13'].fillna(0); kurz('BISHER auf der Seite',sum(o[c]*w for c,w in {'Krypto':.10,'NasdaqTag':.5,'IndexDip':.40,'Gold':.40}.items()))
    A=teile(fin=.04,delay=0,nqstop=0,gstop=None); kurz('neu: gleiche Annahmen, echte Zeitachse, SOFR+4 % auch Gold',mische(A)[0])
    C=teile(fin=.04); kurz('+ 2 Min. Verzug, Notstops Gold/Nasdaq',mische(C)[0]); D_=teile(fin=.04,kstop=.20); kurz('+ Krypto-Notstop 20 % (= heutige Live-Regeln, CFD gehebelt)',mische(D_)[0])
    E_=teile(fin=None,kstop=.20); kurz('Live-Regeln, Hebel 1:1 ohne Haltekosten',mische(E_)[0]); F=teile(fin=None); kurz('1:1, Krypto ohne Notstop',mische(F)[0]); G=teile(fin=None,ab_min=120); kurz('1:1, Krypto ohne Notstop, Nasdaq erst ab 17:30',mische(G)[0])
    pd.to_pickle({'gehebelt':C,'live':D_,'eins':F,'eins1730':G},B+'out/pruef/teile.pkl')
    for nm,X in (('gehebelt',C),('1:1',F)):
        P,Z=mische(X); print(nm,'einzeln seit 2018',{c:bilanz(Z[c]) for c in Z}); print('  Korrelation',Z.corr().round(2).to_dict()['Tag'],'| ohne',{c:round(f(sum(Z[k]*GEW[k] for k in GEW if k!=c)),2) for c in GEW})
        L=mische(X,{k:v for k,v in GEW.items() if k!='Krypto'},'2010-12-06')[0]; kurz(nm+' ohne Krypto seit 12/2010',L)
