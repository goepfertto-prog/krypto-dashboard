"""E3: Wie viel vom Vorteil bleibt nach der Auswahl? 752 Tagesregeln: Auswahl nur nach 1. Haelfte, Ergebnis der 2. Haelfte. Gemessen als Vorsprung vor Halten desselben Marktes"""
import json,numpy as np,pandas as pd
A=[]
for w,gs in (('daily',('metalle','fx','btceth','krypto20','aktien')),('daily2',('gold','metalle','fx','btceth','index','krypto20','aktien'))):
    for g in gs:
        L=json.load(open(f'/home/claude/lab/out/{w}_{g}.json')); h=[x for x in L if x['fam']=='Vergleich' and x['m']=='long'][0]
        for x in L:
            if x['m']=='short' or x['fam']=='Vergleich' or (g=='fx' and x['s'].startswith('Nur ')): continue
            A.append(dict(g=g,s=x['s'],m=x['m'],a=x['sh_a'],b=x['sh_b'],ha=h['sh_a'],hb=h['sh_b'],inv=x['inv'],p=x['p'],nb=x['nb_min'] or 0))
d=pd.DataFrame(A); d['ea']=d.a-d.ha*np.minimum(1,d.inv**.5); d['eb']=d.b-d.hb*np.minimum(1,d.inv**.5)   # Vorsprung vor zufaelligem Long-Anteil gleicher Groesse
print('Regeln',len(d),'Korrelation 1./2. Haelfte Sharpe',round(d.a.corr(d.b),2),'Vorsprung',round(d.ea.corr(d.eb),2)); 
for nm,k in (('beste 5 % je Markt nach 1. Haelfte',.05),('beste 10 %',.10),('beste 25 %',.25)):
    T=pd.concat([g.nlargest(max(1,int(round(len(g)*k))),'a') for _,g in d.groupby('g')]); print(nm,len(T),'Sharpe 1. Haelfte',round(T.a.mean(),2),'2. Haelfte',round(T.b.mean(),2),'-> bleibt',f"{T.b.mean()/T.a.mean()*100:.0f}%",'| je Markt',{g:(round(x.a.mean(),2),round(x.b.mean(),2)) for g,x in T.groupby('g')}); print('    Vorsprung vor Zufall gleicher Dauer: 1.',round(T.ea.mean(),2),'2.',round(T.eb.mean(),2),f"-> bleibt {T.eb.mean()/T.ea.mean()*100:.0f}%")
