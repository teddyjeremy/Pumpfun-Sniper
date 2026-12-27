# Adaptive v5 fee-independent risk replay — 2026-12-27

## Question

Does separating market/strategy risk from the fixed round-trip network fee improve the adaptive exit policy on the fully recovered session 4 and archived session 5 datasets?

## Implementation

Added the research-only policy `adaptive_combined_v5_fee_independent` to `analysis/dynamic-exit-replay.py`.

For each position:

```
fixed_fee_share_pct = 2 * network_fee_lamports / stake_lamports * 100
risk_mark_pct = economic_net_return_pct + fixed_fee_share_pct
```

V5 uses `risk_mark_pct` for:
- recent mark changes and volatility;
- peak return and trailing activation/giveback;
- the adaptive protective and trailing boundaries;
- hard-loss-cap and boundary crossing checks;
- the return-sign component of flow-exhaustion logic.

V5 uses precise reserve-derived exit-impact ratios, matching v4's depth precision. External SOL flow itself is unchanged. Actual entry/exit economics remain unchanged: realized PnL and reported exit returns continue to include fixed network fees, curve/protocol fees, and modeled slippage. The fixed-fee add-back is a risk-accounting basis only, not a claim that fees are recoverable.

V3 and v4 remain in the policy set as comparison controls. Added a regression test that checks the same market-return path reaches the same v5 risk threshold for two stake sizes with different fixed-fee burdens, while their economic net returns remain different.

## Results

All figures below use the same entry rules, session-risk budget, reserve chains, event fee mode, slippage assumptions, and 130,000-lamport round-trip fixed network fee for the v3/v5 comparison. PnL and drawdown are in USD on the illustrative research budget. A capacity abstention means the portfolio could not open another position while existing positions still occupied slots; it is not an entry-quality rejection. Unresolved positions are not treated as flat or resolved. In the no-floor v5 runs, the 35 session-4 and 7 session-5 abstentions were portfolio-capacity abstentions. In the 10%/5% v5 fee-floor runs, the 40/49 session-4 and 20/30 session-5 abstentions were all `fixed_fee_share_limit` rejections.

### Session 4 — 73 matched entries

| Fee-floor setting | Policy | Resolved | Unresolved | Capacity/fee abstentions | Mean resolved net % | Median % | Worst % | Realized net PnL | Estimated max DD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Off | v3 | 73 | 0 | 0 | -32.45 | -12.58 | -873.94 | -0.9469 | 0.9618 |
| Off | v5 | 35 | 3 | 35 capacity | -11.41 | -10.30 | -58.31 | -0.5595 | 0.7581 |
| 10% | v3 | 49 | 0 | 24 fee-floor | -9.10 | -9.77 | -17.53 | -0.7190 | 0.7339 |
| 10% | v5 | 32 | 1 | 40 fee-floor/capacity | -10.57 | -10.25 | -58.31 | -0.5282 | 0.7096 |
| 5% | v3 | 29 | 0 | 44 fee-floor | -8.30 | -8.96 | -17.53 | -0.5055 | 0.5204 |
| 5% | v5 | 24 | 0 | 49 fee-floor/capacity | -7.70 | -8.82 | -55.91 | -0.3590 | 0.5259 |

The v5 baseline reduced realized loss relative to v3, but it resolved fewer than half as many positions and left three unresolved while 35 later candidates were blocked by occupied portfolio slots. At 10% and 5% fee floors, v5 also reduced the number of executed positions; its smaller aggregate loss is therefore not evidence of a better per-trade edge. The v5 worst resolved trade was materially worse than v3 at both fee-floor settings. At 5%, the estimated drawdown was slightly higher under v5.

### Session 5 — 54 matched entries

| Fee-floor setting | Policy | Resolved | Unresolved | Capacity/fee abstentions | Mean resolved net % | Median % | Worst % | Realized net PnL | Estimated max DD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Off | v3 | 53 | 1 | 0 | -10.46 | -10.94 | -34.74 | -0.4986 | 0.6000 |
| Off | v5 | 44 | 3 | 7 capacity | -11.13 | -10.56 | -65.16 | -0.4784 | 0.5996 |
| 10% | v3 | 37 | 1 | 16 fee-floor | -6.82 | -8.72 | -25.68 | -0.3641 | 0.4655 |
| 10% | v5 | 33 | 1 | 20 fee-floor/capacity | -7.72 | -7.86 | -59.48 | -0.3782 | 0.4815 |
| 5% | v3 | 25 | 1 | 28 fee-floor | -3.57 | -6.16 | -23.94 | -0.2050 | 0.3476 |
| 5% | v5 | 23 | 1 | 30 fee-floor/capacity | -4.39 | -6.16 | -23.90 | -0.2276 | 0.3509 |

Session 5 does not confirm a v5 advantage. Without a fee floor, v5 has a slightly smaller aggregate realized loss but fewer resolved positions, more unresolved positions, and a substantially worse worst trade. With either fee floor, v5's aggregate realized PnL and estimated drawdown are worse than v3. Session 5 is not a pristine holdout.

## Interpretation

1. The fee-independent risk basis corrects the mechanical distortion in stop thresholds: the same market return is no longer assigned a different risk mark solely because fixed network fees are a larger fraction of a smaller stake.
2. That accounting correction did **not** produce a robust trading improvement. V5 changes exit timing and position occupancy, which causes more capacity abstentions in the portfolio replay.
3. V5 did not produce positive expectancy in either session. Its worst-tail outcomes are concerning, especially in session 4 with 10% and 5% fee floors and session 5 with no/10% floor.
4. Lower aggregate losses are confounded by fewer executed positions and must not be presented as evidence of superior signal quality.
5. No v5 stop, trailing, flow, fee-floor, or sizing rule is approved for a live bot.

## Validation and artifacts

- Session-4 fee-floor replay: [workflow run 52068674050](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674050).
- Session-5 fee-floor replay: [workflow run 52068674026](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674026).
- Validation: [workflow run 52068674031](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674031), 167 tests passed.
- Session 4 uses the recovered 73-entry chain set. Session 5 uses the archived raw TradeEvents and reconstructed exact reserve chains.
- Session 6 was not read or used. Live signing and live trading remain disabled.

## Next research question

Do not tune v5 against these same sessions. Next, isolate why v5 creates longer-lived open positions and worse tail fills: compare matched per-entry trigger state, trigger-to-successor fill path, fee-independent risk mark, full economic net return, and the exact position-slot occupancy timeline. Then test any frozen candidate on a genuinely separate session before considering promotion.
