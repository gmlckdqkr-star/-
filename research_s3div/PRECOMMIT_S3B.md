# PRECOMMIT S3B — slot 3 round 2 (owner 2026-12-11 16:42Z: "upgrade all three methods")

Same objective, data cut, engine rules, worlds and gates as PRECOMMIT_S3.md (G1-G5 primary, H1 N1, H2 cost 2x, H3 OLD
1928-85); the S3 engine file is unchanged. S3 result is known (0/12; DEF3 fails only G1). Known before this lock: KF D/P
income means 1986-2014 (Hi30 4.4%, Qnt4 3.3%, deciles 7-9 3.0-4.6%), the style shapes of the D/P portfolios, and the
annual TR/income means of the new sleeves on P (HI30 12.5/4.4, QNT4 12.4/3.3, DEC789 12.7/3.7, Utils 10.8/4.9, Telcm 11.2/2.9).
No candidate-vs-SCHD gate number of a new candidate was computed before this lock.

## New data / sleeves (code/s3beng.py, data cut at 2014-12-31)
- KF D/P sorted portfolios (VW, with and without dividends, monthly, CRSP, includes delisted firms, sorts formed each June
  from known D/P): HI30 = "Hi 30", QNT4 = "Qnt 4", DEC789 = mean of deciles 7, 8, 9. Daily path = KF12 daily style shape
  scaled inside each month so the month compounds to the exact KF return; income = monthly (with - without) spread evenly.
- KF 12-industry daily VW returns (Other excluded) as rotation sleeves I_*, income from the monthly files spread evenly,
  expense 0.15%/yr. (Sector-ETF implementation is approximate: KF industries are not ETFs.)
- Rotation: at the path start and every `every` days, hold the top-k industries equally by score known at t-1:
  y = trailing 252-day income sum (yield), yv = rank(y) + rank(-trailing 252-day vol). Ties -> higher yield.

## Candidates (16)
B01 HI30 | B02 QNT4 | B03 DEC789 | B04 HI30 50 + DEF3 50 | B05 QNT4 50 + DEF3 50 | B06 SCHD 50 + DEF3 50 |
B07 STAP/UTIL/HLTH/Telcm 25 each | B08 STAP 30 UTIL 40 HLTH 30 | B09 top-3 yield annual | B10 top-4 yield annual |
B11 top-4 yield+lowvol annual | B12 top-3 yield+lowvol annual | B13 top-4 yield quarterly | B14 DEF3 50 + top-3 yield 50 annual |
B15 SCHD 50 UTIL 25 STAP 25 | B16 HI30 40 + DEF3 40 + B10 20.

## Gates
G1-G5 and H1-H3 exactly as S3. New H4 neighbours (code NB dict): two-part mixes +-10pp, rotations k-1 and k+1 (B14 base
40/60), B15/B16 shifted weights; both neighbours must pass G1, G3, G4 on P RAW. Single sleeves and fixed equal baskets
(B01, B02, B03, B07, B08): H4 not applicable.
CONFIRMED = G1-G5 + H1-H4. CONDITIONAL = G1-G5 pass, some H fails. Choice among CONFIRMED: highest G4 median CAGR, tie ->
shallower p10 MDD. Family-wise note: S3 + S3B = 28 candidates; the 10% income margin and four robustness checks are the
guard; no further deflation is applied, and a pick is reported with that count.
