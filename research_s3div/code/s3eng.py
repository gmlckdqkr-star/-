"""S3 engine (PRECOMMIT_S3.md). <=2014 only. Daily, vectorised over paths, worlds from df5lib."""
import os, sys, json, numpy as np, pandas as pd
os.environ.setdefault('NUMBA_CACHE_DIR', '/tmp/s3w/nb')
sys.path.insert(0, '/mnt/project-files/research/df1/code')
import df5lib as L
from scipy.optimize import nnls

END = pd.Timestamp('2014-12-31'); WARM = 300
D = '/mnt/project-files/research/s3div/data/'
CLEAN = '/mnt/project-files/research/df5/data/clean/'
IND = ['STAP', 'UTIL', 'HLTH', 'FIN', 'ENER', 'MANU', 'SHOP', 'TELE', 'TECH']
KF = {'STAP': 'NoDur', 'UTIL': 'Utils', 'HLTH': 'Hlth', 'FIN': 'Money', 'ENER': 'Enrgy', 'MANU': 'Manuf', 'SHOP': 'Shops',
      'TELE': 'Telcm', 'TECH': 'BusEq'}
ER = {'STAP': .0015, 'UTIL': .0015, 'HLTH': .0015, 'B10': .0015, 'TBILL': .0010, 'QQQ': .0020, 'DIV': 0.0}
TAXI, TAXG = 0.154, 0.22

def _csv(p):
    s = pd.read_csv(p, parse_dates=['date']).set_index('date')['r'].astype(float)
    return s[s.index <= END]

_CACHE = {}
def raw_series():
    if _CACHE: return _CACHE
    S = {k: _csv(CLEAN + k + '.csv') for k in IND + ['DIV']}
    tr = pd.read_csv(D + 'kf12_tr_m.csv', index_col=0, parse_dates=True); px = pd.read_csv(D + 'kf12_px_m.csv', index_col=0, parse_dates=True)
    inc_m = (tr - px)
    # DIV income on ex-dates (VEIPX Dec -> Sep amount of same year; SCHD from its first dividend)
    def divs(s):
        d = pd.read_csv(D + s + '_div.csv', index_col=0, parse_dates=True)['div']
        c = pd.read_csv(D + s + '_close.csv', index_col=0, parse_dates=True)['close']
        return d, c
    dv, cv = divs('VEIPX'); ds, cs = divs('SCHD')
    dv = dv.copy()
    for y in sorted(set(dv.index.year)):
        dec = dv[(dv.index.year == y) & (dv.index.month == 12)]; sep = dv[(dv.index.year == y) & (dv.index.month == 9)]
        if len(dec) and len(sep): dv.loc[dec.index] = float(sep.iloc[0])
    sw = pd.Timestamp('2011-10-21')
    def yld(d, c):
        prev = c.shift(1)
        out = {}
        for t, a in d.items():
            pc = prev.reindex([t]).iloc[0] if t in prev.index else c[c.index < t].iloc[-1]
            out[t] = a / pc
        return pd.Series(out)
    ydiv = pd.concat([yld(dv[dv.index < sw], cv), yld(ds[ds.index >= sw], cs)]).sort_index()
    _CACHE.update(S=S, inc_m=inc_m, ydiv=ydiv, kftr=tr)
    return _CACHE

def style_fit():
    """DIV monthly TR on industry monthly TR (from the daily files), 1988-04..2014-12, w>=0, sum 1."""
    C = raw_series(); S = C['S']
    m = lambda s: (1 + s).resample('ME').prod() - 1
    Y = m(S['DIV'].loc['1988-04-01':]); X = pd.concat([m(S[k]) for k in IND], axis=1, keys=IND).loc[Y.index]
    A = np.vstack([X.values, 1e3 * np.ones(len(IND))]); b = np.r_[Y.values, 1e3]
    w, _ = nnls(A, b); w = w / w.sum()
    fit = X.values @ w; r2 = 1 - ((Y.values - fit) ** 2).sum() / ((Y.values - Y.values.mean()) ** 2).sum()
    te = float(np.std(Y.values - fit) * np.sqrt(12))
    return dict(zip(IND, w.round(6).tolist())), float(r2), te

def source_assets(idx, w_style):
    """daily total return and income on a source calendar idx (DatetimeIndex) for DIV + sleeves"""
    C = raw_series(); S = C['S']; inc_m = C['inc_m']
    out = {}
    ym = idx.to_period('M'); nd = pd.Series(1, index=idx).groupby(ym).transform('sum').values
    def kfinc(k):
        s = inc_m[KF[k]]; s.index = s.index.to_period('M')
        return s.reindex(ym).values / nd
    for k in IND:
        tr = S[k].reindex(idx).values; out[k] = (tr, np.nan_to_num(kfinc(k)))
    # DIV: actual where available, style proxy before
    tr = S['DIV'].reindex(idx).values.copy(); inc = np.zeros(len(idx))
    yd = C['ydiv']; pos = idx.searchsorted(yd.index)
    for p_, v in zip(pos, yd.values):
        if p_ < len(idx): n = min(63, len(idx) - p_); inc[p_:p_ + n] += v / 63.0
    have = ~np.isnan(tr)
    ptr = sum(w * np.nan_to_num(out[k][0]) for k, w in w_style.items()); pinc = sum(w * out[k][1] for k, w in w_style.items())
    first = idx.searchsorted(S['DIV'].first_valid_index())
    tr = np.where(np.arange(len(idx)) < first, ptr, np.nan_to_num(tr)); inc = np.where(np.arange(len(idx)) < first, pinc, inc)
    out['DIV'] = (tr, inc); out['DEF3'] = None
    out['_div_proxy_days'] = int(first)
    return out

def world_assets(wname, w_style, conv='RAW', real88=False):
    """dict id -> (RET (P,T) net of expense, INC (P,T)); conv RAW or N1"""
    w = L.world(wname); m = w['m']; ii = np.asarray(w['ii']); idx = w['S'].index
    P, T = m['r'].shape
    # source arrays for engine series (scatter path values back to source index; t=0 skipped)
    def src(a):
        s = np.full(len(idx), np.nan); a = np.asarray(a, float)
        s[ii[:, 1:].ravel()] = a[:, 1:].ravel(); return s
    rf_s, rb_s, cp_s, r_s = src(m['rf']), src(m['rb']), src(m['cpn']), src(m['r'])
    spx_s = w['S']['SPX'].values.astype(float)
    A = source_assets(idx, w_style)
    if real88:
        j0 = int(idx.searchsorted(pd.Timestamp('1988-04-01'))) - WARM
        ii = np.arange(j0, len(idx))[None, :]
    g = lambda s: np.nan_to_num(np.asarray(s, float)[ii])
    out = {}
    out['QQQ'] = (g(r_s) + 0.0055 / 252 - ER['QQQ'] / 252, np.full(ii.shape, 0.0055 / 252))
    out['TBILL'] = (g(rf_s) - ER['TBILL'] / 252, g(rf_s))
    rb = g(rb_s); rf = g(rf_s)
    sel = np.zeros(ii.shape, bool); sel[:, WARM:] = True
    spx = g(spx_s); mspx = spx[sel].mean()
    sh_b = (rb - rf)[sel].mean() if conv == 'N1' else 0.0
    out['B10'] = (rb - sh_b - ER['B10'] / 252, g(cp_s))
    for k in ['DIV', 'STAP', 'UTIL', 'HLTH']:
        tr, inc = A[k]; a = g(tr); sh = (a[sel].mean() - mspx) if conv == 'N1' else 0.0
        out[k] = (a - sh - ER[k] / 252, g(inc))
    meta = dict(world=wname, conv=conv, real88=real88, P=int(ii.shape[0]), T=int(ii.shape[1]), shift_B10=float(sh_b),
                div_proxy_days=A['_div_proxy_days'], start=str(idx[ii[0, WARM]].date()) if real88 else None,
                end=str(idx[ii[0, -1]].date()) if real88 else None)
    return out, meta

CANDS = {
    'SCHD': ({'DIV': 1.0}, []), 'QQQ': ({'QQQ': 1.0}, []),
    'S01': ({'UTIL': 1.0}, []), 'S02': ({'STAP': 1 / 3, 'UTIL': 1 / 3, 'HLTH': 1 / 3}, []),
    'S03': ({'DIV': .5, 'UTIL': .5}, []), 'S04': ({'DIV': .7, 'B10': .3}, []), 'S05': ({'DIV': .6, 'B10': .4}, []),
    'S06': ({'DIV': .5, 'UTIL': .25, 'B10': .25}, []), 'S07': ({'STAP': .7 / 3, 'UTIL': .7 / 3, 'HLTH': .7 / 3, 'B10': .3}, []),
    'S08': ({'DIV': .8, 'TBILL': .2}, []), 'S09': ({'DIV': 1.0}, ['DIV']), 'S10': ({'DIV': .7, 'B10': .3}, ['DIV']),
    'S11': ({'DIV': .5, 'UTIL': .5}, ['DIV', 'UTIL']), 'S12': ({'UTIL': .5, 'STAP': .25, 'B10': .25}, []),
}

def run(assets, cand, mode, cost=0.003, horizons=(5, 10, 20), full=False, D=0.25):
    wt, trend = CANDS[cand]
    ids = list(wt.keys())
    if trend and 'TBILL' not in ids: ids = ids + ['TBILL']
    K = len(ids); tb = ids.index('TBILL') if 'TBILL' in ids else -1
    R = np.stack([assets[k][0] for k in ids], 2); I = np.stack([assets[k][1] for k in ids], 2)
    P, T, _ = R.shape
    W0 = np.array([wt.get(k, 0.0) for k in ids])
    tl = [ids.index(k) for k in trend]
    above = {}
    for j in tl:   # level vs 200d SMA, known at t-1
        lv = np.cumprod(1 + R[:, :, j], 1); sma = L.roll_mean(lv, 200)
        ab = lv >= np.nan_to_num(sma, nan=0.0); above[j] = np.c_[np.ones((P, 1), bool), ab[:, :-1]]
    Tend = T if full else WARM + max(horizons) * 252
    on = np.ones((P, K), bool)
    def wcur():
        w = np.where(on, W0[None, :], 0.0)
        if tb >= 0: w[:, tb] += (W0[None, :] * (~on)).sum(1)
        return w
    if tl:
        for j in tl: on[:, j] = above[j][:, WARM]
    v = wcur() * (1 - cost); b = v.copy(); real = np.zeros(P); taken = np.zeros(P)
    ny = int(np.ceil((Tend - WARM) / 252)); yinc = np.zeros((P, ny))
    peak = v.sum(1); mdd = np.zeros(P); res = {}
    def trade(target):
        nonlocal v, b, real
        d = target - v; sell = np.minimum(d, 0); buy = np.maximum(d, 0)
        frac = np.where(v > 0, -sell / np.maximum(v, 1e-300), 0.0)
        real += (-sell - b * frac).sum(1); b = b * (1 - frac); v = v + sell
        tc = cost * (buy.sum(1) - sell.sum(1)); scale = np.where(buy.sum(1) > 0, 1 - tc / np.maximum(buy.sum(1), 1e-300), 1.0)
        buy = buy * scale[:, None]; v = v + buy; b = b + buy
    chk = {WARM + h * 252: h for h in horizons}
    if full: chk = {Tend: round((Tend - WARM) / 252, 3)}
    for t in range(WARM, Tend):
        inc = (v * I[:, t, :]).sum(1) * (1 - TAXI)
        v = v * (1 + R[:, t, :] - I[:, t, :])
        y = (t - WARM) // 252; yinc[:, y] += inc
        if mode == 'take': taken += inc
        else:
            add = wcur() * (inc * (1 - cost))[:, None]; v = v + add; b = b + add
        tot = v.sum(1); peak = np.maximum(peak, tot); mdd = np.minimum(mdd, tot / peak - 1)
        if tl and (t - WARM) % 21 == 0 and t > WARM:
            new = on.copy()
            for j in tl: new[:, j] = above[j][:, t + 1] if t + 1 < T else on[:, j]
            if (new != on).any():
                on = new; trade(v.sum(1)[:, None] * wcur())
        if t + 1 in chk:
            h = chk[t + 1]; V = v.sum(1) * (1 - cost); B = b.sum(1)
            after = V - TAXG * np.maximum(V - B + real - D, 0)
            hh = (t + 1 - WARM) / 252
            yrs = yinc[:, :int(round(hh))] if not full else yinc
            drop = np.zeros(P)
            if yrs.shape[1] > 1:
                prev = yrs[:, :-1]; cur = yrs[:, 1:]
                drop = np.max(np.where(prev > 0, 1 - cur / np.maximum(prev, 1e-300), 0), 1)
            res[h] = dict(cagr=after ** (1 / hh) - 1 if mode == 'reinvest' else (after + taken) ** (1 / hh) - 1,
                          mdd=mdd.copy(), income=yrs.sum(1), drop=np.maximum(drop, 0), last_inc=yrs[:, -1].copy(),
                          yinc=yrs.copy() if full else None)
        if (t - WARM + 1) % 252 == 0 and t + 1 < Tend:
            tax = TAXG * np.maximum(real - D, 0)
            unused = D - np.maximum(real, 0); real[:] = 0
            f = 1 - tax / np.maximum(v.sum(1), 1e-300); v = v * f[:, None]; b = b * f[:, None]
            V = v.sum(1); G = V - b.sum(1)
            g = np.where((unused > 0) & (G > 0), np.minimum(unused, G), 0.0)
            frac = np.where(G > 0, g / np.maximum(G, 1e-300), 0.0)        # share of holdings sold and re-bought
            ok = TAXG * g > 2 * cost * frac * V
            frac = np.where(ok, frac, 0.0)
            b = b * (1 - frac[:, None]) + v * frac[:, None]; v = v * (1 - 2 * cost * frac[:, None])
            trade(v.sum(1)[:, None] * wcur())
    return res

def summ(r):
    q = lambda a, p: float(np.percentile(a, p))
    return dict(cagr=q(r['cagr'], 50), cagr_p10=q(r['cagr'], 10), mdd_med=q(r['mdd'], 50), mdd_p10=q(r['mdd'], 10),
                inc_med=q(r['income'], 50), drop_p90=q(r['drop'], 90), drop_med=q(r['drop'], 50), last_inc_med=q(r['last_inc'], 50),
                ploss=float((r['cagr'] < 0).mean()))
