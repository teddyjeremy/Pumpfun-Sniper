# Run 13 paired-chain dataset — first outcome diagnostics

**Dataset artifact:** GitHub Actions run 52298859868, artifact \`paired-causal-run13-52298859868-1\`.
**Source:** Existing Run 13 archive from workflow run 52148521337. No RPC, new collection or backfill was performed.

## Reconstructed coverage

| Measure | Result |
|---|---:|
| Successful trade rows seen | 43,157 |
| Exact native-SOL quote rows eligible before deduplication | 41,966 |
| Non-SOL quote rows excluded | 1,191 |
| Duplicate conflicts | 0 |
| Exact reserve-continuity edges | 41,588 |
| Linear components | 378 |
| Isolated components retained as unresolved | 17 |
| Ambiguous/branched components | 0 |
| Decision examples | 41,966 |
| Decisions with at least one observed future successor | 41,588 |
| Terminal unresolved decisions | 378 |
| Referenced decision × future-state pairs | 13,916,974 |
| Missing entry fee schedules / missing creator identities / missing future fee schedules | 0 / 0 / 0 |

Every decision is based on a post-event state and features from that state and earlier positions in the same exact linear reserve component. Every future path points only to later positions in that same component. The builder stores each state once and references the path; it does not write a 14-million-row Cartesian output.

## Immediate next-successor diagnostics

The next observed successor is an event-based label, not a fixed time horizon. Across 41,588 resolved decisions:

| Metric | Gross reserve-quote edge | Fee-only net proxy |
|---|---:|---:|
| Mean | -4.37 bps | -254.09 bps |
| Median | -4.87 bps | -251.68 bps |
| P10 | -264.42 bps | -504.89 bps |
| P90 | +245.99 bps | -11.58 bps |
| Positive outcomes | 38.21% | 9.48% |

The fee-only proxy applies the event-reported combined protocol + creator fee at entry and the future event's fee schedule at exit. It excludes network fees, slippage haircuts and delay adverse selection. Therefore it is not a complete net-execution result; actual net outcomes would be worse if those costs are positive.

The fee schedule across the 41,966 states is 125 bps on 41,351 states, 225 bps on 614 states and 95 bps on one state. The dominant 125-bps schedule explains much of the approximately 250-bps round-trip fee drag.

## Event-count path diagnostics

These are different successor-count observations along each decision's full future path, not fixed holding-time recommendations. Coverage naturally falls as the requested successor count grows.

| Successor index | Evaluated | Mean fee-only net bps | Median fee-only net bps | P10 bps | P90 bps | Positive % |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 41,588 | -254.09 | -251.68 | -504.89 | -11.58 | 9.48 |
| 2 | 41,227 | -251.00 | -251.97 | -676.39 | +153.75 | 15.46 |
| 3 | 40,907 | -249.09 | -252.12 | -813.34 | +269.12 | 18.60 |
| 5 | 40,330 | -247.39 | -253.56 | -1,013.93 | +450.68 | 21.63 |
| 10 | 39,089 | -245.94 | -259.93 | -1,419.19 | +761.80 | 24.98 |
| 25 | 36,065 | -232.43 | -277.30 | -2,040.74 | +1,320.49 | 30.77 |
| 50 | 32,111 | -146.64 | -272.85 | -2,751.29 | +2,041.40 | 35.87 |
| 100 | 26,753 | -109.21 | -242.99 | -3,140.68 | +2,739.56 | 39.82 |
| 200 | 20,381 | -107.46 | -229.13 | -3,853.76 | +3,154.97 | 41.39 |

Even at 200 observed successor events, the mean and median fee-only net results remain negative, with a very wide downside tail. Event count is not elapsed time, and this table is not a policy replay. It only describes how the observed path distribution changes as more reserve states become available.

## Candidate feature hypotheses — not validated edges

For chains with at least ten decision states, per-chain Spearman correlations were calculated between each as-of feature and the next-successor gross edge. The table reports the median correlation across chains and the fraction of eligible chains with a positive correlation. It avoids treating all 41,588 repeated states as independent observations, but it remains a single-session exploratory diagnostic.

| Feature | Eligible chains | Median within-chain rho | Fraction positive |
|---|---:|---:|---:|
| Recent five-event external net flow | 225 | +0.143 | 75.6% |
| Top external buyer share | 225 | +0.156 | 83.6% |
| Launch-creator net selling | 175 | -0.171 | 16.0% |
| Cumulative external net flow | 225 | -0.177 | 16.0% |
| Unique external buyers | 225 | -0.278 | 11.6% |

This suggests two hypotheses worth testing chronologically: recent external net flow may carry more immediate information than cumulative buy counts, and launch-creator selling may be a downside-context feature. Neither is an entry rule. The features are autocorrelated, chain states are dependent, and this is one session with no untouched multi-session validation or multiple-testing correction.

## What this does and does not establish

1. The archive can now support a causal, exact-chain paired dataset for this session.
2. The immediate successor's gross reserve movement is nearly flat on average, while observed protocol + creator fees create a large negative fee-only net edge.
3. Some longer event paths contain large positive tails, but also severe negative tails. Those path maxima are hindsight information and must never be used as live forecasts.
4. There is no demonstrated positive-expectancy policy. The dataset does not prove that any candidate entry or exit rule is profitable.
5. The current paired feature schema is v1 and is deliberately not wired to the existing v2 forecast harness or entry adapter.
6. Receipt-time timestamps are not used to order events; block time / transaction index coverage remains insufficient for a reliable wall-clock horizon analysis.

## Next research step

Build a deterministic, point-in-time wallet-intelligence join using existing creator history, wallet history and relationship-graph outputs. It must use only evidence available before the decision state, preserve missing-history coverage, and not infer wallet quality from future behaviour. Then test whether wallet/creator context adds incremental information beyond recent external flow, top-buyer concentration and launch-creator selling, using chronological session holdouts.

Do not promote the feature hypotheses into a dynamic entry policy until that incremental value survives later-session validation and all fees, network costs, slippage and execution uncertainty are included.
