# Dynamic walk-forward abstention audit — 2026-12-27

## Decision

The five-session dynamic walk-forward's zero-candidate result is fully explained by two explicit gates in the existing policy. It is not caused by missing feature coverage in this artifact.

Source: run 51948355510, artifact 17912755706, `dynamic-walkforward-event-100bps.json`. The diagnostic covers 26,212 snapshots across five chronological sessions. Snapshots are repeated observations of launches; they are not 26,212 independent trade samples.

## Exact abstention decomposition

| Gate/reason | Snapshots | Share of all snapshots |
|---|---:|---:|
| Regime gate: low maximum regime probability | 7,254 | 27.68% |
| Regime gate: entropy above limit | 133 | 0.51% |
| Known regime, lower-confidence utility <= 0 | 18,825 | 71.82% |
| Positive-utility known regime abstentions | 0 | 0.00% |
| Paper candidates | 0 | 0.00% |
| **Total** | **26,212** | **100%** |

Every snapshot had maximum feature coverage of 1.0. The 7,387 unknown-regime decisions therefore came from confidence/entropy, not missing feature coverage. Among the 18,825 known-regime snapshots, every lower-confidence utility was negative.

For known regimes, lower-confidence utility ranged from -0.2070 to -0.0496. No known-regime snapshot was close to or above the zero utility threshold.

## Why the utility gate rejects

At 100 bps adverse slippage per side, the chronological expert ledger was:

| Regime | TP | SL | Unresolved | Resolved TP/SL |
|---|---:|---:|---:|---:|
| Coordinated accumulation | 0 | 1 | 35 | 1 |
| Organic expansion | 6 | 61 | 349 | 67 |
| Whale impulse | 7 | 16 | 256 | 23 |
| Second wave | 0 | 0 | 10 | 0 |
| Exhaustion | 3 | 19 | 113 | 22 |
| Distribution | 0 | 0 | 43 | 0 |

The model estimates unresolved-path probability separately from TP/SL probability. The large unresolved counts and poor resolved TP/SL balance pull expected utility down. Unresolved outcomes are not relabelled as losses, but the current policy applies a gap-risk penalty because the position may not have a verified executable exit path.

This is a legitimate conservative reason to abstain under the current evidence. It also exposes the next engineering/research question: the outcome labels are based on one prescribed entry family and fixed +8% / -5% exit labels, not a broad dynamic entry/exit strategy. The policy's expected utility is therefore not yet a calibrated estimate for alternative candidate rules.

## Per-session decomposition

| Session (UTC) | Snapshots | Unknown regime | Known regime, negative utility | Candidates |
|---|---:|---:|---:|---:|
| Dec 22 14:35 | 6,980 | 2,211 | 4,769 | 0 |
| Dec 22 16:19 | 4,760 | 1,299 | 3,461 | 0 |
| Dec 22 17:19 | 7,330 | 1,638 | 5,692 | 0 |
| Dec 25 07:51 | 4,932 | 1,860 | 3,072 | 0 |
| Dec 26 11:13 | 2,210 | 379 | 1,831 | 0 |

## What this does and does not establish

- It establishes the exact mechanical reason all 26,212 snapshots abstained.
- It does not establish that the gate is too strict or that any abstained launch was profitable.
- It does not justify lowering the utility threshold, reducing the uncertainty penalty, or relabelling unresolved paths.
- The 26,212 rows are not independent trades; each launch contributes multiple snapshots.
- The label ledger is tied to the current first-external-buy entry and fixed TP/SL diagnostic. It must not be reused as if calibrated for a new entry family or dynamic exit policy.

## Next experiment

Do not change the existing policy. Build a separate, matched experiment matrix on the same eligible launches and exact reserve chains:

1. Market/curve-only entry features.
2. Buy/sell flow-only entry features.
3. Participant/wallet-only features.
4. Creator-only features.
5. Execution/liquidity-only features.
6. Combined features.

For each entry family, replay the same fixed baseline and the existing dynamic exit families at the same event-fee and slippage settings. Record candidate counts, exact-chain fill coverage, unresolved outcomes, gross/net return, fees, size-specific impact and portfolio exposure. Use chronological session splits; keep Session 6 untouched.

The existing walk-forward remains unchanged. This audit is diagnostic, not a strategy promotion.
