"""S3 main run (PRECOMMIT_S3.md sections 3-4). Writes results/s3_main.json."""
import sys, json, time, numpy as np
sys.path.insert(0, '/mnt/project-files/research/s3div/code')
import s3eng as E
OUT = '/mnt/project-files/research/s3div/results/s3_main.json'
t0 = time.time()
def log(*a): print('[%5.0fs]' % (time.time() - t0), *a, flush=True)
ws, r2, te = E.style_fit(); log('style', ws, r2, te)
CAND = [k for k in E.CANDS if k.startswith('S')]
ALL = ['SCHD', 'QQQ'] + CAND
res = dict(meta=dict(style=ws, style_r2=r2, style_te=te), worlds={})

def boot(wname, conv, cost):
    A, meta = E.world_assets(wname, ws, conv)
    out = {'meta': meta}
    for c in ALL:
        rr = E.run(A, c, 'reinvest', cost=cost); rt = E.run(A, c, 'take', cost=cost)
        out[c] = {str(h): dict(E.summ(rr[h]), inc_take_med=float(np.median(rt[h]['income'])),
                               drop_take_p90=float(np.percentile(rt[h]['drop'], 90))) for h in rr}
    return out

def real(conv, cost):
    A, meta = E.world_assets('P', ws, conv, real88=True)
    out = {'meta': meta}
    for c in ALL:
        rr = E.run(A, c, 'reinvest', cost=cost, full=True); rt = E.run(A, c, 'take', cost=cost, full=True)
        h = list(rr)[0]; a, b = rr[h], rt[h]
        out[c] = dict(years=h, cagr=float(a['cagr'][0]), mdd=float(a['mdd'][0]), inc_take=float(b['income'][0]),
                      drop_take=float(b['drop'][0]), yinc_take=b['yinc'][0].round(5).tolist())
    return out

for key, (wn, conv, cost) in {'P_RAW': ('P', 'RAW', .003), 'P_N1': ('P', 'N1', .003), 'P_C2': ('P', 'RAW', .006),
                              'OLD_RAW': ('OLD', 'RAW', .003)}.items():
    res['worlds'][key] = boot(wn, conv, cost); log(key, 'done')
for key, (conv, cost) in {'REAL_RAW': ('RAW', .003), 'REAL_N1': ('N1', .003), 'REAL_C2': ('RAW', .006)}.items():
    res['worlds'][key] = real(conv, cost); log(key, 'done')

def gates(c):
    g = {}
    def bootg(key, need_g2=False):
        W = res['worlds'][key]; a = W[c]['20']; s = W['SCHD']['20']
        r = dict(G1=a['inc_take_med'] >= 1.10 * s['inc_take_med'],
                 G3=(a['mdd_p10'] >= s['mdd_p10'] + 0.03) and (a['mdd_med'] > s['mdd_med']),
                 G4=a['cagr'] >= s['cagr'] - 0.01)
        return r
    def realg(key, full=True):
        W = res['worlds'][key]; a = W[c]; s = W['SCHD']
        r = dict(G2=a['drop_take'] <= s['drop_take'])
        if full: r.update(G5=(a['inc_take'] >= s['inc_take']) and (a['mdd'] > s['mdd']) and (a['cagr'] >= s['cagr'] - 0.01))
        return r
    g['P_RAW'] = dict(bootg('P_RAW'), **realg('REAL_RAW'))
    g['H1_N1'] = dict(bootg('P_N1'), **realg('REAL_N1', False))
    g['H2_C2'] = dict(bootg('P_C2'), **realg('REAL_C2', False))
    g['H3_OLD'] = bootg('OLD_RAW')
    prim = all(g['P_RAW'].values()); hs = {k: all(v.values()) for k, v in g.items() if k != 'P_RAW'}
    g['primary_pass'] = prim; g['h_pass'] = hs; g['tier'] = 'CONFIRMED' if prim and all(hs.values()) else ('CONDITIONAL' if prim else 'FAIL')
    return g
res['gates'] = {c: gates(c) for c in CAND}
conf = [c for c in CAND if res['gates'][c]['tier'] == 'CONFIRMED']
cond = [c for c in CAND if res['gates'][c]['tier'] == 'CONDITIONAL']
key = lambda c: (res['worlds']['P_RAW'][c]['20']['cagr'], res['worlds']['P_RAW'][c]['20']['mdd_p10'])
res['answer'] = dict(confirmed=conf, conditional=cond, pick=(max(conf, key=key) if conf else None),
                     best_conditional=(max(cond, key=key) if cond else None))
json.dump(res, open(OUT, 'w'), indent=1); log('answer', res['answer'])
