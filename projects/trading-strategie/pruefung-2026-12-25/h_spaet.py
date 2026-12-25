"""Spaeteinstieg: Bringt ein laufendes Signal ab Tag k noch so viel wie ab Tag 1? Ertrag je Haltetag nach Alter des Signals"""
from e1_hilf import *
def alter(p,s,start,ende,we=False,sig_ab=None):
    al,w,r,z=lage(p,s,start,ende,we); a=np.zeros(len(w),int); k=0
    for i,x in enumerate(w): k=k+1 if x else 0; a[i]=k
    return pd.DataFrame({'a':a,'r':r},index=al)
g=schnitt_signale(gold_an(yahoo('GDX').ac[:'2026-11-12'],yahoo('GLD').ac[:'2026-11-12'])); d=alter('xauusd',g,'2009-03-16','2026-11-13')
def tab(nm,d,B_): print(nm,'| nicht investiert',round(d.r[d.a==0].mean()*1e4,1),'bp/Tag |',{f'Tag {x}-{y}':(round(d.r[(d.a>=x)&(d.a<=y)].mean()*1e4,1),int(((d.a>=x)&(d.a<=y)).sum())) for x,y in B_})
tab('Gold',d,((1,1),(2,3),(4,5),(6,10),(11,20),(21,40),(41,999)))
for b in ('BTC','ETH'): tab(b,alter(b,schnitt_signale(K.an[b]),'2018-01-01','2026-11-29',True),((1,1),(2,5),(6,10),(11,20),(21,40),(41,80),(81,999)))
for p,e in (('nsxusd','QQQ'),('spxusd','SPY')): q=yahoo(e); q=q[(q.h>0)&(q.l>0)]['2010-06':'2026-11-12']; tab(e,alter(p,ibs_signale(q),'2010-11-15','2026-11-13'),((1,1),(2,2),(3,3),(4,5),(6,10),(11,99)))
