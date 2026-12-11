"""S3B main run (PRECOMMIT_S3B.md). Writes results/s3b_main.json."""
import sys, json, time, numpy as np
sys.path.insert(0, '/mnt/project-files/research/s3div/code')
import s3eng as E, s3beng as B
OUT = '/mnt/project-files/research/s3div/results/s3b_main.json'
t0 = time.time()
def log(*a): print('[%5.0fs]' % (time.time() - t0), *a, flush=True)
ws, r2, te = E.style_fit()
CAND = [k for k in B.CANDS if k.startswith('B')]
SPECS = {c: B.CANDS[c] for c in ['SCHD', 'QQQ', 'S02'] + CAND}
for c, nbs in B.NB.items():
    for i, s in enumerate(nbs): SPECS['%s_nb%d' % (c, i)] = s
res = dict(meta={}, worlds={})
def boot(wname, conv, cost, keys):
    A, meta = B.world_assets2(wname, ws, conv); out = {'meta': meta}
    for c in keys:
        rr = B.run2(A, SPECS[c], 'reinvest', cost=cost); rt = B.run2(A, SPECS[c], 'take', cost=cost)
        out[c] = {str(h): dict(E.summ(rr[h]), inc_take_med=float(np.median(rt[h]['income']))) for h in rr}
    return out
def real(conv, cost, keys):
    A, meta = B.world_assets2('P', ws, conv, real88=True); out = {'meta': meta}
    for c in keys:
        rr = B.run2(A, SPECS[c], 'reinvest', cost=cost, full=True); rt = B.run2(A, SPECS[c], 'take', cost=cost, full=True)
        h = list(rr)[0]; a, b = rr[h], rt[h]
        out[c] = dict(years=h, cagr=float(a['cagr'][0]), mdd=float(a['mdd'][0]), inc_take=float(b['income'][0]),
                      drop_take=float(b['drop'][0]), yinc_take=b['yinc'][0].round(5).tolist())
    return out
main = ['SCHD', 'QQQ', 'S02'] + CAND
res['worlds']['P_RAW'] = boot('P', 'RAW', .003, list(SPECS)); log('P_RAW')
res['worlds']['P_N1'] = boot('P', 'N1', .003, main); log('P_N1')
res['worlds']['P_C2'] = boot('P', 'RAW', .006, main); log('P_C2')
res['worlds']['OLD_RAW'] = boot('OLD', 'RAW', .003, main); log('OLD')
for key, (conv, cost) in {'REAL_RAW': ('RAW', .003), 'REAL_N1': ('N1', .003), 'REAL_C2': ('RAW', .006)}.items():
    res['worlds'][key] = real(conv, cost, main); log(key)
def bootg(key, c):
    a = res['worlds'][key][c]['20']; s = res['worlds'][key]['SCHD']['20']
    return dict(G1=a['inc_take_med'] >= 1.10 * s['inc_take_med'], G3=(a['mdd_p10'] >= s['mdd_p10'] + 0.03) and (a['mdd_med'] > s['mdd_med']),
                G4=a['cagr'] >= s['cagr'] - 0.01)
def realg(key, c, full=True):
    a = res['worlds'][key][c]; s = res['worlds'][key]['SCHD']; r = dict(G2=a['drop_take'] <= s['drop_take'])
    if full: r.update(G5=(a['inc_take'] >= s['inc_take']) and (a['mdd'] > s['mdd']) and (a['cagr'] >= s['cagr'] - 0.01))
    return r
G = {}
for c in CAND + ['S02']:
    g = dict(P_RAW=dict(bootg('P_RAW', c), **realg('REAL_RAW', c)), H1_N1=dict(bootg('P_N1', c), **realg('REAL_N1', c, False)),
             H2_C2=dict(bootg('P_C2', c), **realg('REAL_C2', c, False)), H3_OLD=bootg('OLD_RAW', c))
    if c in B.NB: g['H4_NB'] = {'nb%d' % i: all(bootg('P_RAW', '%s_nb%d' % (c, i)).values()) for i in range(len(B.NB[c]))}
    prim = all(g['P_RAW'].values()); hs = {k: all(v.values()) for k, v in g.items() if k != 'P_RAW'}
    g.update(primary_pass=prim, h_pass=hs, tier='CONFIRMED' if prim and all(hs.values()) else ('CONDITIONAL' if prim else 'FAIL'))
    G[c] = g
res['gates'] = G
conf = [c for c in CAND if G[c]['tier'] == 'CONFIRMED']; cond = [c for c in CAND if G[c]['tier'] == 'CONDITIONAL']
key = lambda c: (res['worlds']['P_RAW'][c]['20']['cagr'], res['worlds']['P_RAW'][c]['20']['mdd_p10'])
res['answer'] = dict(confirmed=conf, conditional=cond, pick=max(conf, key=key) if conf else None, best_conditional=max(cond, key=key) if cond else None)
json.dump(res, open(OUT, 'w'), indent=1); log('answer', res['answer'])
