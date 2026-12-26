# Precise reserve-impact correction and adaptive v4 comparison — 2026-12-26

## Executive conclusion

A measurement defect was found in v3's depth adjustment. The existing reserve-derived impact estimator rounds each impact up to a whole basis point before computing the current/entry ratio. At very small impacts, this can invert the direction of change: an impact that has improved can be reported as having doubled.

The original `adaptive_combined_v3` behavior is preserved. A new experimental `adaptive_combined_v4_precise_depth` uses unrounded reserve-derived impact ratios for both protective and trailing boundary calculations. This is a diagnostic correction, not a strategy promotion.

## Concrete defect in session 5

Across 190 adaptive-v3 observed post-entry states:
- 184 integer-rounded impact ratios were 1.0.
- Six were 2.0, which crossed the v3 depth-deterioration threshold and added two percentage points of protective-stop tightening.
- In those six cases, the precise ratio was only 0.7033–0.7191. Current impact was approximately 70–72% of entry impact: it had improved, not deteriorated.
- All six observations belonged to one mint and the same slot-level chain cluster.
- In the paired v3/v4 replay, this false tightening was removed. The protective boundary was one percentage point looser (-2% rather than -1%) for that cluster, and the trailing boundary was also less aggressively tightened.

The issue arises because the rounded values were 1 bps at entry and 2 bps later, while the underlying values were fractional bps and the later value was lower. The ratio of rounded integers therefore conveyed the wrong direction.

## v3 versus v4 on identical session-5 entries

Source: archived session-5 run [51993533726](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993533726), artifact [17929278445](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993533726/artifacts/17929278445).

Both policies used the same entry cohort, event fees, 100 bps per-side slippage, cumulative session-risk budget, three concurrent slots and successor-state execution.

| Metric | V3 integer depth | V4 precise depth |
|---|---:|---:|
| Entry attempts | 54 | 54 |
| Resolved | 53 | 53 |
| Unresolved | 1 | 1 |
| Mean resolved net | -10.46% | -10.46% |
| Median resolved net | -10.94% | -10.94% |
| P10 resolved net | -23.94% | -23.94% |
| Worst resolved net | -34.74% | -34.74% |
| Realized exit PnL | Identical | Identical |

Every matched trade had identical realized exit net return. One mint's protective/trailing boundaries changed, but it did not change the trigger/fill outcome. The exit-reason labels differ by version suffix; this is not a performance difference.

**Interpretation:** v4 corrects a demonstrable measurement error, but this one-session replay shows no improvement in realized PnL or exit timing. It is not evidence of an edge.

## High-precision impact distribution

For the 190 session-5 states:
- Precise current/entry impact ratio minimum: 0.0735.
- Median: 0.8143.
- Maximum: 1.0977.
- No precise ratio reached 1.2 or 1.5.
- The integer-rounded ratio nevertheless reported six cases at 2.0.

The precise ratio therefore removes false depth-deterioration flags in this sample. It still measures only a constant-product reserve-derived liquidation-impact proxy, not order-book depth or actual market impact.

## Code and validation

- New diagnostic helper: `estimate_exit_impact_bps_precise()`.
- New policy: `adaptive_combined_v4_precise_depth`.
- V3 remains available unchanged for paired comparison.
- Entry and state diagnostics now retain both rounded and precise impact values and ratios.
- Unit tests cover fractional-bps precision, the rounded false-tightening case, and v4 policy use of precise ratios.
- Validation [run 51993554448](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993554448) succeeded; the full test suite passed.
- Session-4 archived replay [run 51993533824](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993533824) succeeded technically, but its original archive left the first three entries unresolved and 70 later candidates capacity-abstained. It is not a useful performance comparison for this depth correction. The recovered session-4 merged data should be tested separately before any cross-session conclusion.

## Decisions

1. Keep v3 unchanged as the historical benchmark.
2. Keep v4 as a research candidate only. It fixes the depth-ratio measurement but did not improve session-5 PnL.
3. Do not tune the 1.5/2.0 thresholds on this sample.
4. Next compare v3 and v4 on the final merged session-4 reserve paths, using the same exact entry cohort and portfolio rules. Report changed boundaries, trigger slots, fill slots, tail outcomes and capacity abstentions.
5. Preserve the sixth session as untouched independent confirmation. No live signing or trading.

## Limitations

- The performance comparison is session 5 only.
- Session 4's original archive has insufficient post-entry continuity for a meaningful comparison; recovered session-4 data is a separate cohort and needs a dedicated replay.
- Constant-product reserve quote approximation, not official SDK quote.
- Network fee assumptions omit priority fees, ATA/rent and some instruction costs.
- Receipt-time ordering and missing transaction_index remain.
- No inference about limit-order-book depth from reserve impact alone.


## Final recovered session-4 matched comparison

A separate replay used the immutable final session-4 recovery artifact, including the twenty-second backfill, with identical v3/v4 entries and portfolio assumptions:
- Workflow [51993901922](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901922) succeeded; artifact [17928559529](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901922/artifacts/17928559529).
- Inputs: `backfill-twentytwo/combined_trade_events.jsonl` plus `final-replay/reserve_chains.jsonl` from immutable artifact [17929202744](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993533764/artifacts/17929202744).
- Both v3 and v4: 73 entry attempts, 32 resolved, 3 unresolved, 38 capacity abstentions; mean -8.56%, median -9.11%, P10 -14.69%, worst -17.53%.
- V3 and v4 had identical resolved exit returns and the same trigger/fill outcomes across the 73 records. The final session-4 sample had 111 diagnostic states; integer ratios were all 1.0, precise ratios ranged 0.272–1.077, and no precise ratio reached 1.5. Thus the rounding defect observed in session 5 did not occur in this session-4 sample.
- Fixed +8/-5 on the same cohort: 32 resolved, 3 unresolved, 38 capacity abstentions; mean -8.81%, median -8.59%, P10 -13.44%, worst -17.55%.
- Paired v3 versus fixed on 32 resolved entries: v3 better on 20, worse on 11, equal on one; mean paired difference +0.26 pp, median +0.03 pp. This small, skew-sensitive result is not an edge claim; v3's P10 was worse than fixed.
- Decision: v4's measurement correction has not improved realized PnL in either session. Keep v3/v4 unapproved; session 6 remains untouched.

This final recovered session-4 result supersedes the earlier twenty-first-recovery session-4 figures in the cross-session diagnostic report. The newer final recovery has 32 resolved, 3 unresolved and 38 capacity abstentions (rather than 29/3/41).
