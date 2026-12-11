"""Independent rebuild of BR10 (no ap1lib): plain numpy from the cut KF49 csv; month-end = last KF trading day of each month;
expanding q10 (numpy.quantile on prior >= 60 values); then the R2 window on the real NDX calendar, compared with ap1lib."""
import sys, gzip, csv, numpy as np, datetime as dt
rows = list(csv.reader(gzip.open('/mnt/project-files/research/ap1/data/kf49_daily_vw_le2014.csv.gz', 'rt')))
dates = [dt.date.fromisoformat(r[0][:10]) for r in rows[1:]]
R = np.array([[float(x) if x != '' else np.nan for x in r[1:]] for r in rows[1:]])
n, k = R.shape; lvl = np.full_like(R, np.nan)
for j in range(k):
    c = 1.0
    for t in range(n):
        if np.isnan(R[t, j]): continue
        c *= 1 + R[t, j]; lvl[t, j] = c
br = np.full(n, np.nan)
for t in range(199, n):
    win = lvl[t - 199:t + 1]; valid = ~np.isnan(win).any(axis=0)     # SMA defined only with 200 valid values
    if valid.sum() < 20: continue
    sma = win[:, valid].mean(axis=0); br[t] = 100.0 * np.mean(lvl[t, valid] > sma)
me = [t for t in range(n) if t == n - 1 or (dates[t + 1].month != dates[t].month)]
mv = [(dates[t], br[t]) for t in me if not np.isnan(br[t])]
on = []
for i, (d, v) in enumerate(mv):
    prev = np.array([x for _, x in mv[:i]])
    if len(prev) >= 60 and v <= np.quantile(prev, 0.10): on.append(d.strftime('%Y-%m'))
print(len(mv), len(on)); print(on)
sys.path.insert(0, '/mnt/project-files/research/ap1/code'); import ap1lib as A
s = A.br10_monthly()[0]; ref = [d.strftime('%Y-%m') for d in s[s > 0.5].index]
print('MATCH months:', on == ref, 'n_ref', len(ref), 'n_mine', len(on), 'diff', sorted(set(on) ^ set(ref)))
