# Run 13 archive feasibility audit for gross-edge forecasting — 2026-12-28

**Source:** Existing GitHub Actions artifacts only:
- Run 52148521337, artifact pumpfun-raw-52148521337-1 (existing raw Run 13 archive).
- Run 52258194561, artifact run13-dynamic-exit-comparison (existing replay outputs at 50/100/200 bps adverse slippage).
- No new RPC, Helius request, backfill or collection was performed.

## Candidate and replay coverage

Across the three slippage variants, the matched replay cohort is unchanged:
- 25,056 successful SOL TradeEvent rows.
- 205 mints pass the broad screen.
- 115 screen-pass mints have no qualifying entry candidate.
- 90 matched entries are replayed under each policy.
- All 90 matched entries have declared launch-creator identity.
- The replay uses a $1 stake, $58/SOL, event protocol + creator fee schedule, a fixed 65,000-lamport network-fee proxy per side, and constant-product reserve quote approximations.
- The replay's exact-chain entry and successor execution rules are retained; unresolved positions are not assigned flat outcomes.

## Selected outcome sensitivity

Resolved-only summaries are descriptive and are not whole-cohort expectancy. They are shown to demonstrate that the same matched cohort is highly sensitive to adverse-slippage assumptions.

| Slippage per side | Policy | Resolved / unresolved | Mean resolved net % | Median resolved net % | P10 resolved net % |
|---:|---|---:|---:|---:|---:|
| 50 bps | fixed 8/-5 | 82 / 8 | -0.961 | -6.549 | -17.397 |
| 50 bps | adaptive combined v3 | 81 / 9 | 0.760 | -4.827 | -14.207 |
| 50 bps | adaptive combined v5 | 81 / 9 | 0.575 | -4.827 | -14.988 |
| 50 bps | adaptive combined v6 | 81 / 9 | 0.563 | -4.827 | -14.988 |
| 100 bps | fixed 8/-5 | 87 / 3 | -2.552 | -5.832 | -12.241 |
| 100 bps | adaptive combined v3 | 83 / 7 | 0.074 | -5.746 | -14.292 |
| 100 bps | adaptive combined v5 | 81 / 9 | 0.110 | -5.746 | -14.292 |
| 100 bps | adaptive combined v6 | 81 / 9 | 0.098 | -5.746 | -14.292 |
| 200 bps | fixed 8/-5 | 88 / 2 | -4.524 | -7.071 | -12.945 |
| 200 bps | adaptive combined v3 | 84 / 6 | -1.777 | -7.676 | -16.029 |
| 200 bps | adaptive combined v5 | 84 / 6 | -1.748 | -7.676 | -16.029 |
| 200 bps | adaptive combined v6 | 84 / 6 | -1.760 | -7.676 | -16.029 |

The adaptive variants do not establish a robust positive edge: resolved medians and lower tails remain negative, and the mean crosses below zero at the 200-bps stress. Unresolved cases are excluded from those resolved-only summaries, so these numbers must not be interpreted as portfolio expectancy.

## Forecast-label feasibility finding

The archived replay output is not a clean gross-edge training set:
- Its terminal exit_net_pct is policy-specific and includes fee, fixed-network-fee and slippage assumptions.
- Its adaptive_state_history contains net marks, risk-adjusted marks, flow and impact diagnostics, but not a separately recorded gross executable mark series.
- One replay policy's exit result cannot be reused as a policy-independent gross-edge label without introducing policy selection and cost contamination.
- The raw archive contains the TradeEvents needed to reconstruct reserve paths, but the matching feature snapshot and exact as-of label builder must be regenerated from the same immutable raw archive and exact linear chain components.
- The 90 matched entries are only one session and are insufficient for a credible multi-session predictive calibration, even if labels are reconstructed.

## Decision

Do not fit or report a profitable gross-edge forecast from these replay summaries. Keep the new empirical calibration harness diagnostic-only and disconnected from the entry adapter.

Next data-engineering step, using only the already archived Run 13 source: build and test a paired decision-example/label pipeline that:
1. regenerates feature snapshots from the immutable launch and TradeEvent records;
2. joins only to the same mint's exact linear reserve-chain component and position;
3. computes gross mark-to-future-executable-state before protocol, creator, network and slippage costs, preserving the exact future endpoint definition;
4. separately computes net executable proceeds from the same reserves and cost schedule;
5. records the label availability point and keeps missing successor/quote/fee cases unresolved;
6. proves that feature fields are as-of and label fields are strictly future.

Only after this labeler is independently validated should the prior-session empirical harness be run. The final confirmation session remains sealed pending user review and approval.
