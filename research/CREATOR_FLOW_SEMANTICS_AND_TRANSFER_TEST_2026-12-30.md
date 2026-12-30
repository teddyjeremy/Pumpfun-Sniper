# Creator-flow semantics and transfer test — 2026-12-30

## Decision

Do not add a creator-flow filter to Strict Pressure V1. The field is causally constructed and its sign is clear, but the retrospective cut does not reach 3:1 and its threshold does not transfer robustly between the two cohorts.

## Exact field semantics

The paired-dataset builder computes:

`launch_creator_net_sell_sol = (creator_sells - creator_buys) / 1e9`

The calculation in `analysis/dynamic_strategy_paired_dataset.py` uses only the reconstructed mint chain through the current decision position. It identifies the launch creator from the launch record (`creator_arg`, falling back to `creator`) and sums that wallet's SOL-quoted successful buy and sell event amounts.

Therefore:

- Positive value = launch creator net sold SOL on this mint in the observed chain so far.
- Negative value = launch creator net bought SOL on this mint in the observed chain so far.
- Zero = no net creator flow in the included events (not proof of no creator activity).
- The feature is cumulative through the decision event; at the strict-pressure entry it covers chain positions 0 and 1 only.

It is **not** a measure of creator wallet holdings, all creator wallet activity, linked-wallet selling, non-SOL pool activity, or creator behaviour across other mints. It does not include activity that is absent from the captured SOL-quoted normal-mode event chain. The field is a point-in-time flow feature, not a complete developer/rug-risk verdict.

The feature is generated from launch metadata and the observed event chain. The builder explicitly compares each event wallet with the immutable launch creator for this feature. The separate `trade_event_creator` identity is used in the external-flow exclusion logic, not as a replacement launch-creator identity for this field.

## Source cohorts and baseline

The exact archived paired datasets and strict-pressure replay outputs were re-opened:

- Cohort 1: raw artifact `18183172109`, replay artifact `18244485065`, workflow [52757325779](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52757325779).
- Cohort 2: raw artifact `18179381228`, replay artifact `18244193867`, workflow [52759110969](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52759110969).

The strict-pressure baseline had 19 candidates in cohort 1 (18 resolved) and 18 resolved candidates in cohort 2. Across both, 21 wins / 15 losses = 1.40:1, with 13 resolved trades at +50% or better.

For the creator analysis, the strict-pressure entry decision at position 1 was joined to its creator-flow feature. Returns are the existing net reserve-quote proxy returns, not executable fills.

## Retrospective cut

The previously noticed cut was:

`launch_creator_net_sell_sol >= -0.98765432`

This retains creators who have not accumulated more than about 0.988 SOL of net buys in the first two observed trade events. It is not a “creator is not selling” filter; because the field is sells minus buys, the cut removes the strongest early net creator-buy observations.

| Cohort | Selected | Resolved | Wins | Losses | W/L | +50% trades |
|---|---:|---:|---:|---:|---:|---:|
| Cohort 1 | 15 | 15 | 10 | 5 | 2.00:1 | 7 |
| Cohort 2 | 11 | 11 | 8 | 3 | 2.67:1 | 4 |
| Combined | 26 | 26 | 18 | 8 | 2.25:1 | 11 |

It preserves 11 of the 13 +50% trades, but it does not reach 3:1.

## Threshold transfer check

To check whether a threshold learned on one cohort transfers to the other, thresholds were selected on one cohort only, using the best W/L among cuts retaining at least eight resolved trades. The same threshold was then applied unchanged to the other cohort.

| Threshold source | Selected threshold | Training result | Other cohort result |
|---|---:|---:|---:|
| Cohort 1 | >= −0.98765432 SOL | 10W / 5L = 2.00:1 (15 trades) | Cohort 2: 8W / 3L = 2.67:1 (11 trades) |
| Cohort 2 | >= −1.4 SOL | 9W / 3L = 3.00:1 (12 trades) | Cohort 1: 10W / 5L = 2.00:1 (15 trades) |

The threshold selected from cohort 2 reaches 3:1 only in its own training cohort; it falls to 2:1 in cohort 1. The cohort-1-selected threshold also fails to reach 3:1 in either cohort. The apparent 3:1 is therefore not transferable evidence.

## Interpretation and next action

1. The feature's implementation and sign are now verified: positive means creator net selling; negative means creator net buying.
2. A cut that removes heavy early creator net buyers improves the pooled ratio from 1.40:1 to 2.25:1, while retaining 11/13 +50% winners.
3. The cut is still below the 3:1 target, and its threshold is unstable across cohorts.
4. Do not add it as a hard gate to the frozen entry rule. Keep it as a logged diagnostic feature.
5. A meaningful next test requires a genuinely untouched cohort. Freeze the existing pressure signal and creator-flow semantics before looking at that cohort. Report the filter's impact on wins, losses, unresolved entries, +50% winners, and missed losses separately.

## Reproducibility notes

- Feature source: `analysis/dynamic_strategy_paired_dataset.py`, function `causal_features`.
- Entry decision position: 1.
- Cohort 1 paired dataset: 76,169 decision rows and 76,169 chain-state rows; no missing launch creator identities, no missing entry fee records, and no duplicate reserve-chain conflicts.
- Cohort 2 paired dataset: 45,583 decision rows and 45,583 chain-state rows; no missing launch creator identities, no missing entry fee records, and no duplicate reserve-chain conflicts.
- The feature remains limited by capture coverage and launch-creator identity; it cannot establish whether a separate wallet is linked to the creator.
- All PnL figures remain reserve-quote proxy estimates with existing fees and network-cost assumptions, not measured SDK fills or actual realized trades.
