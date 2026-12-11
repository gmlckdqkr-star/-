import pandas as pd, numpy as np, json, io, hashlib, os
def kf_vw(path):
    L=open(path).read().splitlines()
    i0=[i for i,l in enumerate(L) if 'Average Value Weighted Returns -- Monthly' in l][0]
    hdr=[h.strip() for h in L[i0+1].split(',')]; rows=[]
    for l in L[i0+2:]:
        p=l.split(',')
        if len(p)<2 or not p[0].strip().isdigit() or len(p[0].strip())!=6: break
        rows.append(p)
    df=pd.DataFrame([[float(x) for x in r[1:]] for r in rows],index=[r[0].strip() for r in rows],columns=hdr[1:])
    df.index=pd.to_datetime(df.index,format='%Y%m')+pd.offsets.MonthEnd(0)
    return df[df.index<=pd.Timestamp('2014-12-31')]/100.0
a=kf_vw('raw/12_Industry_Portfolios.csv'); b=kf_vw('raw/12_Industry_Portfolios_Wout_Div.csv')
assert (a.index==b.index).all(); inc=a-b
os.makedirs('data',exist_ok=True); a.to_csv('data/kf12_tr_m.csv'); b.to_csv('data/kf12_px_m.csv')
print(a.index.min(),a.index.max(), 'income ann mean 1986-2014:', (inc.loc['1986':]*12).mean().round(4).to_dict())
def yj(s):
    d=json.load(open(f'raw/{s}.json'))['chart']['result'][0]; ev=d.get('events',{})
    div=pd.Series({pd.Timestamp(int(k),unit='s').normalize():v['amount'] for k,v in ev.get('dividends',{}).items()}).sort_index()
    cg=pd.Series({pd.Timestamp(int(k),unit='s').normalize():v['amount'] for k,v in ev.get('capitalGains',{}).items()},dtype=float,index=pd.DatetimeIndex([])).sort_index() if not ev.get('capitalGains') else pd.Series({pd.Timestamp(int(k),unit='s').normalize():v['amount'] for k,v in ev['capitalGains'].items()}).sort_index()
    ts=pd.to_datetime(d['timestamp'],unit='s').normalize(); cl=pd.Series(d['indicators']['quote'][0]['close'],index=ts)
    E=pd.Timestamp('2014-12-31'); div=div[div.index<=E]; cg=cg[cg.index<=E]; cl=cl[cl.index<=E].dropna()
    return div,cg,cl
for s in ['VEIPX','SCHD']:
    div,cg,cl=yj(s); print(s,len(div),div.index.min(),div.index.max(),'capgain events',len(cg), 'closes',cl.index.min())
    pd.DataFrame({'div':div}).to_csv(f'data/{s}_div.csv'); pd.DataFrame({'cg':cg}).to_csv(f'data/{s}_cg.csv'); pd.DataFrame({'close':cl}).to_csv(f'data/{s}_close.csv')
