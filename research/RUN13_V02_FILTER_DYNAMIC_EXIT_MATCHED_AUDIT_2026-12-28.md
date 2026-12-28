# Run13 v0.2 filter versus dynamic-exit outcome audit — 2026-12-28

## Question

Does the v0.2 two-second collection filter improve outcomes when used as an entry gate, after applying the same existing event-driven entry and exit replay to filter passes and failures?

This is a retrospective diagnostic, not a new strategy search. It joins the existing Run13 dynamic-exit artifact to the filter decisions already recorded in the approved Run13 collection. No entry or exit rule was rerun or changed.

## Inputs and fixed replay context

- Source collection: Run 52148521337, artifact 17992577467.
- Existing dynamic replay: Run 52258194561, artifact 18034367317.
- Policy: `adaptive_combined_v6_launch_creator_aware`, 100 bps adverse slippage each side.
- Entry: first external buy after the maximum slot observed in the first two seconds plus a two-slot wait, strictly before ten seconds.
- Screen mode: all; the v0.2 filter was not applied to the replay entries.
- Stake: $1 at $58/SOL.
- Protocol + creator fees: event-specific.
- Network fee: fixed 65,000 lamports per side (proxy).
- Exit horizon: `0`; no fixed holding-time exit. Trigger on observed events and fill at the next eligible executable successor. No-trigger/no-successor positions remain unresolved.
- The replay uses constant-product reserve quotes, not Pump SDK exact quotes or actual fills.

The filter decision is evaluated only on the 281 non-Mayhem launches with a complete nominal first-ten-minute observation window. All three filter cohorts are retained.

## Cohort and entry coverage

| v0.2 filter cohort | Launches | Dynamic entry attempts | No-entry abstentions |
|---|---:|---:|---:|
| Pass | 27 | 23 | 4 |
| Fail | 215 | 67 | 148 |
| No decision | 39 | 0 | 39 |
| **Total** | **281** | **90** | **191** |

All 90 dynamic replay entries had a corresponding recorded filter decision. The no-decision cohort had no entries under this existing entry rule.

## Dynamic v6 outcomes at 100 bps each side

| Filter cohort | Entries | Resolved | Unresolved | Positive resolved | Non-positive resolved | Mean resolved net | Median resolved net |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pass | 23 | 22 | 1 | 2 | 20 | +8.00% | -5.23% |
| Fail | 67 | 59 | 8 | 20 | 39 | -2.85% | -6.93% |
| No decision | 0 | 0 | 0 | 0 | 0 | — | — |

The pass group's positive mean is dominated by one extreme resolved outlier of **+307.66%**. Excluding that single largest winner, the mean of the other 21 resolved pass outcomes is **-6.27%**. The fail group's mean excluding its largest winner is **-3.98%**.

Only 2/22 resolved pass entries were positive (9.1%), compared with 20/59 resolved fail entries (33.9%). These are small, selected samples; the percentages are descriptive and do not establish a population-level difference.

### Holding-time observations (resolved entries only)

| Filter cohort | Median observed hold | Mean observed hold |
|---|---:|---:|
| Pass | 1.726 seconds | 3.122 seconds |
| Fail | 0.805 seconds | 7.312 seconds |

These are actual entry-to-exit elapsed observations under an event-driven replay, not target durations or timers. The fail cohort's mean is skewed by a long resolved position; its maximum observed holding time was 175.444 seconds. The pass cohort's maximum was 12.939 seconds.

### Exit reasons

Pass cohort (23 attempts): 14 thesis invalidations, 4 hard-loss-cap exits, 2 positive-flow-exhaustion exits, 1 adaptive trailing exit, 1 adaptive protective exit, and 1 no-trigger unresolved position.

Fail cohort (67 attempts): 25 hard-loss-cap exits, 16 adaptive trailing exits, 11 adaptive protective exits, 4 thesis invalidations, 3 positive-flow-exhaustion exits, 5 no-trigger unresolved positions, and 3 trigger-without-successor unresolved positions.

## Interpretation

1. **Do not use v0.2 pass as a mandatory entry gate.** On this matched replay, the pass cohort had a negative median and 20 of 22 resolved outcomes were non-positive.
2. The pass cohort's +8.00% resolved mean is not robust: one +307.66% outlier drives it; without that trade, the other 21 resolved pass outcomes average -6.27%.
3. The fail cohort contained more positive resolved outcomes (20) than the pass cohort (2). Requiring a v0.2 pass would have discarded those observed fail-cohort opportunities in this sample.
4. This is consistent with the earlier Run13 price-path audit: v0.2 mostly selected launches that had already surged by the two-second decision point. It did not demonstrate profitable continuation from that point.
5. The filter is a collection-retention screen, not a mint-security check. It does not establish revoked mint/freeze authorities, safe Token-2022 extensions, sellability or locked migrated liquidity.
6. No filter threshold is changed or promoted. The comparison is one development collection and must not be presented as independent validation.

## Limitations

- Resolved-only returns are selected; 9/90 positions remain unresolved.
- One outlier dominates the pass-group mean.
- Fixed 65,000-lamport network fee is a proxy; priority fees, ATA/rent and some instruction-specific costs are omitted.
- Reserve quotes are constant-product approximations; not official Pump SDK quotes or actual fills.
- No portfolio capacity or correlated exposure constraint was applied in this per-mint replay.
- The 281 launches have complete first-ten-minute observation windows, not 30-minute post-launch windows. This audit cannot test a 1.5x-within-30-minutes criterion.
- The v0.2 screen was evaluated after the fact against an existing replay; this is not a pre-registered independent confirmation.

## Decision

Keep v0.2 as a collection-retention label only. Do not use it as a security certification or mandatory entry gate. Preserve pass, fail and undecided cohorts for future comparisons. No strategy or exit policy is promoted.

## Reproduction

Run `analysis/run13_filter_cohort_dynamic_exit_audit.py` with:
- `launches.jsonl`
- `events.jsonl`
- `collector_status.json`
- the existing `policies-100bps.json` from Run 52258194561

The script joins the existing all-screen dynamic v6 entries to the original filter decisions. It does not reconstruct reserves, request RPC data, rerun a strategy or open Session 6.
