"""Parse KF 49 industry daily (first block = value-weighted) and keep rows <= 2014-12-31 only. Raw file is deleted after."""
import sys, re, zipfile, numpy as np, pandas as pd
src, dst = sys.argv[1], sys.argv[2]
z = zipfile.ZipFile(src); txt = z.read(z.namelist()[0]).decode('latin-1')
head = None; rows = []
for ln in txt.splitlines():
    p = [q.strip() for q in ln.split(',')]
    if head is None:
        if len(p) > 2 and p[0] == '' and all(p[1:]): head = p[1:]
        continue
    if re.fullmatch(r'\d{8}', p[0] or ''):
        if p[0] > '20141231': continue           # never parse post-2014 values
        rows.append(p)
    elif rows: break
idx = pd.to_datetime([r[0] for r in rows], format='%Y%m%d')
a = np.array([[float(v) for v in r[1:len(head) + 1]] for r in rows]); a[a <= -99] = np.nan
df = pd.DataFrame(a / 100, index=idx, columns=head); df.index.name = 'date'
assert df.index.max() <= pd.Timestamp('2014-12-31')
df.to_csv(dst, float_format='%.6f', compression='gzip')
print(df.shape, df.index.min().date(), df.index.max().date())
