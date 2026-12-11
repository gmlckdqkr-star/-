import pandas as pd, os
E=pd.Timestamp('2014-12-31')
def kf(path, title, fmt):
    L=open(path).read().splitlines()
    i0=[i for i,l in enumerate(L) if title in l][0]
    hdr=[h.strip() for h in L[i0+1].split(',')]; rows=[]
    n=len(fmt.replace('%',''))+ (2 if fmt=='%Y%m%d' else 0)
    for l in L[i0+2:]:
        p=l.split(',')
        if len(p)<2 or not p[0].strip().isdigit(): break
        rows.append(p)
    df=pd.DataFrame([[float(x) for x in r[1:]] for r in rows],index=[r[0].strip() for r in rows],columns=hdr[1:])
    df.index=pd.to_datetime(df.index,format=fmt)
    if fmt=='%Y%m': df.index=df.index+pd.offsets.MonthEnd(0)
    df=df[df.index<=E]/100.0
    assert (df>-0.99).all().all()
    return df
a=kf('raw/Portfolios_Formed_on_D-P.csv','Value Weight Returns -- Monthly','%Y%m'); b=kf('raw/Portfolios_Formed_on_D-P_Wout_Div.csv','Value Weight Returns -- Monthly','%Y%m')
assert (a.index==b.index).all()
a.to_csv('data/kfdp_tr_m.csv'); b.to_csv('data/kfdp_px_m.csv')
d=kf('raw/12_Industry_Portfolios_Daily.csv','Average Value Weighted Returns -- Daily','%Y%m%d'); d.to_csv('data/kf12_tr_d.csv')
print(a.index.min(),a.index.max(),d.index.min(),d.index.max(), d.shape)
print('DP income 1986-2014 ann:', ((a-b).loc['1986':]*12).mean().round(4).to_dict())
