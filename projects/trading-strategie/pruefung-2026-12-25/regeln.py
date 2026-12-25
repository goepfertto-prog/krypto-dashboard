"""Zweite, bewusst einfache Umsetzung der vier Regeln: Schritt fuer Schritt mit echten Zeitpunkten, ohne Code aus src/ oder aus dem Signal-Skript"""
import numpy as np,pandas as pd
def ibs_signale(d,ein=.2,aus=.8):
    """d: Tageskerzen h,l,c. Liste (Tag Einstiegssignal, Tag Ausstiegssignal)"""
    auf=None; T=[]
    for t,h,l,c in zip(d.index,d.h,d.l,d.c):
        x=.5 if h==l else (c-l)/(h-l)
        if auf is None and x<ein: auf=t
        elif auf is not None and x>aus: T.append((auf,t)); auf=None
    if auf is not None: T.append((auf,None))
    return T
def schnitt_signale(an):
    """an: Reihe True/False am Tagesschluss -> Liste (Tag an, Tag aus)"""
    auf=None; T=[]
    for t,x in an.items():
        if x and auf is None: auf=t
        elif not x and auf is not None: T.append((auf,t)); auf=None
    if auf is not None: T.append((auf,None))
    return T
def ema_einfach(x,n):
    a=2/(n+1); e=None; r=[]
    for i,v in enumerate(x): e=v if e is None else a*v+(1-a)*e; r.append(e if i>=n-1 else np.nan)
    return np.array(r)
def krypto_an(c,btc):
    s,l=ema_einfach(c.values,20),ema_einfach(c.values,50); m=btc.rolling(200,min_periods=200).mean(); f=(btc>m)&m.notna()
    return pd.Series([bool(a==a and b==b and a>b and f.get(t,False)) for a,b,t in zip(s,l,c.index)],index=c.index)
def gold_an(gdx,gld,n=50):
    i=gdx.index.intersection(gld.index); q=(gdx[i]/gld[i]); m=q.rolling(n,min_periods=n).mean(); return (q>m)&m.notna()
def bilanz(r,tage=252):
    e=(1+r).cumprod(); return dict(pa=round((e.iloc[-1]**(tage/len(r))-1)*100,1),sh=round(r.mean()/r.std()*tage**.5,2),dd=round((e/e.cummax()-1).min()*100,1))
