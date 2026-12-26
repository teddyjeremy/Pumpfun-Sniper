# Cross-session adaptive v3 stop diagnostics — 2026-12-26

## Executive finding

Per-reserve-state diagnostics are now captured for adaptive combined v3. Across the latest recovered session-4 replay and archived session-5 replay, the dominant weakness is **late availability of information**: many positions hit the hard cap after only one or two post-entry marks, before the current rolling-volatility estimator can produce a nonzero estimate.

This explains why v3 often behaves like its -8% hard floor. It does not prove a tighter stop would help: the observed successor state can gap through any boundary, and the data does not show what would have happened at unobserved intermediate states.

## Sources and reproducibility

- Diagnostic implementation: `analysis/dynamic-exit-replay.py`, commit `1548f4cdc3e63b025536c1818bbb6eea30932631`.
- Tests: `tests/test_dynamic_exit_replay.py`, latest validation [run 51992761558](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992761558) — success, 125 unit tests passed.
- Session 5 replay: [run 51992750545](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992750545), artifact [17928314157](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992750545/artifacts/17928314157) — success.
- Matched session-5 cumulative-risk replication: [run 51992750552](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992750552), artifact [17928314157](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992750552/artifacts/17928314157) — success.
- Session 4 replay: [run 51992750620](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992750620), artifact [17929645682](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992750620/artifacts/17929645682) — success.
- Session-4 merged backfill/recovery: [run 51992750654](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992750654), artifact [17929945799](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51992750654/artifacts/17929945799) — success. This workflow made additional historical Helius requests after the code push triggered it; no new live trading was enabled.
- Session-4 figures below use the **final merged twenty-first recovery** output `final-replay/session-risk-budget.json`, not the earlier unrecovered session-4 run.
- Both sessions use event-specific fees, 100 bps adverse slippage per side, $1,000 illustrative equity, 0.10% cumulative session-risk budget, 100% stress loss, max three concurrent positions, max $5 stake and max exit impact 20 bps.

## Entry and outcome accounting

| Metric | Session 4, final merged recovery | Session 5, archived capture |
|---|---:|---:|
| Screen passes | 246 | 112 |
| No-entry candidates | 173 | 58 |
| Matched entry attempts | 73 | 54 |
| Resolved | 29 | 53 |
| Entered unresolved | 3 | 1 |
| Capacity abstentions | 41 | 0 |
| Mean resolved net | -8.30% | -10.46% |
| Median resolved net | -8.96% | -10.94% |
| Worst resolved net | -17.53% | -34.74% |
| Hard-loss-cap exits | 20 | 35 |
| Adaptive protective-stop exits | 6 | 5 |
| Adaptive trailing exits | 2 | 9 |
| Thesis-invalidation exits | 1 | 4 |

Session 4 has substantial capacity abstention because unresolved positions continue to reserve slots. Do not compare raw realized PnL across sessions without accounting for this changing admitted trade set.

## Per-state protective-stop diagnostics

The new output records, at every observed post-entry state for v3:
- Current and previous net executable-model mark.
- Mark-to-mark change and rolling population standard deviation.
- Current and entry exit-impact estimates and their ratio.
- Last-five-event external net SOL flow and sell count.
- Current and previous protective and trailing boundaries.
- Whether price crossed a boundary between observations, or whether the boundary tightened past the previous mark.
- Full protective/trailing diagnostic objects.

### Hard-cap exits

| Diagnostic | Session 4 | Session 5 | Combined |
|---|---:|---:|---:|
| Hard-cap exits | 20 | 35 | 55 |
| Final protective boundary still -8% | 16 | 32 | 48 |
| Volatility still zero at hard-cap trigger | 18 | 32 | 50 |
| Only 1–2 post-entry observations before trigger | 18 | 32 | 50 |
| Boundary tightened past previous observed mark | 4 | 3 | 7 |
| Price crossed protective boundary between observed marks | 5 | 4 | 9 |

**50/55 hard-cap exits had no more than two post-entry marks and a zero volatility estimate.** The current volatility estimator needs at least two mark-to-mark changes; it therefore cannot adapt in most early hard-cap paths. This is a timing/feature-availability failure, not evidence that the chosen volatility multiplier is too small.

The boundary can also tighten above the previous observed mark. That is different from price crossing a fixed boundary: in the former case, the model changes its stop threshold after seeing a new volatility/flow state, and the previous mark is already below that newly tightened threshold.

### Protective-stop fills

There were 11 explicit protective-stop exits across both sessions:
- Mean trigger-to-fill change: -3.35 percentage points.
- Median: -0.85 percentage points.
- Worst: -16.73 percentage points.
- Session 4 alone had median -0.02 pp (six exits); session 5 had median -3.45 pp (five exits).

A boundary is not a guaranteed fill. The next eligible exact-reserve state can be materially worse, especially in session 5. The session-5 protective-stop exits remain worse than fixed exits on four of five paired trades.

### Depth and flow inputs

Across 298 recorded adaptive-v3 states:
- 292 impact ratios were exactly 1.0; six were 2.0.
- The impact ratio is based on an integer-rounded impact estimator, so small depth deterioration can disappear through quantization. This is a measurement-resolution limitation; it is not proof depth stayed constant.
- Last-five external sell count was at least two in only 48/298 states. Flow-based tightening therefore often had no trigger condition in the early path.

Do not infer that order-book depth was stable: the replay uses reserve-derived sell-impact proxies, not a full limit-order book.

## What this changes

1. The first protective-stop issue is now better identified: **volatility is unavailable in most early hard-cap paths**. Simply increasing the volatility multiplier cannot fix a zero estimate.
2. Integer impact rounding limits the depth feature's resolution. Before changing its thresholds, record a higher-precision diagnostic proxy and compare it with the integer value.
3. Flow conditions are often not met before early losses. We need to test whether point-in-time entry/first-two-second flow can supply useful initial context without leaking future states.
4. Trigger-to-fill gaps are a separate execution problem. Better stop logic does not guarantee better fills when the chain jumps between observations.
5. Keep v3 unapproved. Do not retune its thresholds on sessions 4–5.

## Next experiment plan

- Add a high-precision, non-rounded reserve-derived exit-impact diagnostic alongside the existing integer impact value; do not change v3 trigger behavior.
- Add an entry-time volatility/context feature from only pre-entry observations, with strict point-in-time checks; test whether it is available for the 1–2-state early-loss cohort.
- Quantify which early hard-cap cases could have been identified by pre-entry context, and separately report false alarms / missed eventual winners.
- Compare the incremental value of these early context features against a simple market/flow baseline on identical entries.
- Keep session 6 untouched until the feature definitions and evaluation metrics are frozen.

## Limitations

- Only sessions 4 and 5; no independent holdout.
- Session 4's final recovery is larger than the earlier archive and changes some path outcomes; old session-4 summary numbers are superseded for this diagnostic.
- Constant-product reserve quote approximation, not official Pump SDK quote.
- No priority fees, ATA/rent or all instruction-specific costs.
- Receipt-time ordering limitations and missing transaction_index remain.
- Creator identity mismatch may contaminate external-flow labels.
- The chain only exposes observed reserve states; unobserved intra-gap prices cannot be reconstructed from these artifacts.
- No live signing or real-money execution.


## Session-4 final-recovery correction

The subsequent twenty-second backfill and final matched replay supersede the earlier twenty-first-recovery session-4 cohort figures in this report. The latest final session-4 tape is from artifact 17929202744 and was replayed in workflow [51993901922](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901922).

Latest session-4 cumulative-risk v3/v4 cohort:
- 73 entry attempts, 32 resolved, 3 entered unresolved, 38 capacity abstentions.
- Mean resolved -8.56%, median -9.11%, P10 -14.69%, worst -17.53%.
- 23 hard-cap exits, 6 adaptive protective exits, 2 adaptive trailing exits, 1 thesis-invalidation exit.
- v3 and v4 produced identical outcomes on all 73 records.
- 111 observed v3 diagnostic states; integer impact ratios all 1.0, precise ratios 0.272–1.077. No 1.5x depth deterioration state was present.
- The earlier 29 resolved / 3 unresolved / 41 abstained values were from the prior twenty-first recovery and are superseded for current session-4 reporting.

The original cross-session per-state findings remain valid for their exact prior artifacts; use the final-recovery figures above when discussing the current session-4 cohort.
