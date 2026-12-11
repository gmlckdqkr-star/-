# PRECOMMIT S3 — "better dividends and stability than SCHD" (slot 3 of the 3-method app)

Owner ask (2026-12-11 15:36Z): method 3 = "SCHD 보다 좋은 배당과 안정성". First research of this objective in the project.
Written before any candidate-vs-SCHD number was computed. Known before writing (disclosed): KF 12-industry income
means 1986-2014 (Utils 4.9%/yr, NoDur 2.5%, Hlth 1.8%); VEIPX/SCHD distribution yields per year (Yahoo, VEIPX Q4
amounts include capital-gain distributions); DF5/DF6 facts (DEF3 Sharpe premium 1986-2014 not seen 1928-55).
All data <= 2014-12-31. No post-2014 row is read. XV1 sealed blocks are not touched.

## 1. Data (all cut at 2014-12-31)
- Daily total returns: DF5 clean files (research/df5/data/clean/): DIV (VEIPX 1988-03-22 -> SCHD 2011-10-21), STAP, UTIL,
  HLTH, FIN, ENER, MANU, SHOP, TELE, TECH (KF industry -> XL* ETF splice as documented there). SPX, NDX, rf, 10y bond
  (rb, coupon cpn from y10) from the DF world engine (research/df1/code/df5lib.py) unchanged.
- Income: industries = KF 12-industry VW monthly (with div) minus (without div), spread evenly over the trading days of
  the month (data/kf12_*.csv). DIV = dividends on ex-dates / previous close, each spread evenly over the 63 trading days from its ex-date
  (smooths quarterly lumps); VEIPX December amount is replaced by that year's September amount (removes capital-gain
  distributions; known at the time). SCHD actual dividends from 2011-12.
  QQQ income 0.55%/yr (DF5). B10 income = coupon cpn. TBILL income = rf.
- DIV before 1988-03-22 (P world 1986-01..1988-03, OLD world 1928-85): style proxy = non-negative weights summing to 1
  on STAP UTIL HLTH FIN ENER MANU SHOP TELE TECH, fitted on monthly total returns 1988-04..2014-12 (fill only, disclosed);
  proxy income = same weights x industry income.

## 2. Engine (code/s3eng.py)
Daily, vectorised over paths; worlds from df5lib (same path index). Start value 1, buy cost applied.
- Costs: 0.30% per side on every trade (initial buy, rebalance, reinvested income, switches, final sale).
- Expense ratios: industry/sector sleeves 0.15%/yr, B10 0.15%, TBILL 0.10%, QQQ 0.20%; DIV series is already net of fund fees.
- Tax: income taxed 15.4% when paid. Realised gains (average cost) taxed 22% on each 252-day year's net positive total
  above the yearly deduction D = 0.25 x start capital (2.5M KRW on a 10M KRW account, as MS1/DF engine), paid by selling
  pro rata; no loss carry-forward. Gain harvesting as MS1: at each year end unused deduction is filled by selling and
  re-buying (0.30% each side) when the tax saved exceeds the cost. Liquidation tax 22% on (gain - D) at the horizon.
- Rebalance to target weights every 252 trading days from the path start.
- Two modes: REINVEST (after-tax income bought back at target weights) and TAKE (after-tax income paid out to the owner).
- Trend overlay (only S09-S11): every 21 trading days, an equity leg whose total-return level at t-1 is below its 200-day
  average is moved to TBILL until a later check sees it above; trade applies from the next day.
- Horizons 5/10/20 years after WARM=300 days (df5lib cut). MDD on daily pre-tax value (REINVEST).

## 3. Candidates (12, fixed; DEF3 = STAP/UTIL/HLTH equal)
S01 UTIL100 | S02 DEF3 | S03 DIV50 UTIL50 | S04 DIV70 B10 30 | S05 DIV60 B10 40 | S06 DIV50 UTIL25 B10 25 |
S07 DEF3 70 B10 30 | S08 DIV80 TBILL20 | S09 DIV with trend | S10 DIV70 B10 30, trend on DIV leg |
S11 DIV50 UTIL50, trend on each leg | S12 UTIL50 STAP25 B10 25.
Benchmarks: SCHD hold (= DIV 100), QQQ hold (report only).

## 4. Gates (candidate vs SCHD hold, same world, same paths)
Primary world P RAW (dev250 paths, actual returns), horizon 20y (amended before lock, 2026-12-11 ~16:0xZ, after seeing only
SCHD/QQQ benchmark rows: deduction/harvest added for MS1 parity, DIV income smoothing, G2 moved to the real path):
- G1 income: median cumulative after-tax income paid (TAKE) >= 1.10 x SCHD's median.
- G2 income stability: on the real 1988-04..2014-12 path (G5 path; bootstrap glues yield levels of different eras, so
  bootstrap year-to-year income changes are not used for gating, report only), worst drop of yearly after-tax TAKE
  income vs the year before <= SCHD's.
- G3 value stability: p10 MDD shallower than SCHD's by >= 3.0pp AND median MDD shallower.
- G4 wealth: median after-tax CAGR (REINVEST, liquidation tax in) >= SCHD's - 1.0pp.
- G5 real single path 1988-04-01..2014-12-31 (actual DIV, no proxy): cumulative TAKE income >= SCHD, MDD shallower,
  CAGR >= SCHD - 1.0pp.
Robustness (all needed for CONFIRMED):
- H1 P N1: every equity sleeve incl. DIV mean-shifted to the SPX mean over sampled days; B10 zero excess over rf
  (income unchanged); G1, G3, G4.
- H2 cost 2x (0.60%/side); G1, G3, G4 on P RAW.
- H3 OLD world (S&P-era bootstrap 1928-85, DIV = style proxy); G1, G3, G4; rejection-only.
- G2 is also applied in H1/H2 on the real path (N1 shift / cost 2x).
CONFIRMED = G1-G5 + H1-H3. CONDITIONAL = G1-G5 pass, some H fails (named). Choice among CONFIRMED: highest G4 median
CAGR; tie -> shallower p10 MDD. If none is CONFIRMED the slot-3 answer is "keep SCHD hold" plus the best CONDITIONAL
with its failed checks. No candidate is added after results are seen; any later idea is labelled post-hoc.

## 5. Reporting
Short Korean table first (5/10/20y median CAGR and bad-10% MDD vs QQQ hold and SCHD hold, plus 20y income), max 3
takeaways; detail in RESULT_S3_KO.md. Geometric/median figures only.
