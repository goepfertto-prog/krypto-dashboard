from echt import *; import b1_nasdaq as N,b1_krypto as K
def lage(p,s,start,ende,wochenende=False):
    alle=pd.date_range(start,ende,freq='D' if wochenende else 'B'); M=morgen(alle); P,_=preis(p,M,12); ok=~np.isnan(P); alle,M,P=alle[ok],M[ok],P[ok]; r=np.r_[P[1:]/P[:-1]-1,0]; tg=np.r_[np.diff(M)/(24*H),1]; w=np.zeros(len(P))
    for x,y in s:
        i=alle.searchsorted(x+pd.Timedelta(days=1)); j=alle.searchsorted(y+pd.Timedelta(days=1)) if y is not None else len(P)
        if i<j: w[i:j]=1
    return alle,w,r,(ZINS.reindex(alle,method='ffill').values+.04)*tg/365
def ertrag(w,r,z,k,fin): return w*r-(w*z if fin else 0)-np.abs(np.diff(np.r_[0,w]))*k
