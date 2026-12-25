"""A1: Stimmen die Uhrzeiten? Der US-Boersenstart (09:30 New York) ist die unruhigste Minute des Tages. Je Kalenderwoche pruefen, in welcher halben Stunde sie liegt - getrennt fuer Wochen mit abweichender Sommerzeit"""
import numpy as np,pandas as pd,sys
NY='America/New_York'
def fenster(y):
    s=lambda m:[d for d in pd.date_range(f'{y}-{m:02d}-01',periods=31) if d.month==m and d.dayofweek==6]
    return (s(3)[1],s(3)[-1]),(s(10)[-1],s(11)[0])
def korrigiert(d,ab=2019):
    t=d.index; add=np.zeros(len(t),int)
    for y in range(ab,2027):
        for a,b in fenster(y): add[(t>=a+pd.Timedelta(hours=17))&(t<b+pd.Timedelta(hours=17))]=1
    e=d.copy(); e.index=t+pd.to_timedelta(add,unit='h'); return e[~e.index.duplicated()].sort_index()
if __name__=='__main__':
    for p in ('nsxusd','spxusd'):
        r=pd.read_pickle(f'out/pruef/{p}_m1roh.pkl')
        for nm,d in (('roh',r),('korrigiert',korrigiert(r))):
            t=d.index.tz_localize('UTC').tz_convert(NY); x=pd.DataFrame({'ret':np.abs(np.log(d.c.values/d.o.values)),'m':t.hour*60+t.minute,'tag':t.normalize().tz_localize(None)}); x=x[x.tag.dt.dayofweek<5]
            v=x.pivot_table(index='tag',columns='m',values='ret'); f5=v.T.rolling(5).mean().T            # 5-Minuten-Unruhe
            wo=v.groupby([v.index.isocalendar().year,v.index.isocalendar().week]).mean(); 
            k=[]
            for (y,w),z in wo.iterrows():
                q={h:np.nanmean(z.reindex(range(h,h+5))) for h in (510,570,630)}; k.append((y,w,max(q,key=lambda a:q[a] if q[a]==q[a] else -1)))   # 08:30, 09:30, 10:30
            k=pd.DataFrame(k,columns=['j','w','best']); mon=[pd.Timestamp.fromisocalendar(int(a),int(b),3) for a,b in zip(k.j,k.w)]; k['mm']=[any(a<=m<b for a,b in fenster(m.year)) for m in mon]
            print(p,nm,'| Wochen mit Boersenstart als unruhigster Marke 09:30: normal',f"{(k.best[~k.mm]==570).mean()*100:.0f}% von {(~k.mm).sum()}",'| Umstellungswochen',{int(y):f"{(g.best==570).sum()}/{len(g)}" for y,g in k[k.mm].groupby('j')},flush=True)
