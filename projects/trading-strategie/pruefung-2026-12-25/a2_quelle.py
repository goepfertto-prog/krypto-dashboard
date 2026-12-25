"""A2: Minutenkurse des Index-CFD gegen offizielle Tageskerzen der ETFs (Yahoo)"""
import numpy as np,pandas as pd; from daten import *
for p,e in (('nsxusd','QQQ'),('spxusd','SPY')):
    q=yahoo(e)['2010-11-15':'2026-11-13']; D=q.index; o=kurs(p,D+pd.Timedelta(hours=9,minutes=30),10); c=kurs(p,D+pd.Timedelta(hours=16),10); a=pd.Series(c/o-1,index=D); b=q.c/q.o-1; k=a.notna(); df=(a-b)[k]; f=np.array([any(x<=t<z for x,z in fenster(t.year)) for t in D])
    print(p,'Tage',len(D),'ohne Kurs',int((~k).sum()),'Korrelation Tag 9:30-16:00',round(np.corrcoef(a[k],b[k])[0,1],4),'mittlere Abweichung bp',round(df.mean()*1e4,2),'Streuung bp',round(df.std()*1e4,1),'| Umstellungswochen Korr.',round(np.corrcoef(a[k&f],b[k&f])[0,1],4),'Tage',int((k&f).sum()))
    print('   groesste Abweichungen',[(str(t.date()),round(x*100,2)) for t,x in df.reindex(df.abs().sort_values(ascending=False).index)[:10].items()]); print('   je Jahr Korr.',{int(y):round(np.corrcoef(a[k][g.index],b[g.index])[0,1],3) for y,g in df.groupby(df.index.year)})
    # Schlusskurs-Spruenge ueber Nacht: 16:00 -> naechster Tag 09:30
    n=pd.Series(o,index=D).shift(-1)/c-1; m=(q.o*q.ac/q.c).shift(-1)/q.ac-1; kk=n.notna()&m.notna(); print('   ueber Nacht Korr.',round(np.corrcoef(n[kk],m[kk])[0,1],4),'Abw. bp',round((n-m)[kk].mean()*1e4,2))
