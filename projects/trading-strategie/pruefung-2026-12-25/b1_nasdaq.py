"""Nasdaq-Tagestrend neu geschrieben mit Minutenkursen: Signal am Schluss jeder halben Stunde, Ausfuehrung x Minuten spaeter"""
from daten import *; from regeln import bilanz
import numba as nb
def matrix(p='nsxusd'):
    """Tage x 391 Minuten: Open der Minute 09:30 ... 16:00 (Schluss = Open 16:00 bzw. letzter Kurs), dazu Hoch/Tief je Minute; nur Handelstage der Boerse (QQQ-Kalender)"""
    d=m1(p); t=d.index; m=t.hour*60+t.minute-570; k=(m>=0)&(m<=390)&(t.dayofweek<5); x=pd.DataFrame({'tag':t[k].normalize(),'m':m[k],'o':d.o.values[k],'h':d.h.values[k],'l':d.l.values[k],'c':d.c.values[k]}); f=lambda s:x.pivot(index='tag',columns='m',values=s).reindex(columns=range(391))
    O,Hh,L,C=f('o'),f('h'),f('l'),f('c'); tage=yahoo('QQQ').index.intersection(O.index); O,Hh,L,C=[z.loc[tage] for z in (O,Hh,L,C)]
    ok=O.notna().mean(axis=1)>.8; O,Hh,L,C=[z[ok] for z in (O,Hh,L,C)]
    c=C.ffill(axis=1).shift(1,axis=1); O=O.fillna(c).bfill(axis=1); assert O.notna().all().all(); return O,Hh.fillna(O),L.fillna(O)
@nb.njit
def tag(P,Hh,L,weg,vor,rueck_ab,rueck,delay_ein,delay_aus,kosten,stop,slip,erste,erlaubt,out,maxn):
    """P 391 Minuten eines Tages. weg: rueck x 391 Betragsbewegung der letzten Tage. Rueckgabe Anzahl Trades"""
    o=P[0]; hoch=max(o,vor); tief=min(o,vor); pos=0; n=0; e=0.; me=0; summe=o; anz=1
    for s in range(1,14):
        m=30*s; x=P[m]; summe+=x; anz+=1; mittel=summe/anz
        if pos!=0 and stop>0:      # Notstop seit letzter Marke
            for q in range(max(me,m-30),m):
                if pos==1 and L[q]<=e*(1-stop): out[n,0]=me; out[n,1]=q; out[n,2]=pos; out[n,3]=e; out[n,4]=min(e*(1-stop),P[q])*(1-slip); n+=1; pos=2; break
                if pos==-1 and Hh[q]>=e*(1+stop): out[n,0]=me; out[n,1]=q; out[n,2]=pos; out[n,3]=e; out[n,4]=max(e*(1+stop),P[q])*(1+slip); n+=1; pos=-2; break
        if s==13:
            if pos==1 or pos==-1: out[n,0]=me; out[n,1]=m; out[n,2]=pos; out[n,3]=e; out[n,4]=x; n+=1
            break
        z=0.
        for k in range(rueck): z+=weg[k,m]
        z/=rueck; oben=hoch*(1+z); unten=tief*(1-z); a=min(m+delay_aus,390); b=min(m+delay_ein,390)
        if pos==1 and x<max(oben,mittel): out[n,0]=me; out[n,1]=a; out[n,2]=pos; out[n,3]=e; out[n,4]=P[a]; n+=1; pos=0
        elif pos==-1 and x>min(unten,mittel): out[n,0]=me; out[n,1]=a; out[n,2]=pos; out[n,3]=e; out[n,4]=P[a]; n+=1; pos=0
        elif pos==2 and x<max(oben,mittel): pos=0
        elif pos==-2 and x>min(unten,mittel): pos=0
        if pos==0 and m>=erste and s<13:
            if x>oben: pos=1; e=P[b]; me=b
            elif x<unten: pos=-1; e=P[b]; me=b
    return n
def rechne(M,rueck=14,delay_ein=0,delay_aus=None,kosten=.8e-4,stop=0.,slip=2e-4,erste=0,ab='2010-12-06'):
    O,Hh,L=M; P=O.values; H_,L_=Hh.values,L.values; weg=np.abs(P/P[:,:1]-1); T=[]; out=np.zeros((40,5)); da=delay_ein if delay_aus is None else delay_aus; R=np.zeros(len(P))
    for d in range(rueck,len(P)):
        n=tag(P[d],H_[d],L_[d],weg[d-rueck:d],P[d-1,-1],0,rueck,delay_ein,da,kosten,stop,slip,erste,1,out,40)
        for q in range(n): me,ma,r,e,x=out[q]; g=r*(x/e-1)-kosten; R[d]+=g; T.append((O.index[d],int(me),int(ma),int(r),e,x,g))
    return pd.DataFrame(T,columns=['tag','ein','aus','r','pe','pa','netto']),pd.Series(R,index=O.index)[rueck+6:]
def zeig(nm,T,R): h=len(R)//2; g=lambda x:round(x.mean()/x.std()*252**.5,2); b=bilanz(R); print(f"{nm:44s} {b['pa']:5.1f} %/J Sh {b['sh']:.2f} ({g(R[:h])}/{g(R[h:])}) ab 2022 {g(R['2022':])} DD {b['dd']}% | {len(T)} Trades ({len(T)/len(R)*252:.0f}/J) Treffer {(T.netto>0).mean()*100:.0f}% Schnitt {T.netto.mean()*1e4:+.2f} bp",flush=True)
if __name__=='__main__':
    M=matrix(); print('Tage',len(M[0]),M[0].index[0].date(),M[0].index[-1].date()); pd.to_pickle(M,'/home/claude/lab/out/pruef/nq_m.pkl')
    zeig('sofort (wie bisheriger Test)',*rechne(M))
    for v in (1,2,3,5,10,15): zeig(f'{v} Min. spaeter (rein und raus)',*rechne(M,delay_ein=v))
    for st in (.006,.008,.01): zeig(f'2 Min. spaeter, Notstop {st*100:.1f} %',*rechne(M,delay_ein=2,stop=st))
    for k in (0,.4e-4,.8e-4,1.2e-4,1.6e-4,2.4e-4): zeig(f'2 Min. spaeter, Notstop 0,8 %, Kosten {k*1e4:.1f} bp',*rechne(M,delay_ein=2,stop=.008,kosten=k))
    for m,l in ((30,'16:00'),(60,'16:30'),(90,'17:00'),(120,'17:30'),(150,'18:00'),(210,'19:00'),(270,'20:00')): zeig(f'Einstiege erst ab {l}, 2 Min. spaeter, Stop',*rechne(M,delay_ein=2,stop=.008,erste=m))
