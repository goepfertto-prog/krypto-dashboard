from misch import *
def krypto(stop,start='2017-10-08',k_=.0028):
    R=[];T=[]
    for b in ('BTC','ETH'): t,r=lauf(b,schnitt_signale(K.an[b]['2017-10-07':]),start,'2026-11-29',wochenende=True,fin=None,kosten=k_,stop=stop,slip=1e-3); R.append(r); T.append(t)
    i=R[0].index.intersection(R[1].index); return pd.concat(T),(R[0].reindex(i).fillna(0)+R[1].reindex(i).fillna(0))/2
