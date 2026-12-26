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
