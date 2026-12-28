# Short-Hold Exit Coverage Audit — 2026-12-28

## Scope

S1–S5 archived strict-chain replay; 100 bps slippage per side, event-fee mode, 60,000 ms maximum hold. Archived artifacts only: no Helius/RPC calls, new collection, backfill, or Session 6 access.

## Results

No session produced a TIME exit. This is missing valid exit observations, not evidence of a zero price or a failed 60-second stop. Only the exact linear reserve-chain component containing the entry can supply a valid later mark; a same-mint event in another disconnected component cannot be substituted.

| Session | Entry attempts | TP | SL | TIME | Unresolved | Disconnected same-mint later events among unresolved | No same-mint event at deadline |
|---|---:|---:|---:|---:|---:|---:|---:|
| S1 | 352 | 1 | 9 | 0 | 342 | 0 | 99 |
| S2 | 240 | 0 | 10 | 0 | 230 | 0 | 62 |
| S3 | 368 | 0 | 26 | 0 | 342 | 0 | 95 |
| S4 | 246 | 0 | 22 | 0 | 224 | 41 | 10 |
| S5 | 112 | 15 | 38 | 0 | 59 | 0 | 1 |

Coverage audit counts of unresolved entries lacking a deadline mark in the exact entry component: S1=99, S2=62, S3=95, S4=51, S5=1. In S4, 41 of the 51 have later same-mint raw events, but in another disconnected linear component; 10 have no same-mint raw event at/after deadline. In S1–S3 and S5, each unresolved entry has no same-mint raw event at/after deadline.

## Outcome and feature findings

- Across 1,318 candidate rows: 889 no-entry abstentions and 429 entry attempts.
- The 60-second replay resolved 121 entries as TP/SL (16 TP, 105 SL); 308 remained unresolved in the aggregate creator-aware replay. Session-level short-hold replay counts: 1,197 unresolved entry attempts total.
- Chronological dynamic walk-forward produced zero paper candidates in every session across tested slippage variants.
- The 2,000 ms feature-family audit had 110 resolved rows (15 wins, 95 losses). Creator family: Spearman rho 0.2703, permutation p=0.00350, BH q=0.01749; but AUC was only 0.5216 on the only session with both classes (n=52). Continuous-return association is not useful winner discrimination and is not an entry rule.
- Market/curve, external-flow, participant, and chain-observability families did not survive multiple-testing correction.

## Interpretation / next gate

1. The 60-second hard-hold behavior is not validated by these archives: unresolved entries lack valid deadline marks.
2. Never substitute disconnected states, stale marks, inferred zero prices, or post-entry data.
3. Do not promote creator score to an entry gate; it is near-chance as a winner classifier.
4. No deterministic entry rule has demonstrated positive repeatable net outcomes after fees/slippage. Do not weaken gates to force trades.
5. Future data collection would need continuous same-mint reserve-chain coverage through the intended short exit horizon, with transaction ordering and fees. This report does not authorize collection.
6. Session 6 remains sealed until features and the evaluation protocol are frozen.

## Reproduction

CI runs `analysis/short_hold_coverage_audit.py` for all S1–S5 and uploads per-session `coverage-audit.json` in the dynamic walk-forward artifact. Source run: [#52235176495](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52235176495).