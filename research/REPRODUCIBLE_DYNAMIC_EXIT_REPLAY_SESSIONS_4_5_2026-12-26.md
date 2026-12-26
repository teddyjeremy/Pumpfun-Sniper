# Reproducible dynamic-exit replay: sessions 4 and 5 — 2026-12-26

## Executive conclusion

The committed evaluator has now been run against both archived full-lifecycle sessions, using the same first-10-second entry rule and exact linear reserve-chain reconstruction. It compares nine exit policies at 50, 100, 200 and 300 bps adverse slippage per side, with event-specific protocol + creator fee metadata.

**No exit policy is validated or promoted.** The fixed +8% / -5% baseline is negative in both sessions. Pure trailing and flow-exhaustion exits produce positive resolved-only averages in session 5, but they resolve only about half the entries and produce no exits at all in session 4. Capped versions and the integrated dynamic policy are negative. Session dependence and unresolved exposure remain decisive.

## Reproducibility

- Evaluator: \`analysis/dynamic-exit-replay.py\`
- Chain reconstruction: \`analysis/reserve-transition-reconstruct.py\`
- Entry quote and baseline helpers: \`analysis/strict-chain-curve-replay.py\`
- Entry selection: first external buy after the maximum first-2-second slot plus a two-slot wait, within the first 10 seconds.
- Position: hypothetical USD 1 stake, fixed 65,000-lamport network-cost assumption per side.
- Fees: event-specific protocol + creator fee schedule.
- Entry candidates are held constant across exit policies.
- A trigger is evaluated on one event; the fill uses the next eligible successor state in the unique exact-reserve chain. Receipt timestamps do not reorder chain events. Same-slot successors are accepted only when the reserve graph is a unique linear chain.
- No interpolation, stale-price fill or fabricated exit is used.
- All unresolved paths remain unresolved, not wins, losses or flat positions.

Workflow runs and artifacts:
- Session 4: [run 51952482486](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482486), artifact ID \`17912679945\`.
- Session 5: [run 51952482460](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482460), artifact ID \`17913319900\`.
- CI syntax and full unit-test validation: [run 51952482537](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482537), successful.

## Entry and lifecycle coverage

| Coverage item | Session 4 (Dec 25) | Session 5 (Dec 26) |
|---|---:|---:|
| Successful eligible SOL TradeEvent rows | 6,169 | 10,363 |
| All-mint first-2s screen passes | 246 | 112 |
| Screen passes with no qualifying entry | 173 | 58 |
| Entry candidates mapped to a linear chain | 73 | 54 |
| Entries with zero post-entry chain states | 46 | 0 |
| Entries with 1–2 post-entry states | 15 | 0 |
| Entries with at least 3 post-entry states | 12 | 54 |
| Entries with no later-slot successor | 49 | 0 |
| Entries with no fee-bearing post-entry state | 46 | 0 |

Session 4's 73 chain-mapped entry candidates are not 73 complete exit opportunities. Forty-six have no post-entry chain state; another three have only same-slot successor observations and no later-slot successor. Only 24 have at least one later-slot successor. This explains why the earlier preliminary matched cohort used 24 session-4 entries plus all 54 session-5 entries (78 total). The broad coverage audit retains all 73 and explicitly accounts for missing lifecycle observations.

Session 5 has much stronger exit coverage: all 54 matched entries have at least three post-entry chain states, with a median of 52.5 and a maximum of 1,035.

## Results at 100 bps adverse slippage per side

Resolved-only mean and tail statistics are not whole-cohort expectancy. Read them together with resolved/unresolved counts.

### Session 4 — 73 entry candidates

| Policy | Resolved | Unresolved | Mean resolved net | Median | Worst resolved |
|---|---:|---:|---:|---:|---:|
| Fixed +8% / -5% | 15 | 58 | -5.56% | -5.23% | -9.96% |
| Hard cap -8% | 5 | 68 | -6.63% | -6.73% | -8.71% |
| Volatility stop + cap | 5 | 68 | -6.63% | -6.73% | -8.71% |
| Thesis invalidation + cap | 7 | 66 | -6.75% | -6.80% | -8.71% |
| Pure trailing (no hard cap) | 0 | 73 | — | — | — |
| Pure flow exhaustion (no hard cap) | 0 | 73 | — | — | — |
| Trailing + hard cap | 5 | 68 | -6.63% | -6.73% | -8.71% |
| Flow exhaustion + hard cap | 5 | 68 | -6.63% | -6.73% | -8.71% |
| Legacy combined (cap + trailing + flow) | 5 | 68 | -6.63% | -6.73% | -8.71% |
| Integrated combined (cap + volatility + trailing + flow + thesis) | 7 | 66 | -6.75% | -6.80% | -8.71% |

The pure trailing and pure flow policies did not trigger on this session at any tested slippage. The session's fixed baseline resolved only 15/73; the remaining 58 were unresolved, including 46 with no post-entry chain states.

### Session 5 — 54 entry candidates

| Policy | Resolved | Unresolved | Mean resolved net | Median | P10 | Worst resolved |
|---|---:|---:|---:|---:|---:|---:|
| Fixed +8% / -5% | 52 | 2 | -2.65% | -5.16% | -11.65% | -25.85% |
| Hard cap -8% | 48 | 6 | -14.91% | -11.64% | -25.85% | -52.58% |
| Volatility stop + cap | 50 | 4 | -12.81% | -10.57% | -25.85% | -52.58% |
| Thesis invalidation + cap | 50 | 4 | -4.13% | -5.76% | -16.86% | -52.58% |
| Pure trailing (no hard cap) | 27 | 27 | +7.06% | +3.86% | -3.23% | -5.28% |
| Pure flow exhaustion (no hard cap) | 27 | 27 | +14.01% | +9.56% | -3.23% | -5.75% |
| Trailing + hard cap | 50 | 4 | -8.79% | -10.28% | -25.85% | -52.58% |
| Flow exhaustion + hard cap | 50 | 4 | -5.47% | -10.28% | -25.85% | -52.58% |
| Legacy combined (cap + trailing + flow) | 50 | 4 | -7.70% | -10.28% | -25.85% | -52.58% |
| Integrated combined (cap + volatility + trailing + flow + thesis) | 50 | 4 | -4.33% | -5.41% | -16.86% | -52.58% |

The positive pure trailing and flow averages are conditional on 27 resolved entries each; the other 27 entries never triggered an exit. They are not evidence of positive full-cohort expectancy. Session 4's zero triggers show that these rules are highly session-dependent.

The nominal -8% hard cap is not a guaranteed realized loss boundary. The next executable reserve state can gap through it; the worst resolved result in session 5 was -52.58%.

## Slippage sensitivity

Mean resolved net return by policy. Counts are resolved exits out of the full session cohort; unresolved entries are not included in the mean.

### Session 4

| Policy | 50 bps | 100 bps | 200 bps | 300 bps |
|---|---:|---:|---:|---:|
| Fixed baseline | 8/73, -4.23% | 15/73, -5.56% | 19/73, -6.94% | 19/73, -8.84% |
| Pure trailing | 0/73 | 0/73 | 0/73 | 0/73 |
| Pure flow exhaustion | 0/73 | 0/73 | 0/73 | 0/73 |
| Legacy combined | 3/73, -4.95% | 5/73, -6.63% | 7/73, -8.84% | 17/73, -9.24% |
| Integrated combined | 6/73, -5.80% | 7/73, -6.75% | 8/73, -8.88% | 17/73, -9.24% |

### Session 5

| Policy | 50 bps | 100 bps | 200 bps | 300 bps |
|---|---:|---:|---:|---:|
| Fixed baseline | 51/54, -6.30% | 52/54, -2.65% | 53/54, -4.59% | 54/54, -6.83% |
| Pure trailing | 28/54, +8.22% | 27/54, +7.06% | 26/54, +8.65% | 26/54, +5.48% |
| Pure flow exhaustion | 27/54, +13.71% | 27/54, +14.01% | 24/54, +14.10% | 22/54, +15.77% |
| Legacy combined | 50/54, -5.77% | 50/54, -7.70% | 50/54, -8.68% | 52/54, -6.12% |
| Integrated combined | 50/54, -3.42% | 50/54, -4.33% | 50/54, -6.14% | 52/54, -6.17% |

The integrated combined rule does not show stable improvement over the fixed baseline across sessions or slippage settings. The pure trailing/flow means remain selection-biased because roughly half of session-5 entries do not trigger.

## Interpretation and decisions

1. **No promotion.** No exit family has demonstrated robust positive net performance across sessions and realistic execution costs.
2. **Pure trailing and flow exhaustion remain hypotheses.** Their session-5 resolved-only outcomes are positive, but session 4 produced no triggers. Their unresolved positions must remain in the risk analysis.
3. **Hard caps can gap badly.** A stop trigger is a decision boundary, not a guaranteed execution price. Any future stop design must include depth, position impact and gap-risk controls.
4. **The integrated policy is not yet an edge.** It is negative in both sessions and does not consistently beat the fixed baseline.
5. **Coverage is a first-class metric.** Session 4's missing post-entry tape is a data-quality limitation, not a strategy hold signal. Keep no-observation, no-trigger and trigger-without-successor reasons separate.
6. **No threshold tuning on these two sessions.** Preserve them as development evidence. Freeze a candidate rule family before the sixth session, which remains reserved as untouched confirmation.
7. **Next implementation work:** add position-size-specific sell-depth/impact measures, explicit portfolio capital/drawdown and overlapping-position accounting, then test dynamic sizing separately. Continue wallet/creator feature ablations only with point-in-time identities and prove incremental value over market/flow baselines.

## Known limitations

- Constant-product reserve quote approximation, not official Pump SDK quote logic.
- Fixed network fee per side; no priority-fee variability, ATA/rent or all instruction-specific fee paths.
- Creator-field mismatch can contaminate the external-flow classification; creator state is time-varying and must not be collapsed to one address.
- Receipt timestamps and transaction indexes are incomplete. Chain order is used only for unique exact-reserve linear components; ambiguous components remain excluded.
- No dynamic position sizing, portfolio capital constraints, overlapping-position simulation or equity drawdown.
- Only two full-lifecycle sessions; no out-of-sample confirmation yet.


## Position-size and reserve-depth sizing experiments

The evaluator was extended with two additional sizing comparisons at 100 bps adverse slippage per side:

1. Fixed stake grid: $0.25, $0.50, $1, $2 and $5.
2. Reserve-depth cap: maximum stake $5, reduced by binary search until the estimated immediate liquidation impact at entry is within 5, 10, 20 or 50 bps. The estimate is the constant-product curve impact for selling the acquired token amount back into the entry reserve state. This is a prototype sizing constraint, not a complete market-impact or portfolio-risk model.

Workflow runs:
- Fixed stake grid: session 4 [51952753862](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952753862), artifact \`17912669887\`; session 5 [51952749175](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952749175), artifact \`17914335554\`.
- Depth-constrained sizing: session 4 [51953064349](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953064349), artifact \`17914390365\`; session 5 [51953059346](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953059346), artifact \`17913049190\`.
- Unit/syntax validation including the depth-cap test: [51953049447](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953049447), successful.

### Fixed stake grid: fixed +8% / -5% baseline at 100 bps

| Stake | Session 4 resolved / 73 | Session 4 mean | Session 5 resolved / 54 | Session 5 mean |
|---:|---:|---:|---:|---:|
| $0.25 | 19 | -7.21% | 53 | -4.93% |
| $0.50 | 17 | -6.14% | 53 | -3.85% |
| $1.00 | 15 | -5.56% | 52 | -2.65% |
| $2.00 | 8 | -6.64% | 51 | -6.30% |
| $5.00 | 8 | -6.66% | 52 | -6.06% |

There is no monotonic stake/return relationship. Very small stakes suffer proportionally more from fixed network costs; larger stakes increase curve impact and can alter which threshold is reached first. These two sessions do not identify an optimal fixed stake.

### Reserve-depth cap: integrated combined policy at 100 bps

| Maximum immediate sell impact | Session 4 actual median stake | Session 4 resolved / 73, mean | Session 5 actual median stake | Session 5 resolved / 54, mean |
|---:|---:|---:|---:|---:|
| 5 bps | about $1.27 | 7, -6.67% | about $1.16 | 50, -4.24% |
| 10 bps | about $2.55 | 6, -6.43% | about $2.31 | 50, -4.03% |
| 20 bps | $5.00 | 6, -6.45% | about $4.63 | 50, -4.06% |
| 50 bps | $5.00 (cap not binding) | 6, -6.48% | $5.00 (cap not binding) | 50, -4.09% |

The 5-bps cap applied to all entries; the 10-bps cap applied to all entries; the 20-bps cap applied to 29/73 session-4 and 38/54 session-5 entries; the 50-bps cap did not bind. The size constraint makes stake responsive to curve depth, but it does not turn the integrated exit rule profitable. At each cap the resolved mean remains negative in both sessions, and unresolved exposure remains high in session 4.

### Sizing decision

- Keep the depth-cap mode as an experimental control, not an approved sizing rule.
- Do not select a cap by the best resolved-only mean from these two sessions.
- Dynamic sizing still needs portfolio-level capital limits, concurrent-position handling, drawdown constraints, volatility/uncertainty scaling and an untouched confirmation session.
- The current immediate-impact estimate uses entry reserves only. Next, test expected liquidation impact across the full path and account for reserve depletion before entry, other open positions and simultaneous exits.


## Concurrent-position and unresolved-exposure audit

The evaluator now reports peak concurrent positions, peak committed stake, terminal unresolved stake, unpriced exposure, unresolved last-mark PnL estimates and realized-only PnL drawdown. Within a slot, it conservatively adds new entries before processing exits. Same-slot realized PnL is aggregated rather than arbitrarily ordered.

### Portfolio exposure at 100 bps, fixed $1 stake

| Policy | Session | Peak concurrent positions | Peak committed stake | Unresolved stake at tape end | Unpriced unresolved stake | Realized PnL | Unresolved last-mark PnL estimate |
|---|---|---:|---:|---:|---:|---:|---:|
| Fixed baseline | 4 | 58 | $58 | $58 | $46 | -$0.83 | -$0.51 on priced subset |
| Pure trailing | 4 | 73 | $73 | $73 | $46 | $0.00 | -$1.38 on priced subset |
| Pure flow exhaustion | 4 | 73 | $73 | $73 | $46 | $0.00 | -$1.38 on priced subset |
| Integrated combined | 4 | 66 | $66 | $66 | $46 | -$0.47 | -$0.90 on priced subset |
| Fixed baseline | 5 | 4 | $4 | $2 | $0 | -$1.38 | -$0.10 |
| Pure trailing | 5 | 27 | $27 | $27 | $0 | +$1.91 | -$8.00 |
| Pure flow exhaustion | 5 | 27 | $27 | $27 | $0 | +$3.78 | -$7.92 |
| Integrated combined | 5 | 6 | $6 | $4 | $0 | -$2.16 | -$0.05 |

Session 5's pure trailing and flow policies look positive if only resolved exits are counted. But all 27 unresolved positions in each policy remain open. Marking each at its last observed executable reserve quote gives an estimated combined realized-plus-unrealized PnL of about -$6.09 for trailing and -$4.14 for flow exhaustion. These are terminal mark estimates, not actual exits, and may be stale; they nevertheless show why resolved-only means are misleading.

Session 4 is worse from a coverage perspective: trailing and flow leave all 73 entries unresolved, with 46 positions carrying no post-entry mark at all. Their full terminal PnL is not identifiable from this tape. The integrated combined rule leaves 66 positions unresolved, including the same 46 unpriced positions.

The realized-only drawdown field is not full portfolio drawdown: it excludes mark-to-market on open positions. A complete equity curve still requires reliable global event ordering and mark updates for every open position. The exposure audit is a conservative capital-commitment diagnostic, not a validated portfolio simulator.


## Slot-bucket mark-to-market extension

A further evaluator revision now records each position's entry liquidation mark and subsequent executable reserve marks, then aggregates them by global slot. It uses a conservative same-slot convention: add entries, update all available marks, then process exits. Cross-mint transaction order inside a slot is not guessed. The session-end mark age is measured against the maximum slot across all linear reserve chains, not only chains containing selected entries.

Latest replay runs:
- Session 4: [51953785134](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953785134), artifact \`17913963200\`.
- Session 5: [51953785148](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953785148), artifact \`17914680322\`.

### Terminal portfolio marks and drawdown estimate at 100 bps

| Policy | Session | Realized PnL | Unresolved post-entry mark PnL | Entry-only stale mark PnL | Realized + post-entry mark | Realized + all available marks | Estimated max drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed baseline | 4 | -$0.83 | -$0.51 | -$2.41 | -$1.34 | -$3.76 | $3.78 |
| Pure trailing | 4 | $0.00 | -$1.38 | -$2.41 | -$1.38 | -$3.79 | $3.82 |
| Pure flow exhaustion | 4 | $0.00 | -$1.38 | -$2.41 | -$1.38 | -$3.79 | $3.82 |
| Integrated combined | 4 | -$0.47 | -$0.90 | -$2.41 | -$1.37 | -$3.78 | $3.81 |
| Fixed baseline | 5 | -$1.38 | -$0.10 | $0.00 | -$1.48 | -$1.48 | $1.90 |
| Pure trailing | 5 | +$1.91 | -$8.00 | $0.00 | -$6.09 | -$6.09 | $6.77 |
| Pure flow exhaustion | 5 | +$3.78 | -$7.92 | $0.00 | -$4.14 | -$4.14 | $5.92 |
| Integrated combined | 5 | -$2.16 | -$0.05 | $0.00 | -$2.21 | -$2.21 | $2.57 |

Session 4's entry-only marks are not current prices: 46 positions have no post-entry mark. Their entry marks are carried only as a stale placeholder, with unresolved mark-age medians around 4,916–5,094 slots and a maximum of 8,325 slots. The all-marks PnL and drawdown estimates for session 4 are therefore not reliable current-equity estimates; the $46 of unpriced post-entry stake remains a hard coverage gap.

Session 5 has no entry-only/unpriced positions, but unresolved marks are still stale: pure trailing/flow median mark age is 701 slots and maximum is 2,906; integrated combined median is 525 slots and maximum 1,433. The positive resolved-only trailing/flow PnL is offset by negative unresolved last marks. The integrated combined rule remains negative.

These are slot-bucket mark-to-market diagnostics, not executable account equity. Last observed quotes can be stale; there is no guarantee they can be filled at those prices. The drawdown estimate carries last marks for open positions and should be treated as a conservative research diagnostic, not a production risk statistic.
