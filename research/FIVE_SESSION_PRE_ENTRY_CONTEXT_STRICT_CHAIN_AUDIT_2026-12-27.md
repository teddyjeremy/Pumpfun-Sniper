# Five-session pre-entry context audit against strict-chain outcomes — 2026-12-27

## Executive conclusion

The five-session archive allows the same pre-entry feature/outcome check to be run across sessions 1–5, rather than only the adaptive-v3 entry cohort in sessions 4–5. The join uses the latest receipt-time-causal feature snapshot strictly earlier than each actual strict-chain replay entry.

**No feature is approved as an entry filter, veto, score, sizing input, take-profit, stop-loss or trailing-stop rule.** Buy acceleration has the largest pooled within-session association with net outcome (rho +0.534; permutation p=0.016), but it reverses direction in sessions 1–2 versus sessions 3–5 and does not survive correction across 17 feature tests (BH q=0.272). The remaining features also fail the multiple-testing screen. This is a research lead, not an edge.

## Inputs and method

- Five-session walk-forward archive: GitHub Actions artifact [17912755706](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51948355510/artifacts/17912755706), imported dynamic_features.jsonl and strict-chain-replay/all-event-slippage-100bps.json for sessions 1–5.
- Entry universe: the all-event strict-chain replay for each session, with event-specific fees and 100 bps adverse slippage per side.
- For every resolved replay entry, selected the latest receipt-time-causal snapshot for that mint where snapshot_ms < entry_ms. A snapshot at the entry timestamp or after entry is excluded.
- Outcome: the same replay's exact reserve-chain exit_net_pct; no spot-mark substitute.
- Feature/outcome values were ranked within each session, then pooled. The permutation test shuffled outcome ranks only within the same session, preserving session structure. 3,000 permutations with fixed seed 20261227; Benjamini–Hochberg correction across all 17 features.
- No session 6 file was read.

The tested buy_acceleration is the existing feature builder's difference between second-half and first-half buy flow, normalized by initial curve depth. It is not a price-forecasting indicator or a proposed trade trigger.

## Coverage and outcome quality

| Session | Replay candidate rows | Resolved entries | No external buy after 2-slot wait | Entered, but no continuous later exit | Resolved with prior snapshot | Joined wins / losses |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 352 | 10 | 242 | 100 | 10 | 1 / 9 |
| 2 | 240 | 10 | 168 | 62 | 10 | 0 / 10 |
| 3 | 368 | 26 | 247 | 95 | 26 | 0 / 26 |
| 4 | 246 | 22 | 173 | 51 | 22 | 0 / 22 |
| 5 | 112 | 53 | 58 | 1 | 52 | 15 / 37 |
| **Total** | **1,318** | **121** | **888** | **309** | **120** | **16 / 104** |

One resolved session-5 entry had no strictly earlier feature snapshot and was excluded from correlations. The joined cohort's mean net return was **-6.17%**, median **-5.29%**, and win rate **13.33%**. The median gap from the selected feature snapshot to entry was 233 ms.

The 1,318 rows are replay screen-pass candidates, not 1,318 actual entries. Of these, 888 did not become entries because no external buy appeared after the two-slot wait; 309 had an entry attempt but no continuous later-slot TP/SL state; and 121 reached a resolved TP/SL exit. One resolved session-5 entry had no strictly prior feature snapshot. Thus, 120 resolved outcomes were available for the feature join (9.1% of candidate rows). The 1,197 unresolved rows are not assigned zero returns or counted as losses. The association sample is heavily selected and cannot represent the full launch universe or the expected result of a deployable bot.

## Feature results

| Feature | Within-session pooled rho | Permutation p | BH q |
|---|---:|---:|---:|
| Buy acceleration | +0.534 | 0.016 | 0.272 |
| Late net flow | +0.464 | 0.179 | 0.964 |
| Sell acceleration | +0.453 | 0.192 | 0.964 |
| Same-slot buyer breadth | +0.418 | 0.265 | 0.964 |
| Negative net flow | +0.519 | 0.287 | 0.964 |
| Wallet recurrence | +0.405 | 0.351 | 0.964 |
| Effective buyers | +0.392 | 0.397 | 0.964 |
| Unique buyer rate | +0.365 | 0.503 | 0.988 |
| Top buyer share | +0.355 | 0.579 | 0.988 |
| Price reclaim | +0.357 | 0.632 | 0.988 |
| Sell depth | +0.311 | 0.803 | 0.988 |
| Price impact | +0.290 | 0.844 | 0.988 |
| Buy-flow decay | +0.319 | 0.896 | 0.988 |
| Creator net sell | +0.241 | 0.958 | 0.988 |
| Net buy depth | +0.218 | 0.978 | 0.988 |
| Largest buy depth | +0.204 | 0.988 | 0.988 |
| Buy depth | +0.196 | 0.990 | 0.988 |

The nominal buy-acceleration result is not multiplicity-adjusted evidence. No feature passes the 5% BH threshold. The table also shows why ranking features by their pooled coefficient alone would be misleading.

## Session stability check

| Feature | S1 | S2 | S3 | S4 | S5 |
|---|---:|---:|---:|---:|---:|
| Buy acceleration | -0.697 | -0.656 | +0.130 | +0.345 | +0.285 |
| Net buy depth | +0.648 | +0.620 | -0.078 | -0.335 | -0.263 |
| Effective buyers | +0.583 | +0.844 | -0.255 | +0.177 | +0.051 |
| Unique buyer rate | +0.661 | +0.857 | -0.290 | +0.453 | -0.016 |
| Top buyer share | +0.067 | +0.657 | +0.097 | +0.075 | -0.050 |
| Sell depth | -0.115 | -0.026 | -0.663 | -0.394 | -0.022 |
| Creator net sell | +0.320 | -0.213 | -0.430 | -0.539 | -0.153 |
| Wallet recurrence | -0.035 | +0.597 | +0.097 | +0.447 | +0.015 |

Session 1 and 2 contain only ten resolved trades each; session 2–4 have no winners in this joined cohort. These small and imbalanced samples make the per-session coefficients noisy. Even so, the sign changes matter: buy acceleration and net buy depth do not show a stable relationship across all five sessions. The session-5 adaptive-v3 context audit is a different entry cohort and should not be blended with this all-event replay.

## Decisions

1. Do not add a buy-acceleration threshold, buyer-breadth requirement, net-flow cutoff, creator veto, wallet-recurrence bonus or composite score.
2. Keep these measures as descriptive opponent/market-context fields. They may help characterize participant behaviour, but this audit does not show that they improve entry selection or executable portfolio PnL.
3. Do not interpret wallet recurrence as shared ownership, skill, or profitable intent.
4. Preserve unresolved outcomes as unresolved. The dominant limitation is still sparse later-slot reserve-chain continuity, not a lack of candidate indicators.
5. The next useful work is to improve and quantify chain-state continuity / exit coverage, then test a frozen candidate rule family on a later untouched session. Keep session 6 sealed until the rule family and evaluation method are frozen.

## Limitations

- Receipt-time snapshots are not exact chain execution timestamps; same-slot transaction ordering is not inferred.
- The 120 resolved observations are selected from 1,318 attempts. Session 1–4 resolved samples are especially small and outcome-imbalanced.
- Feature tests are exploratory and correlated with each other; BH correction is applied, but no causal inference is possible.
- A rank association is not an incremental policy-value test, not a portfolio PnL improvement, and not proof of executable edge.
- The strict-chain outcome depends on the replay's entry and TP/SL assumptions; changing those assumptions changes the outcome cohort.
- No live signing or real-money execution is enabled.
