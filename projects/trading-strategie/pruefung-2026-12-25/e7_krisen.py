"""E6/E7/F: Abhaengigkeit von wenigen Trades, Krisen, Schock, verpasste Signale, Konto mit festen Positionen"""
from misch import *; rng=np.random.default_rng(9)
A=pd.read_pickle(B+'out/pruef/teile.pkl'); X=A['live']; P,Z=mische(X); 
print('Mischung live gehebelt: schlechteste Tage',[(str(t.date()),round(v*100,1)) for t,v in P.nsmallest(5).items()],'schlechteste Monate',[(str(t.date())[:7],round(v*100,1)) for t,v in ((1+P).resample('ME').prod()-1).nsmallest(5).items()])
print('ohne beste n Tage',{n:round(((1+P.drop(P.nlargest(n).index)).prod()**(252/len(P))-1)*100,1) for n in (1,5,10,20)},'| bester Tag',str(P.idxmax().date()),round(P.max()*100,1))
for k in ('US100','US500','Gold','Krypto'): T=X[k][0]; s=T.netto.sort_values(ascending=False); print(' ',k,'Trades',len(T),'Anteil der 5 besten Trades am Gesamtgewinn',f"{s[:5].sum()/T.netto.sum()*100:.0f}%")
L={k:v for k,v in GEW.items() if k!='Krypto'}; Pl,Zl=mische(X,L,'2010-12-06')
for nm,a,b in (('August 2011','2011-07-22','2011-10-04'),('August 2015','2015-08-17','2015-09-30'),('Februar 2018','2018-01-26','2018-02-09'),('Dezember 2018','2018-12-03','2018-12-24'),('Corona 2020','2020-02-19','2020-03-23'),('2022','2022-01-03','2022-10-14'),('April 2025','2025-04-02','2025-04-08')):
    q=yahoo('SPY').ac; print(f"  {nm:14s} S&P {((q[:b].iloc[-1]/q[:a].iloc[-1])-1)*100:6.1f}% | Mischung ohne Krypto {((1+Pl[a:b]).prod()-1)*100:5.1f}%",{c:round(((1+Zl[c][a:b]).prod()-1)*100,1) for c in Zl})
m=(1+Z).resample('ME').prod()-1; print('Monate, in denen n Regeln verlieren',(m<0).sum(axis=1).value_counts().sort_index().to_dict(),'von',len(m))
w=pd.DataFrame({c:(Z[c]!=0) for c in Z}); print('gleichzeitig investiert (Anteil Tage)',{c:round(w[c].mean(),2) for c in w}); ex=(w[['US100','US500']]*.2).sum(axis=1)+w.Gold*.4+w.Krypto*.1+w.Tag*.5; print('Positionswert in % vom Konto: Mittel',round(ex.mean()*100),'ueber 100 %:',f"{(ex>1).mean()*100:.0f}% der Tage"); on=(w[['US100','US500']]*.2).sum(axis=1)+w.Gold*.4; print('nur ueber Nacht bei Capital.com (Index+Gold): max',round(on.max()*100),'% ')
print('Schock an einem Tag, alles offen: US-Indizes -20 %, Gold -10 %, Krypto -40 %, Tagestrend Notstop -0,8 % ->',round(-.4*.2*100-.4*.10*100-.1*.4*100-.5*.008*100,1),'% vom Konto')
# verpasste Signale
r=[]
for miss in (0,.2,.4):
    sh=[]
    for _ in range(60 if miss else 1):
        Y={}
        for k,(T,R) in X.items():
            if k=='Tag': keep=rng.random(len(T))>=miss; s=T[keep].groupby('tag').netto.sum(); Y[k]=(T,s.reindex(R.index).fillna(0))
            elif k=='Krypto': Y[k]=(T,R if not miss else R*0+R*(1-miss))
            else:
                q=R.copy(); 
                for _,t in T.iterrows():
                    if rng.random()<miss: q[t.ein:t.aus.tz_localize(None) if t.aus.tzinfo else t.aus]=0
                Y[k]=(T,q)
        Q=mische(Y)[0]; sh.append((bilanz(Q)['pa'],bilanz(Q)['sh']))
    r.append((miss,round(np.mean([a for a,_ in sh]),1),round(np.mean([b for _,b in sh]),2),round(np.min([a for a,_ in sh]),1)))
print('verpasste Signale: (Anteil, Ertrag %/J, Sharpe, schlechtester Fall)',r)
