import sys; sys.path.insert(0,'/mnt/project-files/research/df1/code')
import pandas as pd, numpy as np, df5lib as L
w=L.world('P'); S=w['S']; m=w['m']; ii=np.asarray(w['ii']); idx=S.index
rf=np.full(len(idx),np.nan); rf[ii[:,1:].ravel()]=np.asarray(m['rf'])[:,1:].ravel(); rf=pd.Series(rf,idx).fillna(0)
ndx=np.full(len(idx),np.nan); ndx[ii[:,1:].ravel()]=np.asarray(m['r'])[:,1:].ravel(); ndx=pd.Series(ndx,idx).fillna(0)+0.0055/252
spx=S['SPX'].astype(float)
pp=pd.read_csv('/mnt/project-files/research/volprem/data/PPUT_le2014.csv',parse_dates=['DATE']).set_index('DATE')['PPUT'].pct_change()
d=pd.concat([spx,pp,rf,ndx],axis=1,keys=['spx','pp','rf','ndx']).loc['1986-07-01':'2014-12-31'].dropna()
ov=d.pp-d.spx   # put overlay per 1x notional (actual PPUT minus SPX TR)
def st(r):
    lv=(1+r).cumprod(); y=len(r)/252; return round((lv.iloc[-1]**(1/y)-1)*100,1), round(((lv/lv.cummax())-1).min()*100,0)
print('SPX',st(d.spx),'PPUT',st(d.pp),'NDX(QQQ)',st(d.ndx), 'overlay ann mean %.2f%%'%(ov.mean()*252*100))
for Lv in [1.25,1.5,2.0]:
    for base,nm in [(d.spx,'SPX'),(d.ndx,'NDX')]:
        r=Lv*base-(Lv-1)*d.rf-(Lv-1)*0.01/252+Lv*ov
        print(nm,Lv,'levered+puts',st(r),' levered no puts',st(Lv*base-(Lv-1)*d.rf-(Lv-1)*0.01/252))
