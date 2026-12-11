"""AP1 library: the user's app (CH바닥탐지, repo gmlckdqkr-star/1212 @ a6386e3) signals rebuilt from its code, <= 2014 only.
PRECOMMIT_AP1.md (sha 2d2bcbfe...). Signals: BR10 (KF49 breadth extreme low), OIL / GRAIN jump, SCORE (price position 1-10)."""
import os, sys, numpy as np, pandas as pd
os.environ.setdefault('NUMBA_CACHE_DIR', '/tmp/claude-0/nbc')
sys.path.insert(0, '/mnt/project-files/research/gx1/code')
import gx1lib as G
from gx1lib import std, ov
D = '/mnt/project-files/research/ap1/data/'
END = pd.Timestamp('2014-12-31'); W = ov.WARM

# ---------------- raw data ----------------
def kf49():
    r = pd.read_csv(D + 'kf49_daily_vw_le2014.csv.gz', index_col=0, parse_dates=True)
    assert r.index.max() <= END
    return r

def breadth_daily(r):
    """app sentiment.breadth(): % of industries whose cumulative level is above its 200-day SMA (>= 20 valid)."""
    lvl = (1 + r.fillna(0)).cumprod().where(r.notna())
    sma = lvl.rolling(200, min_periods=200).mean()
    above = (lvl > sma).astype(float).where(sma.notna())
    cnt = above.notna().sum(axis=1).astype(float)
    return (above.sum(axis=1) / cnt.where(cnt >= 20) * 100).dropna()

def month_end(s, how='last'):
    s = s.dropna().sort_index()
    m = s.resample('ME').last() if how == 'last' else s.resample('ME').mean()
    return m.dropna()

def prior_q(x, q, min_prior):
    v = x.values; thr = np.full(len(v), np.nan)
    for i in range(len(v)):
        prev = v[:i][np.isfinite(v[:i])]
        if len(prev) >= min_prior and np.isfinite(v[i]): thr[i] = np.quantile(prev, q)
    return pd.Series(thr, index=x.index)

def br10_monthly():
    b = month_end(breadth_daily(kf49()))
    thr = prior_q(b, 0.10, 60); sig = (b <= thr).astype(float); sig[thr.isna()] = np.nan
    return sig.dropna(), b, thr

def fred(sid):
    x = pd.read_csv(D + 'fred_%s_le2014.csv' % sid, index_col=0, parse_dates=True).iloc[:, 0]
    x = pd.to_numeric(x, errors='coerce').dropna(); assert x.index.max() <= END
    return x

def _splice(new, old, min_corr=0.95):
    both = pd.DataFrame({'o': old, 'n': new}).dropna()
    if len(both) < 24 or both['o'].corr(both['n']) < min_corr: return new
    return pd.concat([old[old.index < new.index[0]], new])

def _jump(x, q=0.90, min_hist=120):
    v = x.values; out = np.full(len(v), np.nan)
    for i in range(len(v)):
        if not np.isfinite(v[i]): continue
        prev = v[:i][np.isfinite(v[:i])]
        if len(prev) < min_hist: continue
        out[i] = float(v[i] >= np.quantile(prev, q))
    return pd.Series(out, index=x.index)

def oil_monthly():
    d = fred('DCOILWTICO'); m_new = d.resample('ME').mean().dropna()
    old = fred('WTISPLC'); old.index = old.index + pd.offsets.MonthEnd(0)
    s = _splice(m_new, old)
    x = ((s / s.shift(12) - 1) * 100).dropna()
    return _jump(x).dropna()

def grain_monthly():
    s = fred('WPU012'); s.index = s.index + pd.offsets.MonthEnd(0)
    x = ((s / s.shift(12) - 1) * 100).dropna()
    return _jump(x).dropna()

# ---------------- monthly -> daily state on a calendar ----------------
def daily_state(sig_m, cal, lag):
    """state(t) = sig(M), M = (latest month-end month <= t) - lag. Month-end = last trading day of the month in cal.
    Returns float array (nan where unknown)."""
    cal = pd.DatetimeIndex(cal); s = pd.Series(np.arange(len(cal)), index=cal)
    last = s.groupby([cal.year, cal.month]).last()                     # row of each month's last trading day
    me_per = pd.PeriodIndex([pd.Period(year=y, month=m, freq='M') for y, m in last.index])
    sigp = sig_m.copy(); sigp.index = sigp.index.to_period('M')
    out = np.full(len(cal), np.nan)
    for k, (per, row) in enumerate(zip(me_per, last.values)):
        src = per - lag
        val = sigp.get(src, np.nan)
        nxt = last.values[k + 1] if k + 1 < len(last) else len(cal) - 1
        out[row:nxt] = val                                              # from this month-end row until the next month-end (exclusive)
    if len(last): out[last.values[-1]] = sigp.get(me_per[-1] - lag, np.nan)
    return out

def window(state, n=126):
    """on if a month-end decision with state 1 happened within the last n rows (state changes only at month-ends)."""
    on = np.nan_to_num(state, nan=0.0) > 0.5; out = np.zeros(len(on), bool); last = -10 ** 9
    for t in range(len(on)):
        if on[t]: last = t
        out[t] = on[t] or (t - last < n)
    return out

# ---------------- price position score (app score.py, vectorised on monthly positions) ----------------
def _gap(lu):
    n = len(lu); now = lu[-1]; f = []
    for w in (n, min(n, 3780)):
        y = lu[-w:]; t = np.arange(w) / 252.0
        b, a = np.polyfit(t, y, 1); f.append(a + b * t[-1])
    f.append(np.median(lu[-252:])); f.append(np.median(lu[-756:])); f.append(lu[-200:].mean())
    f.append(0.5 * (lu[-252:].max() + lu[-252:].min()))
    return float(now - np.median(f))

def _exp_pct(x, min_obs):
    x = np.asarray(x, float); out = np.full(len(x), np.nan); ok = np.isfinite(x)
    for j in range(len(x)):
        if not ok[j]: continue
        past = x[:j + 1][ok[:j + 1]]
        if len(past) >= min_obs: out[j] = float((past <= x[j]).mean())
    return out

def score_at(lu, pos):
    """app score.table() core: score at row positions pos of log-price lu (same series used for gap and drawdown at 1x)."""
    gap = np.array([_gap(lu[:i + 1]) for i in pos])
    dd = np.array([lu[i] - lu[max(0, i - 756 + 1):i + 1].max() for i in pos])
    pg = _exp_pct(gap, 36); pdd = _exp_pct(dd, 36)
    pc = _exp_pct((pg + pdd) / 2.0, 24)
    return np.clip(np.ceil(pc * 10 - 1e-9), 1, 10)

def month_end_rows(cal):
    cal = pd.DatetimeIndex(cal); s = pd.Series(np.arange(len(cal)), index=cal)
    return s.groupby([cal.year, cal.month]).last().values

def score_daily_hist(price, cal):
    """state(t) = score at the latest month-end row <= t (lag 0, like the app); first position needs 1260 rows."""
    lu = np.log(np.asarray(price, float)); me = month_end_rows(cal); me = me[me >= 1260]
    sc = score_at(lu, me); out = np.full(len(lu), np.nan)
    for k, r in enumerate(me):
        nxt = me[k + 1] if k + 1 < len(me) else len(lu)
        out[r:nxt] = sc[k]
    return out

# ---------------- overlay on v1 ----------------
def apply_rule(B, rid, g):
    """B: v1 multiplier (P,T) with levels 0/1/3. g: dict of (P,T) arrays for this base."""
    if rid == 'R1': on = g['br_m'] > 0.5; return np.where(on, 3.0, B)
    if rid == 'R2': on = g['br_w']; return np.where(on, 3.0, B)
    if rid == 'R3': on = g['br_w']; return np.where(on, np.maximum(B, 1.0), B)
    if rid == 'R4': on = g['oil'] > 0.5; return np.where(on, np.minimum(B, 1.0), B)
    if rid == 'R5': on = g['grain'] > 0.5; return np.where(on, np.minimum(B, 1.0), B)
    if rid == 'R6':
        s = g['score']; lo = s <= 3; hi = s >= 8
        return np.where(lo, np.maximum(B, 1.0), np.where(hi, np.minimum(B, 1.0), B))
    raise KeyError(rid)

RULES = ['R1', 'R2', 'R3', 'R4', 'R5', 'R6']
GKEY = {'R1': 'br_m', 'R2': 'br_w', 'R3': 'br_w', 'R4': 'oil', 'R5': 'grain', 'R6': 'score'}

def run_v1(c, rid=None, g=None, delay=None):
    B, bfn, bp, fs = std.s085(c); B = np.array(B, dtype=np.float64)
    if rid is not None: B = apply_rule(B, rid, g)
    kw = dict(cspr=10.0)
    if delay is not None: kw['delay'] = delay
    return std.engine(c, B, bfn, bp, fs, **kw), B
