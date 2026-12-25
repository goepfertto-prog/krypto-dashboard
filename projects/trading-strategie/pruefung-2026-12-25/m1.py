"""Frisch geschrieben (nicht aus src/): HistData-Minutenkurse roh einlesen, Zeit -> UTC. Rohzeit = EST ohne Sommerzeit (UTC-5)."""
import zipfile,glob,io,sys,numpy as np,pandas as pd
def roh(p):
    T=[]
    for f in sorted(glob.glob(f'data/hist/{p}_*.zip')):
        z=zipfile.ZipFile(f)
        for n in z.namelist():
            if n.lower().endswith('.csv'):
                d=pd.read_csv(io.BytesIO(z.read(n)),sep=';',header=None,names=['t','o','h','l','c','v'],usecols=[0,1,2,3,4],dtype={'t':str}); d['t']=pd.to_datetime(d.t,format='%Y%m%d %H%M%S'); T.append(d)
    d=pd.concat(T).drop_duplicates('t').sort_values('t'); d['t']+=pd.Timedelta(hours=5); return d.set_index('t')   # UTC, noch ohne Korrektur
if __name__=='__main__':
    for p in sys.argv[1:]: d=roh(p); d.to_pickle(f'out/pruef/{p}_m1roh.pkl'); print(p,len(d),d.index[0],d.index[-1],flush=True)
