"""Endzahlen fuer die Seite: genau die Regeln, die ab heute live laufen (07:00 Uhr, echte Kurse, Haltekosten Zins+4 %, Nasdaq mit 2 Minuten Verzug und Notstop 0,8 %, Gold-Notstop 6 %, Krypto-Notstop 30 %), laufende Positionen aus 2017 zaehlen mit"""
from misch import *; import json
def krypto(stop,start='2017-10-08',k_=.0028):
    R=[];T=[]
    for b in ('BTC','ETH'): t,r=lauf(b,schnitt_signale(K.an[b]['2017-10-07':]),start,'2026-11-29',wochenende=True,fin=None,kosten=k_,stop=stop,slip=1e-3); R.append(r); T.append(t)
    i=R[0].index.intersection(R[1].index); return pd.concat(T),(R[0].reindex(i).fillna(0)+R[1].reindex(i).fillna(0))/2
X=pd.read_pickle(B+'out/pruef/teile.pkl'); C=dict(X['gehebelt']); E1=dict(X['eins']); kr=krypto(.30); print('Krypto Stops bei 30 %:',int(kr[0].stop.sum())); C['Krypto']=kr; E1['Krypto']=kr
q=lambda R:R['2018':'2026-11-13']; jahre=lambda P:{int(y):round(((1+v).prod()-1)*100) for y,v in P.groupby(P.index.year)}
spy=yahoo('SPY').ac.pct_change()['2018':'2026-11-13']; d=lambda x:dict(bilanz(x),ab22=round(f(x['2022':]),2),jahre=jahre(x))
o={}
for nm,Y in (('halten',C),('eins',E1)):
    P,Z=mische(Y); o[nm]=dict(mix=d(P),teile={c:d(Z[c]) for c in Z},ohne={c:d(mische(Y,{k:v for k,v in GEW.items() if k!=c})[0]) for c in GEW}); o[nm]['index']=d((Z.US100+Z.US500)/2)
    s=np.sort(P.values)[::-1]; o[nm]['ohne_beste']={n:round((np.prod(1+np.delete(P.values,np.argsort(P.values)[::-1][:n]))**(252/len(P))-1)*100,1) for n in (1,5,10,20)}
    print(nm,json.dumps(o[nm]['mix']),'\n ',{c:{k:v for k,v in x.items() if k!='jahre'} for c,x in o[nm]['teile'].items()},'\n  Index zusammen',o[nm]['index'],'\n  ohne',{c:(x['pa'],x['sh'],x['dd']) for c,x in o[nm]['ohne'].items()},'\n  ohne beste Tage',o[nm]['ohne_beste'])
    if nm=='halten': PP,ZZ=P,Z
print('SPY',d(spy)); print('Krypto je Jahr',jahre(q(kr[1])),d(kr[1]['2018':'2026-11-13']) if False else '')
T=kr[0]; T8=T[T.ein>='2018-01-01']; print('Krypto Trades',len(T),'seit 2018',len(T8),'Treffer',round((T8.netto>0).mean()*100),'Schnitt',round(T8.netto.mean()*100,1))
kb=bilanz(kr[1]['2018':'2026-11-13'],365); k22=bilanz(kr[1]['2022':'2026-11-13'],365); print('Krypto 365er Rechnung',kb,'ab 2022',k22)
for c in ('US100','US500','Gold','Tag'):
    t=C[c][0]; e=t.ein if c!='Tag' else t.tag; t=t[e>='2018-01-01']; print(c,'Trades seit 2018',len(t),'je Jahr',round(len(t)/8.87,1),'Treffer',round((t.netto>0).mean()*100),'Schnitt',round(t.netto.mean()*100,3))
rng=np.random.default_rng(11); v=PP.values; n=len(v)
def boot(mu,N_=20000,L_=20):
    x=v-v.mean()*(1-mu); s=rng.integers(0,n-L_,(N_,13)); k=(s[:,:,None]+np.arange(L_)).reshape(N_,-1)[:,:252]; e=np.cumprod(1+x[k],axis=1); r=e[:,-1]-1; dd=(e/np.maximum.accumulate(np.c_[np.ones(N_),e],axis=1)[:,1:]-1).min(1); return dict(med=round(float(np.median(r))*100,1),p10=round(float(np.percentile(r,10))*100,1),p90=round(float(np.percentile(r,90))*100,1),verlust=round(float((r<0).mean())*100),dd10=round(float((dd<-.10).mean())*100))
o['boot']={a:boot(m) for a,m in (('wie Test',1),('Haelfte',.5),('Drittel',1/3),('kein',0))}; print(o['boot'])
o['eq']=[[str(t.date()),round(float(b),4),round(float(a),4)] for t,a,b in zip(PP.index[::5],(1+PP).cumprod().values[::5],(1+spy.reindex(PP.index).fillna(0)).cumprod().values[::5])]; o['eq'].append([str(PP.index[-1].date()),round(float((1+spy.reindex(PP.index).fillna(0)).prod()),4),round(float((1+PP).prod()),4)]); print('Ende',o['eq'][-1]); o['spy']=d(spy); json.dump(o,open(B+'out/final3.json','w'))
