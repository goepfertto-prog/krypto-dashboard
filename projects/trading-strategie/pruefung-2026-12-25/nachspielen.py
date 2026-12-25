"""Spielt das echte Signal-Skript Tag fuer Tag mit alten Kursen nach (zwei Laeufe je Nacht) und vergleicht jeden Trade mit dem Backtest."""
import sys,json,tempfile,pathlib,io,contextlib,time
sys.path.insert(0,'/home/claude/repo/krypto-dashboard/projects/trading-strategie'); sys.path.insert(0,'/home/claude/lab/pruef')
from echt import *; import b1_nasdaq as N, b1_krypto as K
import kurse as k, signal_zentrale as S
from datetime import datetime,timedelta,timezone,date
UTC=timezone.utc
START,ENDE=pd.Timestamp(sys.argv[1] if len(sys.argv)>1 else '2024-06-03'),pd.Timestamp(sys.argv[2] if len(sys.argv)>2 else '2026-11-12')
YA={s:yahoo(f)[['o','h','l','c','ac']] for s,f in (('QQQ','QQQ'),('SPY','SPY'),('GLD','GLD'),('GDX','GDX'),('GDXJ','GDXJ'))}
# Kassakurse der CFDs zum Boersenschluss fuer die Richtkurse
def tages(p):
    d=m1(p); t=d.index; x=d[(t.hour*60+t.minute>=570)&(t.hour*60+t.minute<960)]; g=x.groupby(x.index.normalize()); r=pd.DataFrame({'o':g.o.first(),'h':g.h.max(),'l':g.l.min(),'c':g.c.last()}); r['ac']=r.c; return r
YA['^NDX'],YA['^GSPC'],YA['GC=F']=tages('nsxusd'),tages('spxusd'),tages('xauusd')
def lade_us(sym,jetzt):
    d=YA[sym]; d=d[d.index<=pd.Timestamp(k.letzter_us_tag(jetzt))].iloc[-760:].copy(); d['ac']*=d.c.iloc[-1]/d.ac.iloc[-1]; return d
def lade_krypto(c,jetzt):
    d=K.D[c][['o','h','l','c']]; return d[d.index<pd.Timestamp(jetzt.astimezone(UTC).date())].iloc[-1000:]
P_={'us100':'nsxusd','us500':'spxusd','gold':'xauusd','btc':'BTC','eth':'ETH'}
ns=lambda t:int(pd.Timestamp(t).as_unit('ns').value)
def kurs_um(key,t,tol=90,quelle=None):
    x,u=preis(P_[key],np.array([ns(t)]),tol/60); return None if np.isnan(x[0]) else (float(x[0]),pd.Timestamp(u[0],tz='UTC').to_pydatetime(),'alt')
def stundenkerzen(key,von,bis):
    u,o,h,l,c=reihe(P_[key]); a,b=np.searchsorted(u,ns(von)),np.searchsorted(u,ns(bis)); return pd.DataFrame({'o':o[a:b],'h':h[a:b],'l':l[a:b],'c':c[a:b]},index=pd.to_datetime(u[a:b],utc=True))
O,Hh,L=pd.read_pickle(B+'out/pruef/nq_m.pkl')
def lade_intraday(spanne,takt,sym='QQQ'):
    n=60 if spanne=='60d' else 7; i=O.index[O.index<=pd.Timestamp(k.letzter_us_tag(JETZT))][-n:]; o,h,l=O.loc[i].values,Hh.loc[i].values,L.loc[i].values; st=5 if takt=='5m' else 1; m=np.arange(0,390,st)
    d=pd.DataFrame({'tag':np.repeat(i.values,len(m)),'m':np.tile(m,len(i)),'o':o[:,m].ravel(),'h':np.stack([h[:,q:q+st].max(1) for q in m],1).ravel(),'l':np.stack([l[:,q:q+st].min(1) for q in m],1).ravel(),'c':o[:,m+st].ravel()}); return d
k.lade_us,k.lade_krypto,k.kurs_um,k.stundenkerzen,k.lade_intraday=lade_us,lade_krypto,kurs_um,stundenkerzen,lade_intraday
k.pruefe_ibs=lambda *a:None; k.messe_gold_basis=lambda:1.0
T_=pathlib.Path(tempfile.mkdtemp()); S.LOG,S.ZUSTAND=T_/'log.jsonl',T_/'z.json'; POST=[]
S.sende=lambda titel,text,ab,jetzt,**kw: POST.append((jetzt,ab,titel,text))
S.ZUSTAND.write_text(json.dumps({'gestartet':str(START.date()),'nq_tag':str((START-pd.Timedelta(days=1)).date())}))
t0=time.time(); probleme=[]
for tag in pd.date_range(START,ENDE+pd.Timedelta(days=4)):
    for h in (1,3):
        JETZT=datetime(tag.year,tag.month,tag.day,h,17,tzinfo=UTC); b=io.StringIO()
        with contextlib.redirect_stdout(b): rc=S.lauf(JETZT)
        if rc: probleme.append((JETZT,b.getvalue().split('FEHLER:')[1].strip()))
rows=S.lese_log(); print('Laeufe',2*len(pd.date_range(START,ENDE)),'in',round(time.time()-t0),'s |',len(rows),'Signale |',len(POST),'Nachrichten |',len(probleme),'Laeufe mit Fehler'); 
from collections import Counter; print(Counter(p[1][:90] for p in probleme).most_common(12))
pd.to_pickle((rows,POST,probleme),B+'out/pruef/nachspielen.pkl')
# Vergleich mit dem Backtest
d={'us100':ibs_signale(yahoo('QQQ')),'us500':ibs_signale(yahoo('SPY')),'gold':schnitt_signale(gold_an(yahoo('GDX').ac,yahoo('GLD').ac)),'btc':schnitt_signale(K.an['BTC']),'eth':schnitt_signale(K.an['ETH'])}
for key,sig in d.items():
    kr=key in('btc','eth'); T,R=lauf(P_[key],sig,START-pd.Timedelta(days=40),'2026-11-13' if not kr else '2026-11-29',fin=None,wochenende=kr,kosten=0,stop={'gold':.06}.get(key),slip=5e-4); T=T[(T.sig>=START)&(T.sig<=ENDE)]; mein=[r for r in rows if r.get('zentrale')==key and r.get('entry') and pd.Timestamp(r['kerze_ein'])>=START and r['regel_seit']==r['kerze_ein']]
    m={r['kerze_ein']:r for r in mein}; gleich=0; ab=[]
    for _,t in T.iterrows():
        r=m.pop(str(t.sig.date()),None)
        if r is None: ab.append(('fehlt live',str(t.sig.date()))); continue
        if r['outcome']=='pending': gleich+=(t.sig.date()>=(ENDE-pd.Timedelta(days=60)).date()); ab.append((r['kerze_ein'],'noch offen')) if t.sig.date()<(ENDE-pd.Timedelta(days=60)).date() else None; continue
        de,da=abs(r['entry']/t.pe-1)*100,abs(r['exit']/t.pa-1)*100
        if de<.02 and da<.02: gleich+=1
        else: ab.append((r['kerze_ein'],round(de,3),round(da,3),r['einstieg_ab'][:16],str(t.ein.date()),r.get('exit_zeit','')[:16],str(t.aus)[:16],r.get('grund')))
    print(key,'Backtest',len(T),'gleich',gleich,'abweichend',ab[:6],'nur live',[ (x,m[x]['outcome']) for x in list(m)[:5]])
T,_=N.rechne((O,Hh,L),delay_ein=2,stop=.008); T=T[(T.tag>=START)&(T.tag<=ENDE)]; nq=[r for r in rows if r['zentrale']=='nq' and r['evaluated']<=str(ENDE.date())]; print('Nasdaq Backtest',len(T),'live',len(nq),'groesste Abweichung %',max(abs(a['ret_pct']-b*100) for a,b in zip(nq,T.netto)) if len(nq)==len(T) else 'Anzahl verschieden')
spaet=[(a.isoformat()[:16],b.isoformat()[:16],t) for a,b,t,x in POST if not (k.cfd_offen(b.astimezone(k.BERLIN).date())) and not any(w in t for w in ('Bitcoin','Ethereum','Wochenstand'))]; print('CFD-Nachrichten an geschlossenen Tagen',len(spaet),spaet[:3]); print('Nachrichten nachts',sum(not 7<=b.astimezone(k.BERLIN).hour<23 for a,b,t,x in POST if 'Wochenstand' not in t))
