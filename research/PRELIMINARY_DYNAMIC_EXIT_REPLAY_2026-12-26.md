> **Reproducible follow-up:** The committed evaluator has since been run across sessions 4 and 5 at 50/100/200/300 bps. The full coverage-aware results and cohort reconciliation are in [REPRODUCIBLE_DYNAMIC_EXIT_REPLAY_SESSIONS_4_5_2026-12-26.md](REPRODUCIBLE_DYNAMIC_EXIT_REPLAY_SESSIONS_4_5_2026-12-26.md). Use that report for the latest reproducible results; this document preserves the original exploratory notebook results and assumptions for audit history.

# Preliminary dynamic exit replay on existing full-lifecycle data — 2026-12-26

## Executive result

A first matched comparison was run on the two archived sessions with longer post-entry tapes: 2026-12-25 and 2026-12-26. The earlier three sessions are not used for this full-lifecycle exit test because their available tapes are too short to evaluate these exit families meaningfully.

The diagnostic cohort produced **78 entries with a usable exact linear reserve-chain path** (24 from Dec 25; 54 from Dec 26). Every policy used the same entries, hypothetical $1 stake, event-specific protocol + creator fees, a fixed 65,000-lamport network-cost assumption per side, and adverse slippage sensitivity. A trigger was observed on one chain event and the simulated fill was taken only at the next eligible event in that same chain.

**No dynamic policy is approved.** The results are exploratory, the sample is small, and many paths remain unresolved.

## Matched policy results at 100 bps adverse slippage per side

| Exit policy | Matched entries | Resolved | Unresolved | Mean resolved net | Median resolved net |
|---|---:|---:|---:|---:|---:|
| Fixed +8% / -5% baseline | 78 | 66 | 12 | -3.43% | -5.25% |
| Hard loss cap -8% | 78 | 53 | 25 | -14.17% | -11.60% |
| Peak trailing prototype | 78 | 26 | 52 | +7.31% | +3.75% |
| Flow-exhaustion prototype | 78 | 27 | 51 | +13.25% | +9.56% |
| Combined dynamic prototype | 78 | 55 | 23 | -8.08% | -8.71% |

Resolved-only averages are **not whole-cohort expectancy**. The trailing and flow-exhaustion policies only resolve about one-third of the cohort; the remaining paths cannot be treated as flat, winning, or losing trades. Their attractive resolved-only averages are therefore strongly subject to selection bias.

The combined dynamic prototype is not better than the fixed baseline in this test: its mean resolved outcome is more negative and its median is worse. The -8% hard cap also overshoots materially because the next executable observed chain state can be much worse than the trigger state. This is direct evidence that a nominal stop boundary is not a guaranteed fill price.

## What the prototypes actually tested

- **Fixed baseline:** trigger at net +8% or -5%; execute at the next eligible chain state.
- **Hard cap:** trigger at net -8%; execute at the next eligible chain state. This is a protective cap prototype, not a volatility-aware stop.
- **Trailing:** once net profit has reached +4%, protect 65% of the observed peak net return (35% peak giveback), with a +1% floor; execute at the next eligible chain state.
- **Flow exhaustion:** when current net return is positive and the most recent five chain events have non-positive external net flow and at least two external sells, exit at the next eligible chain state.
- **Combined:** hard -8% cap first, then the same trailing rule, then the flow-exhaustion rule.

These are deliberately simple research prototypes. No threshold has been optimized against this sample. The experiment did **not yet** test volatility-scaled stops, depth/position-impact stops, thesis invalidation, partial exits, or dynamic position sizing.

## Slippage sensitivity

Mean resolved net return by policy:

| Slippage per side | Fixed baseline | Hard cap | Trailing | Flow exhaustion | Combined |
|---:|---:|---:|---:|---:|---:|
| 50 bps | -6.07% | -14.40% | +8.96% | +12.94% | -6.41% |
| 100 bps | -3.43% | -14.17% | +7.31% | +13.25% | -8.08% |
| 200 bps | -5.91% | -14.89% | +8.81% | +13.26% | -9.18% |
| 300 bps | -7.43% | -11.56% | +6.16% | +14.87% | -7.45% |

The resolved counts vary by slippage and policy. The positive trailing/flow means remain resolved-only and cannot establish positive expectancy. Fixed and combined policies are negative at every tested slippage level.

## Session stability

At 100 bps:
- **Dec 25 session:** fixed baseline resolved 14/24, all were stop exits (mean -5.72%). The trailing and flow rules produced no resolved exits. The combined rule resolved 5/24, all hard-cap exits (mean -6.63%).
- **Dec 26 session:** fixed baseline resolved 52/54 (37 stops, 15 targets; mean -2.81%). Trailing resolved 26/54 (mean +7.31%); flow exhaustion resolved 27/54 (mean +13.25%). Combined resolved 50/54 (33 hard-cap, 11 trailing, 6 flow exits; mean -8.23%).

The sharp difference between sessions is a warning against treating a profitable-looking exit family as robust. The later session supplies almost all of the positive trailing/flow observations.

## Important coverage and interpretation limits

1. These 78 are the entries for which the current offline reconstruction produced a usable exact linear reserve chain. They are not all launches, all eligible mints, or all possible entry candidates in the two sessions.
2. The two full-tape sessions are too few for strategy promotion. The first three sessions remain useful for first-10-second entry and regime research, but not equivalent full-lifecycle exit validation.
3. A triggered exit uses the next observed event in the same exact chain. If that event gaps through the boundary, the simulated loss/profit reflects the worse executable state; it is not filled at the trigger price.
4. Missing or disconnected chain paths remain excluded/unresolved. No stale mark, interpolation, or fabricated exit is used.
5. The network fee is a fixed assumption; fee accounting still omits some possible instruction-specific and priority costs.
6. There is no portfolio-level overlapping-position, capital constraint, drawdown, or correlated-mint simulation in this experiment.
7. Receipt-time/event-order limitations and missing transaction indices remain relevant. Do not interpret receipt order as definitive within-slot execution order.

## Research decisions

- Keep the fixed +8% / -5% result as a baseline only.
- Do not promote the trailing or flow-exhaustion prototypes based on their resolved-only means.
- Do not use the -8% trigger as a claimed maximum realized loss; next-state gaps can exceed it.
- Next implement volatility/depth-aware risk boundaries, thesis invalidation, and peak-relative profit protection with a hard risk budget and explicit gap/slippage accounting.
- Add portfolio-level equity and drawdown reconstruction, including unresolved positions and overlapping launches.
- Preserve the five existing sessions for development/validation; collect later full-lifecycle sessions for out-of-sample confirmation. The next genuinely later session should be held untouched once the candidate rules are frozen.

