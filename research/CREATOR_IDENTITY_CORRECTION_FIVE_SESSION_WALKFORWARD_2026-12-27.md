# Creator identity correction — five-session walk-forward replay — 2026-12-27

## Execution

- Source commit: `122a9ee42e1855a7e752db4ffb7209236777595b`.
- Dynamic walk-forward run: [52108988435](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988435), successful.
- Artifact: [17975379096](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988435/artifacts/17975379096), 28.0 MB.
- Validation after merge: [52108988579](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988579), successful.
- All five archived sessions were downloaded and rebuilt locally in Actions. No Helius requests or new collection were performed. Session 6 was not accessed.

## Creator identity coverage and corrected flow

The feature builder emitted 26,212 snapshots across the five sessions. Every one of the 1,312 launch/mint feature series with a terminal 10-second snapshot had declared launch-creator coverage of 1.0. This coverage statement applies to those feature-bearing mints, not every launch record in the original collector archives.

Comparing schema v1 to v2 at the terminal 10-second snapshot for each feature-bearing mint:

| Session | Feature-bearing mints | Former external buys removed | Former external sells removed | Mints with changed external flow |
|---|---:|---:|---:|---:|
| Dec 22 14:35 | 349 | 77 | 144 | 96 |
| Dec 22 16:19 | 238 | 52 | 76 | 68 |
| Dec 22 17:19 | 367 | 97 | 281 | 128 |
| Dec 25 07:51 | 247 | 37 | 36 | 43 |
| Dec 26 11:13 | 111 | 11 | 123 | 33 |
| **Total** | **1,312** | **274** | **660** | **368** |

These 934 buy/sell rows were trades by the declared launch creator that the old mutable-field comparison had classified as external because the TradeEvent creator value had changed. The correction removes them from external-flow measures while retaining separate launch-creator and per-TradeEvent creator features. Counts are event rows, not unique signatures or independent trades.

This confirms that creator-field transitions materially contaminated the old external-flow features in the archived sessions. It does not imply the other creator-role or wallet-attribution issues are fully resolved.

## Effect on the five-session walk-forward

The same 26,212 snapshots were processed under all eight existing fee/slippage configurations:

| Fee mode | Slippage per side | Snapshots | Paper candidates |
|---|---:|---:|---:|
| Fixed | 50 / 100 / 200 / 300 bps | 26,212 each | 0 each |
| Event-specific | 50 / 100 / 200 / 300 bps | 26,212 each | 0 each |

For event fees at 100 bps, the abstention decomposition changed:

| Reason | Before creator correction | After creator correction | Change |
|---|---:|---:|---:|
| Unknown regime: low confidence | 7,254 | 9,992 | +2,738 |
| Unknown regime: high entropy | 133 | 148 | +15 |
| Known regime: non-positive lower-confidence utility | 18,825 | 16,072 | -2,753 |
| Paper candidates | 0 | 0 | 0 |

The new creator attribution shifts more snapshots into the unknown/low-confidence regime and fewer into known regimes with negative utility. It does **not** unlock candidates. The policy remains fully abstaining at every tested configuration.

The new explicit `launch_creator_net_sell` and `trade_event_creator_net_sell` fields are carried through the walk-forward feature schema, but no new expert weights were added for them. The change in regime results is due to corrected external-flow inputs, not a new creator signal or threshold.

## Interpretation and decision

1. The old external-flow feature was not identity-safe. Keep schema v2 as the corrected baseline for future research.
2. The correction does not establish a profitable entry family and does not justify lowering the regime confidence or utility gates.
3. The five-session dynamic policy still produces zero candidates. The next experiment must investigate the actual entry/opportunity families and their executable outcomes, rather than forcing the regime classifier to emit trades.
4. Keep the new creator-specific features separate in future ablations; do not combine them into a creator score without an independent test.
5. Historical raw data was not modified. Feature snapshots were regenerated from the same archived sessions. Receipt-time and same-slot ordering limitations remain.

No entry, exit, sizing, fee or portfolio rule was promoted. No Helius calls, live signing or real-money execution occurred. Session 6 remains untouched.
