# Creator-flow cohort audit — first 10 seconds (2026-12-22)

## Question

Does creator selling in the opening seconds justify excluding a launch, or does it carry useful information about subsequent first-10-second price movement?

This is an exploratory audit of the 2026-12-22 credit-budgeted session. It does not change the frozen Strict Early Impulse v0.3 result (0/323 passes).

## Cohort and coverage

- Explicit normal-mode launch cohort: 323.
- Launches with retained successful normal-mode compact TradeEvents: 246.
- Launches without retained compact TradeEvent coverage: 77. These are missing observations, not zero-trade launches.
- Mayhem and unknown-mode launches are excluded.
- All measurements are restricted to the first 10 seconds after launch.

Among the 246 covered launches:
- 56 had at least one creator sell in the first 2 seconds.
- 86 had at least one creator sell in the first 10 seconds.
- 141 creator sell transactions had a usable pre-sell virtual SOL reserve denominator.
- Creator sell size / pre-sell virtual SOL reserve: median 3.303%; 90th percentile 11.017%.

## Exploratory post-2-second entry comparison

For each covered launch, the proxy entry is the first external buy at or after 2 seconds. The proxy outcome is the percentage change from that trade's reserve-ratio price to the final available reserve-ratio mark within the first 10 seconds. This is not an executable fill simulation and does not include a fee/impact model.

| Creator sold in first 2s? | Entries with later mark | Median forward mark | Mean forward mark | Positive |
|---|---:|---:|---:|---:|
| Yes | 11 | +12.49% | +12.09% | 63.6% |
| No | 51 | -0.80% | +2.18% | 47.1% |

The apparent difference is not evidence that creator selling is bullish. The groups are small and unmatched; conditioning on a later external entry and a later mark introduces selection effects. Creator selling may coincide with different launch structures, creator initial allocation, external demand, or timing. It is not a causal comparison.

### Coarse external-buy-volume strata

| External buy volume in first 2s | Creator sold? | n | Median | Mean | Positive |
|---|---|---:|---:|---:|---:|
| <1 SOL | Yes | 4 | +9.35% | +7.85% | 75.0% |
| <1 SOL | No | 39 | -0.80% | +2.96% | 46.2% |
| 1–3 SOL | Yes | 0 | — | — | — |
| 1–3 SOL | No | 5 | -5.67% | -1.29% | 40.0% |
| 3–6 SOL | Yes | 4 | +3.96% | +19.80% | 50.0% |
| 3–6 SOL | No | 4 | -3.06% | -1.37% | 50.0% |
| >=6 SOL | Yes | 3 | +17.67% | +7.45% | 66.7% |
| >=6 SOL | No | 3 | +3.89% | +2.50% | 66.7% |

These are descriptive slices, not matched controls. They do not isolate creator flow from buyer breadth, launch age, creator size, or other confounders.

## Interpretation and decision

1. A blanket creator-sell veto is not supported by this session. The small creator-sell subgroup did not have worse subsequent reserve-mark outcomes.
2. The reverse rule (“creator selling is bullish”) is equally unsupported. The sample is small, selected, and confounded.
3. Creator buys and sells should be measured separately from external flow. Creator-funded early reserve movement must not be counted as external demand.
4. Creator sell size relative to pre-sell virtual SOL reserve is a more meaningful descriptive field than raw SOL amount alone, but this audit does not establish a predictive threshold.
5. **No creator-flow entry or veto rule is approved.** Do not retune the failed Strict v0.3 screen using this same holdout.

Future testing should use a fresh independent session, compare matched launches on external buy volume and breadth, and preserve the strict first-10-second window.

## Limitations

- Compact TradeEvent coverage is incomplete for 77 of the 323 normal-mode launches.
- `elapsed_ms` is local notification receipt time, not exact chain execution time.
- Same-slot transaction order is not reconstructed because transaction index is unavailable.
- Reserve-ratio marks are not executable bonding-curve quotes or fills.
- The comparison uses the final observed mark after entry, not a realistic stop/target execution model.
- No causal inference, common-wallet ownership inference, or live-trading claim is made.
