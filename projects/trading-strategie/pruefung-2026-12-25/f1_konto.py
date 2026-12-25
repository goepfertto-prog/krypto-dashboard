"""F1: Konto mit echten, festen Positionsgroessen: Groesse = Prozent vom Kontostand beim Einstieg, danach unveraendert (keine taegliche Anpassung). Dazu Kleinstgroessen und Steuern"""
from misch import *
def konto(X,g=GEW,start=500.,ab='2018-01-01',bis='2026-11-13',schritt=None,steuer=None):
    """schritt: kleinster Positionswert-Schritt in $ je Markt (abrunden). steuer: Satz auf Jahresgewinn"""
    ev=[]
    for k,(T,R) in X.items():
        if k not in g: continue
        for _,t in T.iterrows():
            if k=='Tag': a=t.tag+pd.Timedelta(minutes=570+t.ein); b=t.tag+pd.Timedelta(minutes=570+t.aus)
            else: a=pd.Timestamp(t.ein)+pd.Timedelta(hours=1); b=pd.Timestamp(t.aus); b=b.tz_localize(None) if b.tzinfo else b
            if pd.Timestamp(ab)<=a and b<=pd.Timestamp(bis)+pd.Timedelta(days=1): ev.append((a,1,k,len(ev),t.netto)); ev.append((b,0,k,ev[-1][3],t.netto))
    ev.sort(key=lambda e:(e[0],e[1])); K=start; off={}; hist=[]; ausgelassen=0
    for z,art,k,i,n in ev:
        if art==1:
            v=K*g[k]/(2 if k=='Krypto' else 1); s=(schritt or {}).get(k,0)
            if s: v=np.floor(v/s)*s; ausgelassen+=v==0
            off[i]=v
        elif i in off: K+=off.pop(i)*n; hist.append((z,K))
    h=pd.Series([b for _,b in hist],index=[a for a,_ in hist]); j=(h.index[-1]-h.index[0]).days/365.25; return K,(K/start)**(1/j)-1,float((h/h.cummax()-1).min()),ausgelassen,h
A=pd.read_pickle(B+'out/pruef/teile.pkl')
for nm in ('live','eins'):
    K_,pa,dd,_,h=konto(A[nm]); print(nm,'Konto 500 $ ->',round(K_),'$ |',round(pa*100,1),'%/J, Rueckgang auf Basis geschlossener Trades',round(dd*100,1),'% | taeglich angepasst waeren es',bilanz(mische(A[nm])[0])['pa'],'%/J')
    print('   je Jahr',{int(y):round((v.iloc[-1]/w-1)*100,1) for (y,v),w in zip(h.groupby(h.index.year),[500.]+[v.iloc[-1] for _,v in list(h.groupby(h.index.year))[:-1]])})
