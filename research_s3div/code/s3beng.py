"""S3B engine (PRECOMMIT_S3B.md). Extends the locked S3 engine (s3eng.py, unchanged) with KF D/P portfolios, KF 12-industry
daily sleeves and yield rotation. <=2014 only."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/mnt/project-files/research/s3div/code')
import s3eng as E
from scipy.optimize import nnls
L = E.L; WARM = E.WARM; D = E.D; END = E.END
K12 = ['NoDur', 'Durbl', 'Manuf', 'Enrgy', 'Chems', 'BusEq', 'Telcm', 'Utils', 'Shops', 'Hlth', 'Money']   # 'Other' excluded
DP = {'HI30': ['Hi 30'], 'QNT4': ['Qnt 4'], 'DEC789': ['7-Dec', '8-Dec', '9-Dec']}

_C = {}
def kfdata():
    if _C: return _C
    d = pd.read_csv(D + 'kf12_tr_d.csv', index_col=0, parse_dates=True)
    tr = pd.read_csv(D + 'kf12_tr_m.csv', index_col=0, parse_dates=True); px = pd.read_csv(D + 'kf12_px_m.csv', index_col=0, parse_dates=True)
    dtr = pd.read_csv(D + 'kfdp_tr_m.csv', index_col=0, parse_dates=True); dpx = pd.read_csv(D + 'kfdp_px_m.csv', index_col=0, parse_dates=True)
    _C.update(d=d[d.index <= END], inc12=(tr - px), dtr=dtr, dinc=(dtr - dpx))
    return _C

def _spread(inc_m, idx):
    ym = idx.to_period('M'); nd = pd.Series(1, index=idx).groupby(ym).transform('sum').values
    s = inc_m.copy(); s.index = s.index.to_period('M')
    return np.nan_to_num(s.reindex(ym).values / nd)

def dp_daily(name, idx):
    """daily TR for a KF D/P portfolio: shape from a KF12 daily style fit, scaled so each month compounds to the exact KF month"""
    C = kfdata(); cols = DP[name]
    R_m = C['dtr'][cols].mean(1); I_m = C['dinc'][cols].mean(1)
    d = C['d'][K12 + ['Other']]
    dm = (1 + d).resample('ME').prod() - 1
    X = dm.loc[R_m.index]; A = np.vstack([X.values, 1e3 * np.ones(X.shape[1])]); b = np.r_[R_m.values, 1e3]
    w, _ = nnls(A, b); w = w / w.sum()
    shape = pd.Series(d.values @ w, index=d.index)
    mon = shape.index.to_period('M'); prod = (1 + shape).groupby(mon).transform('prod')
    n = pd.Series(1, index=shape.index).groupby(mon).transform('sum')
    tgt = R_m.copy(); tgt.index = tgt.index.to_period('M'); tgt = tgt.reindex(mon).values
    c = ((1 + tgt) / prod.values) ** (1 / n.values)
    r = (1 + shape.values) * c - 1
    s = pd.Series(r, index=shape.index).reindex(idx).values
    return s, _spread(I_m, idx), dict(zip(K12 + ['Other'], w.round(4).tolist()))

def world_assets2(wname, w_style, conv='RAW', real88=False):
    A, meta = E.world_assets(wname, w_style, conv, real88)
    w = L.world(wname); m = w['m']; idx = w['S'].index; ii = np.asarray(w['ii'])
    if real88:
        j0 = int(idx.searchsorted(pd.Timestamp('1988-04-01'))) - WARM; ii = np.arange(j0, len(idx))[None, :]
    g = lambda s: np.nan_to_num(np.asarray(s, float)[ii])
    sel = np.zeros(ii.shape, bool); sel[:, WARM:] = True
    spx = g(w['S']['SPX'].values.astype(float)); mspx = spx[sel].mean()
    C = kfdata(); dd = C['d'].reindex(idx)
    meta['nan_kf12'] = int(dd[K12].isna().sum().sum())
    def put(key, tr, inc, er=0.0015):
        a = g(tr); sh = (a[sel].mean() - mspx) if conv == 'N1' else 0.0
        A[key] = (a - sh - er / 252, g(inc))
    for k in K12: put('I_' + k, dd[k].values, _spread(C['inc12'][k], idx))
    meta['dp_style'] = {}
    for k in DP:
        tr, inc, sw = dp_daily(k, idx); put(k, tr, inc); meta['dp_style'][k] = sw
    return A, meta

C3 = lambda **kw: kw
DEF3 = {'STAP': 1 / 3, 'UTIL': 1 / 3, 'HLTH': 1 / 3}
def mix(*parts):
    out = {}
    for wgt, d in parts:
        for k, v in d.items(): out[k] = out.get(k, 0) + wgt * v
    return out
ROTU = ['I_' + k for k in K12]
CANDS = {
    'SCHD': dict(w={'DIV': 1.0}), 'QQQ': dict(w={'QQQ': 1.0}), 'S02': dict(w=DEF3),
    'B01': dict(w={'HI30': 1.0}), 'B02': dict(w={'QNT4': 1.0}), 'B03': dict(w={'DEC789': 1.0}),
    'B04': dict(w=mix((.5, {'HI30': 1}), (.5, DEF3))), 'B05': dict(w=mix((.5, {'QNT4': 1}), (.5, DEF3))),
    'B06': dict(w=mix((.5, {'DIV': 1}), (.5, DEF3))), 'B07': dict(w={'STAP': .25, 'UTIL': .25, 'HLTH': .25, 'I_Telcm': .25}),
    'B08': dict(w={'STAP': .3, 'UTIL': .4, 'HLTH': .3}),
    'B09': dict(rot=3, every=252, score='y'), 'B10': dict(rot=4, every=252, score='y'),
    'B11': dict(rot=4, every=252, score='yv'), 'B12': dict(rot=3, every=252, score='yv'), 'B13': dict(rot=4, every=63, score='y'),
    'B14': dict(rot=3, every=252, score='y', base=(0.5, DEF3)),
    'B15': dict(w={'DIV': .5, 'UTIL': .25, 'STAP': .25}), 'B16': dict(w=mix((.4, {'HI30': 1}), (.4, DEF3), (.2, {'B10': 1}))),
}
# H4 neighbours (PRECOMMIT_S3B section 4)
NB = {'B04': [dict(w=mix((.4, {'HI30': 1}), (.6, DEF3))), dict(w=mix((.6, {'HI30': 1}), (.4, DEF3)))],
      'B05': [dict(w=mix((.4, {'QNT4': 1}), (.6, DEF3))), dict(w=mix((.6, {'QNT4': 1}), (.4, DEF3)))],
      'B06': [dict(w=mix((.4, {'DIV': 1}), (.6, DEF3))), dict(w=mix((.6, {'DIV': 1}), (.4, DEF3)))],
      'B09': [dict(rot=2, every=252, score='y'), dict(rot=4, every=252, score='y')],
      'B10': [dict(rot=3, every=252, score='y'), dict(rot=5, every=252, score='y')],
      'B11': [dict(rot=3, every=252, score='yv'), dict(rot=5, every=252, score='yv')],
      'B12': [dict(rot=2, every=252, score='yv'), dict(rot=4, every=252, score='yv')],
      'B13': [dict(rot=3, every=63, score='y'), dict(rot=5, every=63, score='y')],
      'B14': [dict(rot=3, every=252, score='y', base=(0.4, DEF3)), dict(rot=3, every=252, score='y', base=(0.6, DEF3))],
      'B15': [dict(w={'DIV': .4, 'UTIL': .3, 'STAP': .3}), dict(w={'DIV': .6, 'UTIL': .2, 'STAP': .2})],
      'B16': [dict(w=mix((.3, {'HI30': 1}), (.5, DEF3), (.2, {'B10': 1}))), dict(w=mix((.5, {'HI30': 1}), (.3, DEF3), (.2, {'B10': 1})))]}

def _rank(x):   # rank across last axis, 0 = lowest
    return np.argsort(np.argsort(x, -1), -1).astype(float)

def run2(assets, spec, mode, cost=0.003, horizons=(5, 10, 20), full=False, D=0.25):
    if 'w' in spec:
        ids = list(spec['w'].keys()); W0 = np.array([spec['w'][k] for k in ids]); rot = None
    else:
        base = spec.get('base'); bids = list(base[1].keys()) if base else []
        ids = bids + ROTU; rot = spec
        W0 = np.array([base[0] * base[1][k] for k in bids] + [0.0] * len(ROTU)) if base else np.zeros(len(ROTU))
    K = len(ids)
    R = np.stack([assets[k][0] for k in ids], 2); I = np.stack([assets[k][1] for k in ids], 2)
    P, T, _ = R.shape
    Tend = T if full else WARM + max(horizons) * 252
    Wp = np.repeat(W0[None, :], P, 0)
    if rot:
        nb = len(ids) - len(ROTU); share = 1.0 - (rot['base'][0] if rot.get('base') else 0.0)
        cI = np.cumsum(I[:, :, nb:], 1); cR = np.cumsum(R[:, :, nb:], 1); cR2 = np.cumsum(R[:, :, nb:] ** 2, 1)
        def target(t):   # information to day t-1
            y = (cI[:, t - 1] - cI[:, t - 253]); m1 = (cR[:, t - 1] - cR[:, t - 253]) / 252; m2 = (cR2[:, t - 1] - cR2[:, t - 253]) / 252
            vol = np.sqrt(np.maximum(m2 - m1 ** 2, 0))
            sc = _rank(y) if rot['score'] == 'y' else _rank(y) + _rank(-vol)
            sc = sc + 1e-6 * _rank(y)      # ties -> higher yield
            top = np.argsort(-sc, -1)[:, :rot['rot']]
            w = Wp.copy(); w[:, nb:] = 0.0
            np.put_along_axis(w[:, nb:], top, share / rot['rot'], axis=1)
            return w
        Wp = target(WARM)
    v = Wp * (1 - cost); b = v.copy(); real = np.zeros(P); taken = np.zeros(P)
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
    E_TAXI, E_TAXG = E.TAXI, E.TAXG
    for t in range(WARM, Tend):
        inc = (v * I[:, t, :]).sum(1) * (1 - E_TAXI)
        v = v * (1 + R[:, t, :] - I[:, t, :])
        y = (t - WARM) // 252; yinc[:, y] += inc
        if mode == 'take': taken += inc
        else:
            add = Wp * (inc * (1 - cost))[:, None]; v = v + add; b = b + add
        tot = v.sum(1); peak = np.maximum(peak, tot); mdd = np.minimum(mdd, tot / peak - 1)
        if t + 1 in chk:
            h = chk[t + 1]; V = v.sum(1) * (1 - cost); B = b.sum(1)
            after = V - E_TAXG * np.maximum(V - B + real - D, 0)
            hh = (t + 1 - WARM) / 252
            yrs = yinc[:, :int(round(hh))] if not full else yinc
            drop = np.zeros(P)
            if yrs.shape[1] > 1:
                prev = yrs[:, :-1]; cur = yrs[:, 1:]
                drop = np.max(np.where(prev > 0, 1 - cur / np.maximum(prev, 1e-300), 0), 1)
            res[h] = dict(cagr=after ** (1 / hh) - 1 if mode == 'reinvest' else (after + taken) ** (1 / hh) - 1,
                          mdd=mdd.copy(), income=yrs.sum(1), drop=np.maximum(drop, 0), last_inc=yrs[:, -1].copy(),
                          yinc=yrs.copy() if full else None)
        yend = (t - WARM + 1) % 252 == 0 and t + 1 < Tend
        if yend:
            tax = E_TAXG * np.maximum(real - D, 0)
            unused = D - np.maximum(real, 0); real[:] = 0
            f = 1 - tax / np.maximum(v.sum(1), 1e-300); v = v * f[:, None]; b = b * f[:, None]
            V = v.sum(1); G = V - b.sum(1)
            g = np.where((unused > 0) & (G > 0), np.minimum(unused, G), 0.0)
            frac = np.where(G > 0, g / np.maximum(G, 1e-300), 0.0)
            ok = E_TAXG * g > 2 * cost * frac * V
            frac = np.where(ok, frac, 0.0)
            b = b * (1 - frac[:, None]) + v * frac[:, None]; v = v * (1 - 2 * cost * frac[:, None])
        if rot and (t - WARM + 1) % rot['every'] == 0 and t + 1 < Tend:
            Wp = target(t + 1); trade(v.sum(1)[:, None] * Wp)
        elif yend:
            trade(v.sum(1)[:, None] * Wp)
    return res
