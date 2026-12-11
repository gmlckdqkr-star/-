"""AP1 runs (PRECOMMIT_AP1.md). python3 ap1run.py all  -> results/ap1_main_le2014.json"""
import sys, json, time, numpy as np, pandas as pd
sys.path.insert(0, '/mnt/project-files/research/ap1/code'); import ap1lib as A
from ap1lib import G, std, ov
R = '/mnt/project-files/research/ap1/results/'; t0 = time.time()
def log(*a): print('[%5.0fs]' % (time.time() - t0), *a, flush=True)

def hist_signals(X):
    cal = X.index
    br, b, thr = A.br10_monthly()
    br_m = A.daily_state(br, cal, 2)
    oil = A.daily_state(A.oil_monthly(), cal, 1)
    grain = A.daily_state(A.grain_monthly(), cal, 1)
    score = A.score_daily_hist(X['p'].values, cal)
    return dict(br_m=br_m, br_w=A.window(br_m, 126), oil=oil, grain=grain, score=score)

def path_signals(X, ii, hist):
    """BR10 / SCORE recomputed on the stitched path; OIL / GRAIN = source-row values."""
    P, T = ii.shape
    r = A.kf49().reindex(X.index).fillna(0.0).values                     # industry daily returns on the NDX dev calendar
    nn = np.zeros((P, T)); dd = np.zeros((P, T))
    for j in range(r.shape[1]):
        rr = r[ii, j].copy(); rr[:, 0] = 0.0
        lvl = np.cumprod(1 + rr, axis=1)
        cs = np.cumsum(lvl, axis=1); sma = np.full((P, T), np.nan)
        sma[:, 199:] = (cs[:, 199:] - np.c_[np.zeros((P, 1)), cs[:, :-200]]) / 200
        ok = ~np.isnan(sma); nn += ok & (lvl > np.nan_to_num(sma)); dd += ok
    bp = np.where(dd >= 20, nn / np.maximum(dd, 1) * 100, np.nan)
    # fixed threshold: q10 of real month-end breadth 1927-07..1985-12
    br, b, _ = A.br10_monthly(); thr = float(np.quantile(b[(b.index >= '1927-07-01') & (b.index <= '1985-12-31')], 0.10))
    me = np.arange(20, T, 21); br_m = np.full((P, T), np.nan)
    for k, row in enumerate(me):
        src = k - 2
        if src < 0: continue
        v = bp[:, me[src]]; val = np.where(np.isnan(v), np.nan, (v <= thr).astype(float))
        nxt = me[k + 1] if k + 1 < len(me) else T
        br_m[:, row:nxt] = val[:, None]
    br_w = np.vstack([A.window(br_m[p], 126) for p in range(P)])
    # score on stitched NDX path (monthly every 21 rows, lag 0)
    rn = X['r'].fillna(0).values[ii].copy(); rn[:, 0] = 0.0; lu = np.log(np.cumprod(1 + rn, axis=1))
    sc = np.full((P, T), np.nan); pos = me[me >= 1260]
    for p in range(P):
        s = A.score_at(lu[p], pos)
        for k, row in enumerate(pos):
            nxt = pos[k + 1] if k + 1 < len(pos) else T
            sc[p, row:nxt] = s[k]
    return dict(br_m=br_m, br_w=br_w, oil=hist['oil'][ii], grain=hist['grain'][ii], score=sc, thr_path=thr)

def mdd_paths(E):
    return (E / np.maximum.accumulate(E, axis=1) - 1).min(axis=1)

def evaluate():
    out = dict(bases={}, info={}); frames = G.us_frames(); SIG = {}
    for bn, (X, F, ii, kind) in frames.items():
        if id(X) not in SIG: SIG[id(X)] = hist_signals(X)
        H = SIG[id(X)]
        g = path_signals(X, ii, H) if kind == 'path' else {k: v[ii] for k, v in H.items()}
        log(bn, 'signals ready', {k: float(np.nanmean(np.asarray(v[:, A.W:], float) > 0.5)) if k != 'score' else float(np.nanmean(np.isfinite(v[:, A.W:]))) for k, v in g.items() if k != 'thr_path'})
        res = {}
        for dl in (None, 3):
            c = G.us_ctx(X, F, ii, kind); (v, Ev), B0 = A.run_v1(c, delay=dl); fv, f0 = std.row(v, Ev)
            fv['mdd_p10'] = float(np.percentile(mdd_paths(Ev), 10)) if Ev.shape[0] > 1 else float(mdd_paths(Ev)[0])
            rr = {'v1': fv}
            for rid in A.RULES:
                c = G.us_ctx(X, F, ii, kind); (r, Er), B1 = A.run_v1(c, rid, g, delay=dl); fr, f1 = std.row(r, Er); d = f1 - f0
                fr['mdd_p10'] = float(np.percentile(mdd_paths(Er), 10)) if Er.shape[0] > 1 else float(mdd_paths(Er)[0])
                gk = g[A.GKEY[rid]][:, A.W:]
                on = (gk > 0.5) if rid != 'R6' else ((gk <= 3) | (gk >= 8))
                fr.update(d_median=float(np.median(d)), d_win=float(np.mean(d > 1e-5)), on_share=float(np.nanmean(on)),
                          changed_share=float(np.mean(B1[:, A.W:] != B0[:, A.W:])))
                rr[rid] = fr
            res['delay%s' % (dl or 2)] = rr
            log(bn, 'delay', dl or 2, 'v1 %.2f' % (fv['cagr'] * 100), ' '.join('%s %.2f(%+.2f)' % (k, rr[k]['cagr'] * 100, rr[k]['d_median'] * 100) for k in A.RULES))
        out['bases'][bn] = res
    # pass rule
    p = out['bases']['dev250_path']; q = out['bases']['real_ndx_86_14']; s = out['bases']['real_spx_55_85']
    out['verdict'] = {}
    for rid in A.RULES:
        ok2 = (p['delay2'][rid]['d_median'] >= 0.001 and p['delay2'][rid]['cagr'] >= p['delay2']['v1']['cagr'] + 0.001 and q['delay2'][rid]['cagr'] > q['delay2']['v1']['cagr'])
        ok3 = (p['delay3'][rid]['d_median'] > 0 and q['delay3'][rid]['cagr'] > q['delay3']['v1']['cagr'])
        warn = s['delay2'][rid]['cagr'] < s['delay2']['v1']['cagr'] - 0.005
        out['verdict'][rid] = dict(PASS=bool(ok2 and ok3), main=bool(ok2), delay3=bool(ok3), spx_warn=bool(warn))
    log('verdict', out['verdict'])
    return out

def info_stats():
    """BR10 raw information (report only): forward 126-day index return after ON decision month-ends vs OFF, real NDX 1986-2014 and SPX 1955-85."""
    out = {}; fr = G.us_frames()
    for bn in ('real_ndx_86_14', 'real_spx_55_85'):
        X = fr[bn][0]; cal = X.index; p = X['p'].values; br_m = A.daily_state(A.br10_monthly()[0], cal, 2)
        me = A.month_end_rows(cal); a = pd.Timestamp('1986-01-01' if 'ndx' in bn else '1955-01-01')
        me = me[(cal[me] >= a) & (me + 126 < len(p))]
        st = br_m[me]; f = p[me + 126] / p[me] - 1; ok = np.isfinite(st)
        on = ok & (st > 0.5); off = ok & (st < 0.5)
        out[bn] = dict(n=int(ok.sum()), n_on=int(on.sum()), fwd126_on_mean=float(f[on].mean()) if on.any() else None, fwd126_on_median=float(np.median(f[on])) if on.any() else None,
                       fwd126_off_mean=float(f[off].mean()), fwd126_off_median=float(np.median(f[off])), on_months=[str(cal[m].date()) for m in me[on]])
    return out

def standalone():
    """Report only: real NDX 1986-2014, 1x hold + 3x in the R2 window (B = 3 when on else 1)."""
    X, F, ii, kind = G.us_frames()['real_ndx_86_14']; H = hist_signals(X); c = G.us_ctx(X, F, ii, kind)
    B, bfn, bp, fs = std.s085(c); B = np.where(H['br_w'][ii], 3.0, 1.0)
    v, E = std.engine(c, B, bfn, bp, fs, cspr=10.0); h1, Eh = std.hold(c, 1)
    return dict(br_window_3x_else_1x=std.row(v, E)[0], ndx_1x_hold=std.row(h1, Eh)[0])

if __name__ == '__main__':
    o = evaluate(); o['info'] = info_stats(); o['standalone'] = standalone()
    json.dump(o, open(R + 'ap1_main_le2014.json', 'w'), indent=1, default=float); log('saved')
