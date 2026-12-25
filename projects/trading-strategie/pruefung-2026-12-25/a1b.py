"""Rohzeit (als New Yorker Ortszeit gelesen): in welcher Marke liegt der Boersenstart je Woche? Danach Vergleich mit der bisher benutzten korrigierten Fassung data/nsxusd_m5ny.pkl"""
import warnings; warnings.filterwarnings('ignore'); import numpy as np,pandas as pd
from a1_zeit import fenster
for p in ('nsxusd','spxusd'):
    d=pd.read_pickle(f'/home/claude/lab/out/pruef/{p}_m1roh.pkl'); t=d.index-pd.Timedelta(hours=5)      # zurueck zur Rohzeit der Datei
    x=pd.DataFrame({'r':np.abs(np.log(d.c.values/d.o.values)),'m':t.hour*60+t.minute,'tag':t.normalize()}); x=x[(x.tag.dt.dayofweek<5)&x.m.between(480,660)]; v=x.pivot_table(index='tag',columns='m',values='r')
    R=[]
    for (y,w),z in v.groupby([v.index.isocalendar().year,v.index.isocalendar().week]):
        z=z.mean(); q={h:z.reindex(range(h,h+5)).mean() for h in (510,570,630)}; b=max(q,key=lambda a:-1 if q[a]!=q[a] else q[a]); m=pd.Timestamp.fromisocalendar(int(y),int(w),3); R.append((m,b,any(a<=m<c for a,c in fenster(m.year)),q[b]/np.nanmedian(list(q.values()))))
    R=pd.DataFrame(R,columns=['mi','best','mm','klar']); R['j']=R.mi.dt.year
    n=R[~R.mm]; print(p,'Rohzeit, normale Wochen: 09:30 vorn',f"{(n.best==570).sum()}/{len(n)}",'| Ausreisser',[(str(a.date()),b) for a,b in zip(n.mi[n.best!=570],n.best[n.best!=570])][:12]); print('   Umstellungswochen Marke vorn',{int(y):list(g.best) for y,g in R[R.mm].groupby('j')})
    # bisherige Fassung
    k=pd.read_pickle(f'/home/claude/lab/data/{p}_m5ny.pkl'); t=k.index.tz_localize(None); x=pd.DataFrame({'r':np.abs(np.log(k.c.values/k.o.values)),'m':t.hour*60+t.minute,'tag':t.normalize()}); x=x[(x.tag.dt.dayofweek<5)&x.m.isin((510,570,630))]; v=x.pivot_table(index='tag',columns='m',values='r'); g=v.groupby([v.index.isocalendar().year,v.index.isocalendar().week]).mean(); b=g.idxmax(axis=1); m=[pd.Timestamp.fromisocalendar(int(a),int(c),3) for a,c in g.index]; f=np.array([any(a<=z<c for a,c in fenster(z.year)) for z in m])
    print('   benutzte Fassung: 09:30 vorn normal',f"{(b[~f]==570).sum()}/{(~f).sum()}",'Umstellungswochen',f"{(b[f]==570).sum()}/{f.sum()}",[(str(z.date()),int(c)) for z,c in zip(np.array(m)[f],b[f]) if c!=570])
