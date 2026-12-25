"""Neu geschriebene Datenbasis fuer die Pruefung: Minutenkurse in New Yorker Zeit, unabhaengig von src/"""
import numpy as np,pandas as pd,functools
from a1_zeit import fenster
B='/home/claude/lab/'
@functools.lru_cache(None)
def m1(p):
    d=pd.read_pickle(B+f'out/pruef/{p}_m1roh.pkl'); t=d.index-pd.Timedelta(hours=5); a=np.zeros(len(t),int)          # Rohzeit = NY-Ortszeit
    for y in range(2019,2027):
        for x,z in fenster(y): a[(t>=x+pd.Timedelta(hours=12))&(t<z+pd.Timedelta(hours=12))]=1
    d=d.copy(); d.index=t+pd.to_timedelta(a,unit='h'); return d[~d.index.duplicated()].sort_index()
@functools.lru_cache(None)
def yahoo(s): return pd.read_pickle(B+f'data/yahoo/{s}.pkl')
def kurs(p,zeit,max_alt=30):
    """erster Kurs (Open der Minute) ab 'zeit' (NY), hoechstens max_alt Minuten spaeter, sonst nan"""
    d=m1(p); i=d.index.searchsorted(zeit); ok=(i<len(d)); j=np.minimum(i,len(d)-1); o=d.o.values[j].astype(float); w=(d.index.values[j]-np.asarray(zeit,dtype='datetime64[ns]'))/np.timedelta64(1,'m'); o[(~ok)|(w>max_alt)]=np.nan; return o
