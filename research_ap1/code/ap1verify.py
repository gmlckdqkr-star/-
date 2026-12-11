"""AP1 post-hoc checks on R2 (labelled post-hoc: the pre-registered verdict is not changed here; these decide how much to trust it).
V1 S&P 1929-54 real (LH1 base), V2 cost 2x, V3 leave-one-episode-out (real NDX), V4 random-timing placebo (real NDX 300, path 40),
V5 other pools (dev125, old250 = S&P 1928-85 blocks, e8699, e0014), V6 horizons 5/10/20/30 on dev250_path (v1, QQQ 1x, R2)."""
import sys, json, time, numpy as np, pandas as pd
sys.path.insert(0, '/mnt/project-files/research/ap1/code'); import ap1lib as A, ap1run as AR
from ap1lib import G, std, ov
sys.path.insert(0, '/mnt/project-files/research/lh1/code')
jp, iv = std.jp, std.iv
R = '/mnt/project-files/research/ap1/results/'; t0 = time.time(); OUT = {}
def log(*a): print('[%5.0fs]' % (time.time() - t0), *a, flush=True)
def cg(c, B, **kw):
    B0, bfn, bp, fs = std.s085(c); k = dict(cspr=10.0); k.update(kw)
    v, E = std.engine(c, np.ascontiguousarray(B, dtype=np.float64), bfn, bp, fs, **k); return v, E
def v1B(c): return np.array(std.s085(c)[0], dtype=np.float64)
def mdd(E): return (E / np.maximum.accumulate(E, axis=1) - 1).min(axis=1)

BR, _, _ = A.br10_monthly()
def br_w_hist(cal, sig=BR): return A.window(A.daily_state(sig, cal, 2), 126)

# ---- V1 S&P 1929-54 (LH1 base A: total return S&P, pre-1934 rate fill A)
import lh1run as L
X = L.build(L.END, 'A'); F = ov.flags_hist(X); ii = np.arange(0, len(X))[None, :]
c = ov.Ctx(X, F, ii); B = v1B(c); w = br_w_hist(X.index)[ii]
v, Ev = cg(c, B); r, Er = cg(ov.Ctx(X, F, ii), np.where(w, 3.0, B))
OUT['V1_spx_29_54'] = dict(v1=float(v[0]), R2=float(r[0]), v1_mdd=float(mdd(Ev)[0]), R2_mdd=float(mdd(Er)[0]), on_share=float(w[:, A.W:].mean()))
log('V1', OUT['V1_spx_29_54'])

# ---- frames
FR = G.us_frames()
def path_ctx(pool, under):
    a, b, P, blk, seed = iv.POOLS[pool]; Rr, M = jp.calendar(a, b); X = jp.mkX(Rr, M, under); F = ov.flags_hist(X)
    ii = ov.boot_idx(len(X), P=P, years=30, block=blk, seed=seed, lo=1); return X, F, ii

# ---- V2 cost 2x (real NDX, path)
OUT['V2_cost2x'] = {}
for bn in ('real_ndx_86_14', 'dev250_path'):
    X, F, ii, kind = FR[bn]; H = AR.hist_signals(X); g = AR.path_signals(X, ii, H) if kind == 'path' else {k: v[ii] for k, v in H.items()}
    if kind == 'path': GPATH = g; XP = (X, F, ii)
    c = G.us_ctx(X, F, ii, kind); B = v1B(c)
    v, Ev = cg(G.us_ctx(X, F, ii, kind), B, cost=0.006); r, Er = cg(G.us_ctx(X, F, ii, kind), np.where(g['br_w'], 3.0, B), cost=0.006)
    OUT['V2_cost2x'][bn] = dict(v1=float(np.median(v)), R2=float(np.median(r)), d_median=float(np.median(r - v)))
    log('V2', bn, OUT['V2_cost2x'][bn])

# ---- V3 leave one episode out (real NDX)
X, F, ii, kind = FR['real_ndx_86_14']; c = G.us_ctx(X, F, ii, kind); B = v1B(c); v, _ = cg(G.us_ctx(X, F, ii, kind), B)
on = BR[(BR > 0.5) & (BR.index >= '1987-01-01')]; eps = []; cur = []
for d in on.index:
    if cur and (d.to_period('M') - cur[-1].to_period('M')).n > 6: eps.append(cur); cur = []
    cur.append(d)
eps.append(cur); OUT['V3_loo'] = {}
full = None
for k, ep in enumerate([[]] + eps):
    s = BR.copy(); s[ep] = 0.0; w = br_w_hist(X.index, s)[ii]
    r, _ = cg(G.us_ctx(X, F, ii, kind), np.where(w, 3.0, B)); nm = 'all' if not ep else '%s..%s' % (ep[0].strftime('%Y-%m'), ep[-1].strftime('%Y-%m'))
    OUT['V3_loo'][nm] = float(r[0] - v[0])
log('V3', OUT['V3_loo'])

# ---- V4 placebo: circular shift of the monthly BR10 series (same episodes, random timing)
rng = np.random.default_rng(11); n = len(BR); vals = BR.values
def shifted(k): return pd.Series(np.roll(vals, k), index=BR.index)
pl = []
for j in range(300):
    k = int(rng.integers(24, n - 24)); w = br_w_hist(X.index, shifted(k))[ii]
    r, _ = cg(G.us_ctx(X, F, ii, kind), np.where(w, 3.0, B)); pl.append(float(r[0] - v[0]))
pl = np.array(pl); act = OUT['V3_loo']['all']
OUT['V4_placebo_real'] = dict(actual=act, placebo_median=float(np.median(pl)), placebo_p90=float(np.percentile(pl, 90)), p=float((np.sum(pl >= act) + 1) / (len(pl) + 1)))
log('V4 real', OUT['V4_placebo_real'])
Xp, Fp, iip = XP; cP = G.us_ctx(Xp, Fp, iip, 'path'); Bp = v1B(cP); vp, _ = cg(G.us_ctx(Xp, Fp, iip, 'path'), Bp)
rp, _ = cg(G.us_ctx(Xp, Fp, iip, 'path'), np.where(GPATH['br_w'], 3.0, Bp)); act_p = float(np.median(rp - vp)); plp = []
P, T = iip.shape
for j in range(40):
    sh = rng.integers(12, (T // 21) - 12, P) * 21
    bm = np.vstack([np.roll(GPATH['br_m'][p], sh[p]) for p in range(P)]); bw = np.vstack([A.window(bm[p], 126) for p in range(P)])
    r, _ = cg(G.us_ctx(Xp, Fp, iip, 'path'), np.where(bw, 3.0, Bp)); plp.append(float(np.median(r - vp)))
plp = np.array(plp)
OUT['V4_placebo_path'] = dict(actual_d_median=act_p, placebo_median=float(np.median(plp)), placebo_p90=float(np.percentile(plp, 90)), p=float((np.sum(plp >= act_p) + 1) / (len(plp) + 1)))
log('V4 path', OUT['V4_placebo_path'])

# ---- V5 other pools
OUT['V5_pools'] = {}
for pool, under in (('dev125', 'NDX'), ('e8699', 'NDX'), ('e0014', 'NDX'), ('old250', 'SPX')):
    X, F, ii = path_ctx(pool, under); H = AR.hist_signals(X); g = AR.path_signals(X, ii, H)
    v, Ev = cg(G.us_ctx(X, F, ii, 'path'), v1B(G.us_ctx(X, F, ii, 'path'))); r, Er = cg(G.us_ctx(X, F, ii, 'path'), np.where(g['br_w'], 3.0, v1B(G.us_ctx(X, F, ii, 'path'))))
    OUT['V5_pools'][pool] = dict(v1=float(np.median(v)), R2=float(np.median(r)), d_median=float(np.median(r - v)), d_win=float(np.mean(r - v > 1e-5)),
                                 v1_mdd_p10=float(np.percentile(mdd(Ev), 10)), R2_mdd_p10=float(np.percentile(mdd(Er), 10)))
    log('V5', pool, OUT['V5_pools'][pool])

# ---- V6 horizons (dev250_path): v1, QQQ 1x hold, R2
Xp, Fp, iip = XP; OUT['V6_horizons'] = {}
for h in (5, 10, 20, 30):
    Th = A.W + h * 252
    def cut():
        k = G.us_ctx(Xp, Fp, iip[:, :Th], 'path'); return k
    Bh = v1B(cut()); v, Ev = cg(cut(), Bh); r, Er = cg(cut(), np.where(GPATH['br_w'][:, :Th], 3.0, Bh)); q, Eq = std.hold(cut(), 1)
    row = lambda x, E: dict(cagr=float(np.median(x)), mdd_p10=float(np.percentile(mdd(E), 10)), p_loss=float(np.mean(x < 0)), wealth_10m_krw=float(1e7 * (1 + np.median(x)) ** h))
    OUT['V6_horizons'][h] = dict(v1=row(v, Ev), R2=row(r, Er), qqq=row(q, Eq))
    log('V6', h, {k: (round(x['cagr'] * 100, 1), round(x['mdd_p10'] * 100)) for k, x in OUT['V6_horizons'][h].items()})
json.dump(OUT, open(R + 'ap1_verify_le2014.json', 'w'), indent=1); log('saved')
