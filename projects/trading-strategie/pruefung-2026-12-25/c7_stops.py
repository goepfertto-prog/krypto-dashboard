"""C7: Notstops in echter Ausfuehrung: mit Sperre bis zum naechsten Signal (heutige Live-Regel) und mit Wiedereinstieg am naechsten Morgen, solange die Regel an ist"""
from echt import *; import b1_krypto as K
def mit_wieder(p,s,start,ende,stop,slip,kosten,fin,we,wieder):
    """wieder: nach Notstop am naechsten 07:00 neu kaufen, falls Regel noch an"""
    if not wieder: return lauf(p,s,start,ende,kosten=kosten,fin=fin,stop=stop,slip=slip,wochenende=we)
    TT=[];RR=None; off=list(s)
    while off:
        T,R=lauf(p,off,start,ende,kosten=kosten,fin=fin,stop=stop,slip=slip,wochenende=we); g=T[T.stop]; 
        fertig=T[~T.stop]; RR=R if RR is None else RR+0  # Ertraege werden unten aus Trades neu gebaut
        neu=[]; ende_von=dict((a,b) for a,b in off)
        for _,t in g.iterrows():
            tag=t.aus.normalize(); b=ende_von[t.sig]
            if b is None or tag<b: neu.append((tag,b))
        TT+= [T]; off=neu
    T=pd.concat(TT).sort_values('ein'); alle=pd.date_range(start,ende,freq='D' if we else 'B'); M=morgen(alle); P,_=preis(p,M,12); ok=~np.isnan(P); alle,M,P=alle[ok],M[ok],P[ok]; R=np.zeros(len(P))
    for _,t in T.iterrows():
        i=np.searchsorted(alle,t.ein); j=np.searchsorted(M,t.aus.value if t.aus.tzinfo is None else t.aus.value,side='left'); v=t.pe
        for m in range(i+1,min(j,len(P)-1)+1):
            w=t.pa if m==min(j,len(P)-1) else P[m]; R[m-1]+=w/v-1-((ZINS.asof(alle[m-1])+fin)*(M[m]-M[m-1])/(24*H)/365 if fin is not None else 0); v=w
        R[i]-=kosten; R[min(j,len(P)-1)-1]-=kosten
    return T,pd.Series(R,index=alle)
f=lambda x,a:x.mean()/x.std()*a**.5
for nm,p_,s,a,we,k in (('BTC','BTC',schnitt_signale(K.an['BTC']['2017-10':]),365,True,.0028),('ETH','ETH',schnitt_signale(K.an['ETH']['2017-10':]),365,True,.0028)):
    for st in (None,.15,.20,.25,.30,.35):
        o=[]
        for w in ((False,True) if st else (False,)): T,R=mit_wieder(p_,s,'2018-01-01','2026-11-29',st,1e-3,k,None,we,w); b=bilanz(R,a); o.append(f"{'Wiedereinstieg' if w else 'Sperre'}: {b['pa']}%/J Sh {b['sh']} DD {b['dd']} Stops {int(T.stop.sum())}")
        print(nm,'Stop',st,' | '.join(o),flush=True)
g=schnitt_signale(gold_an(yahoo('GDX').ac[:'2026-11-12'],yahoo('GLD').ac[:'2026-11-12']))
for st in (None,.04,.05,.06,.08):
    o=[]
    for w in ((False,True) if st else (False,)): T,R=mit_wieder('xauusd',g,'2009-03-16','2026-11-13',st,5e-4,1e-4,None,False,w); b=bilanz(R); o.append(f"{'Wiedereinstieg' if w else 'Sperre'}: {b['pa']}%/J Sh {b['sh']} DD {b['dd']} Stops {int(T.stop.sum())}")
    print('Gold Stop',st,' | '.join(o),flush=True)
for p,e in (('nsxusd','QQQ'),('spxusd','SPY')):
    d=yahoo(e); d=d[(d.h>0)&(d.l>0)]['2010-06':'2026-11-12']; s=ibs_signale(d)
    for st in (None,.03,.05,.08,.10): T,R=lauf(p,s,'2010-11-15','2026-11-13',stop=st,slip=5e-4); b=bilanz(R); print(e,'Stop',st,b['pa'],'%/J Sh',b['sh'],'DD',b['dd'],'Stops',int(T.stop.sum()),'schlechtester Trade',round(T.netto.min()*100,1),flush=True)
