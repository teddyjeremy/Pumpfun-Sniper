# Matched adaptive-combined-v3 exit latency replication — session 5 (2026-12-26)

## Executive conclusion

The dedicated session-5 replay completed successfully and used the same `adaptive_combined_v3` policy definition as the recovered session-4 cumulative-risk experiment. This corrects the earlier comparison, which mistakenly referenced a legacy session-5 artifact with a different policy set.

**No reliable exit-delay edge is established.** Adaptive combined v3 produced negative realized paper PnL in session 5 at every tested delay (0–3 eligible reserve-chain successor states). Session 4's apparently positive mean at delays 2–3 is driven by a small number of extreme positive outliers; its median remained negative. The positive session-4 mean did not replicate in session 5.

Do not promote v3, do not select a delay based on these same two sessions, and do not enable live execution.

## Reproducibility

- Repository: `teddyjeremy/Pumpfun-Sniper`
- Workflow: `.github/workflows/replay-session5-adaptive-v3-latency.yml`
- Workflow run: [51989819147](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819147) — success
- Artifact: [17928481460](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819147/artifacts/17928481460)
- Validation run: [51989819106](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819106) — success
- Source commit: `84069c6dad2617d42f672790dc4e0c6c0678bbc3`
- Archived session-5 source: collection run `51939600353`; no new Helius collection was performed.
- Shared assumptions: event-specific protocol + creator fees, 100 bps adverse slippage per side, $1,000 illustrative equity, 0.10% cumulative session-risk budget ($1), 100% stake-loss stress, max three concurrent positions, max $5 stake, max exit impact 20 bps.
- Entry cohort: first external buy after the first-2-second screen plus two-slot wait, within the first 10 seconds.
- Exit fill: trigger on one event, fill on the selected later eligible successor in the same unique exact-reserve chain. Delays 0, 1, 2 and 3 are successor-state stress tests, not measured wall-clock latency.

## Session-5 data coverage

- 112 screen passes.
- 58 had no entry candidate.
- 54 matched entries; all 54 were present in the exact linear reserve chain.
- All 54 had at least three post-entry chain states; zero entries had zero later-slot states or missing fee states.
- 10,363 successful SOL TradeEvent rows in the reconstructed input.
- No entry was rejected for missing fee, failed quote, missing chain match or depth cap.

This is materially better post-entry coverage than the earlier five-session aggregate, where most unresolved entries lacked any later continuous reserve state.

## Adaptive combined v3 results

All figures below are from the cumulative session-risk replay. Returns are resolved-trade net percentages; realized PnL and loss-plus-terminal-reserve are illustrative USD under the stated $1 budget.

| Session | Extra successor states | Resolved / unresolved / abstained | Mean net % | Median net % | P10 net % | Worst net % | Realized PnL | Realized loss + terminal reserve |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 0 | 37 / 3 / 33 | -8.94 | -9.13 | -14.69 | -17.53 | -$0.607 | $0.901 |
| 4 | 1 | 36 / 3 / 34 | -8.76 | -9.21 | -16.14 | -18.43 | -$0.569 | $0.874 |
| 4 | 2 | 34 / 3 / 36 | +4.00 | -9.56 | -17.33 | -21.71 | +$0.877 | $0.863 |
| 4 | 3 | 32 / 3 / 38 | +3.43 | -11.08 | -19.40 | -22.88 | +$0.867 | $0.896 |
| 5 | 0 | 53 / 1 / 0 | -10.46 | -10.94 | -23.94 | -34.74 | -$0.499 | $0.920 |
| 5 | 1 | 53 / 1 / 0 | -10.87 | -12.17 | -23.92 | -39.54 | -$0.483 | $0.926 |
| 5 | 2 | 37 / 3 / 14 | -6.82 | -7.87 | -17.41 | -25.60 | -$0.396 | $0.877 |
| 5 | 3 | 33 / 3 / 18 | -8.96 | -10.57 | -27.38 | -34.54 | -$0.330 | $0.912 |

Session 5 at delay 0 resolved 53 and had one unresolved entry; delay 1 had the same resolution count. At delays 2 and 3, portfolio occupancy reduced new admissions: 14 and 18 abstentions respectively. Lower aggregate dollar loss at longer delay is not proof of better per-trade expectancy because fewer trades were admitted.

## Why the session-4 positive mean is misleading

At session-4 delay 2, the resolved median was still -9.56%, while the mean was +4.00%. The mean was pulled upward by two extreme outcomes (+406.87% and +36.81% net). Most other resolved outcomes were losses. At delay 3 the median was -11.08% despite a +3.43% mean. This is a highly skewed, small, session-specific result—not evidence for waiting two or three states.

Session 5 did not reproduce the positive mean: v3 remained negative at every delay. It is therefore incorrect to choose delay 2 or 3 from the session-4 aggregate.

## Fixed baseline comparison

The fixed +8% / -5% baseline also lost money in both sessions. Across the same delay settings:
- Session 4 mean resolved net ranged from -9.08% to -7.82%.
- Session 5 mean resolved net ranged from -4.74% to -5.41%.
- Session-5 fixed baseline realized PnL ranged from -$0.340 to -$0.156, versus v3's -$0.499 to -$0.330.

The session-5 v3 policy therefore did not beat the fixed baseline on mean resolved return or realized paper PnL at any tested delay. At delay 2, v3's PnL was -$0.396 versus -$0.206 for fixed; at delay 3, -$0.330 versus -$0.156.

## Interpretation and decisions

1. **Do not promote adaptive combined v3.** It remains negative on both sessions and does not beat the fixed baseline on session 5.
2. **Do not hard-code a 2- or 3-state exit wait.** Session-4 mean gains were outlier-driven and failed to replicate.
3. **Do not read lower aggregate losses as improved expectancy.** Longer delays increase position occupancy and abstentions; the trade set changes.
4. **Keep dynamic TP/SL research alive, but separate policy quality from execution delay.** A stop policy and a delayed fill rule are distinct decisions and should be tested separately.
5. **Keep the hard loss cap as a risk backstop in research, not a guaranteed execution boundary.** Reserve gaps and trigger-to-fill jumps can still produce losses far beyond the nominal cap.
6. **Do not tune on session 6.** Preserve it as an untouched independent confirmation set.

## Remaining limitations

- Only two sessions are used for this matched comparison; session 4 was reconstructed with targeted historical backfills while session 5 uses its archived raw capture.
- The constant-product reserve quote is an approximation, not an official Pump SDK quote.
- Fixed network fee assumptions omit priority fees, ATA/rent and some instruction-specific costs.
- Receipt-time ordering limitations remain; transaction_index was not available.
- Creator identity mismatches can contaminate external-flow features.
- Three session-5 entries remain unresolved at delays 2–3 because no later eligible successor followed a trigger; unresolved paths are not counted as wins, losses or flat.
- Same-slot ordering is inferred only where a unique exact reserve path exists; cross-mint ordering within a slot is not guessed.
- The risk budget and PnL are illustrative paper accounting, not an account equity curve or live fill guarantee.

## Next research work

- Freeze this matched result and avoid threshold tuning on sessions 4–5.
- Investigate why session-4 extreme positive outcomes dominate arithmetic means; report robust medians, trimmed/winsorized diagnostics only as supplementary views, never as replacements for raw tails.
- Compare policy triggers on matched entries independently of successor delay: which entries exited under v3 but not fixed, what observable evidence triggered them, and whether those triggers reduce downside without deleting rare winners.
- Build an entry-level decision audit that distinguishes: screen pass, no-entry abstention, entry, capacity abstention, trigger, executable successor, unresolved.
- Use the untouched sixth session only after the hypotheses and metrics are frozen.
- No live wallet signing or real-money trading.
