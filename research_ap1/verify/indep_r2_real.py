"""Independent daily state + R2 on real NDX 1986-2014 (month-end from the NDX calendar, own loops), engine = locked std."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, '/mnt/project-files/research/gx1/code'); import gx1lib as G; from gx1lib import std
ON = set(sys.argv[1].split(','))
X, F, ii, kind = G.us_frames()['real_ndx_86_14']; d = X.index; n = len(d)
ism = np.r_[d[1:].month != d[:-1].month, True]
state = np.zeros(n, bool); cur = None
for t in range(n):
    if ism[t]:
        p = (pd.Period(d[t], 'M') - 2).strftime('%Y-%m'); cur = p in ON
    state[t] = bool(cur) if cur is not None else False
w = np.zeros(n, bool); last = -999
for t in range(n):
    if state[t]: last = t
    w[t] = state[t] or t - last < 126
c = G.us_ctx(X, F, ii, kind); B, bfn, bp, fs = std.s085(c); B = np.array(B, float)
v, E = std.engine(c, B, bfn, bp, fs, cspr=10.0)
c = G.us_ctx(X, F, ii, kind); r, E2 = std.engine(c, np.where(w[ii], 3.0, B), bfn, bp, fs, cspr=10.0)
print('v1 %.6f  R2 %.6f  on_share %.4f' % (v[0], r[0], w[ii][:, 300:].mean()))
