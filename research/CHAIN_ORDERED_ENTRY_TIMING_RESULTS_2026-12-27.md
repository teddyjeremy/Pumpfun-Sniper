# Reserve-chain-ordered entry-timing replay results — 2026-12-27

Workflow: [52124509443](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52124509443)  
Artifact: [17981852394](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52124509443/artifacts/17981852394)  
Implementation: [matched_entry_timing_chain_order_replay.py](../analysis/matched_entry_timing_chain_order_replay.py)  
Protocol: [CHAIN_ORDERED_ENTRY_TIMING_PROTOCOL_2026-12-27.md](CHAIN_ORDERED_ENTRY_TIMING_PROTOCOL_2026-12-27.md)

## Decision

**The reserve-chain-ordered comparison does not reveal a profitable or stable entry-timing rule. Do not promote any trigger.**

The workflow completed successfully on the same five archived sessions. It did not make RPC/Helius calls, access Session 6, or execute transactions.

The main correction is methodological: same-slot candidate transactions are ordered by reserve-chain position inside a linear component, multiple same-mint TradeEvents from one signature count as one trigger transaction, and the hypothetical entry is quoted only after the final same-mint TradeEvent in that transaction. If a candidate cannot be placed in a linear component, or same-slot candidates are in disconnected components, the replay abstains rather than guessing.

The 2s and 10s eligibility windows still use local notification receipt time. This is more careful ordering within the provisional observation window, not full chain-time reconstruction.

## Full-cohort accounting

All variants use the same 1,318 candidate mint rows, $1 stake at $58/SOL, event-specific protocol + creator fee bps, 100 bps adverse slippage per side, fixed 65,000-lamport network fee per side, and +8% / -5% net TP/SL. The fixed network fee remains a proxy because archived raw transaction metadata joins only 33.33% of TradeEvent signatures.

| Trigger | Candidate rows | No entry | Unorderable abstentions | Entry attempts | Resolved | Entered unresolved | TP | SL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First external-buy transaction / wait 2 | 1,318 | 939 | 51 | 379 | 117 | 262 | 16 | 101 |
| Second external-buy transaction / wait 2 | 1,318 | 1,070 | 51 | 248 | 92 | 156 | 10 | 82 |
| Third external-buy transaction / wait 2 | 1,318 | 1,119 | 51 | 199 | 84 | 115 | 7 | 77 |
| First external-buy transaction / wait 4 | 1,318 | 940 | 49 | 378 | 115 | 263 | 14 | 101 |
| First external-buy transaction / wait 6 | 1,318 | 946 | 47 | 372 | 108 | 264 | 11 | 97 |

Unorderable abstentions are included in no-entry and separately identified. Unresolved positions are not assigned invented returns.

Pooled resolved-only means (descriptive only, not whole-cohort expectancy):
- First / wait 2: -6.16% (117 resolved; median -5.29%)
- Second / wait 2: -6.70% (92 resolved; median -5.48%)
- Third / wait 2: -6.83% (84 resolved; median -5.97%)
- First / wait 4: -6.52% (115 resolved; median -5.32%)
- First / wait 6: -7.26% (108 resolved; median -5.39%)

All 25 session/variant resolved-only means were negative. The entered-unresolved fraction remained material, between 57.8% and 71.0% of entry attempts. None of these resolved-only averages is a whole-cohort expectancy estimate.

## Session-level resolved-only mean net return

| Archived session | First / wait 2 | Second / wait 2 | Third / wait 2 | First / wait 4 | First / wait 6 |
|---|---:|---:|---:|---:|---:|
| S1 — Dec 22 14:35 | -9.62% | -7.80% | -9.22% | -9.86% | -9.61% |
| S2 — Dec 22 16:19 | -7.17% | -5.18% | -6.56% | -7.44% | -7.44% |
| S3 — Dec 22 17:19 | -12.03% | -16.83% | -15.10% | -12.10% | -12.18% |
| S4 — Dec 25 07:51 | -6.84% | -5.52% | -6.46% | -6.70% | -6.71% |
| S5 — Dec 26 11:13 | -2.41% | -4.07% | -4.76% | -3.37% | -5.24% |

No session/variant mean was positive. Positive TP outcomes remained concentrated in S5. The earlier sessions were predominantly stop-loss outcomes.

## Paired resolved-mint comparison against chain-order baseline

Differences are alternative minus first-buy/wait-2 baseline, restricted to mints resolved under both variants. These small selected subsets are descriptive.

| Variant | Paired resolved mints | Session-level paired mean difference |
|---|---:|---|
| Second / wait 2 | 68 | S1 +6.45% (n=4); S3 -1.49% (n=7); S4 +1.00% (n=7); S5 -1.98% (n=50); no pairs in S2 |
| Third / wait 2 | 62 | S1 -2.51% (n=6); S3 -1.99% (n=4); S4 -0.71% (n=6); S5 -2.67% (n=46); no pairs in S2 |
| First / wait 4 | 112 | S1 -0.09% (n=7); S2 0.00% (n=8); S3 0.00% (n=23); S4 0.00% (n=21); S5 -0.96% (n=53) |
| First / wait 6 | 104 | S1 +0.19% (n=7); S2 0.00% (n=8); S3 -0.36% (n=20); S4 +0.00% (n=16); S5 -2.84% (n=53) |

The second-buy paired result is mixed and negative in S5, the largest paired sample. The third-buy result is negative in every session with paired observations. Wait-4 and wait-6 are mostly the same trigger as baseline and do not show lift.

## What changed versus receipt-time trigger selection?

Comparing selected trigger signatures with the earlier receipt-time experiment:
- Baseline: 379 orderable mints selected the same trigger signature; 51 earlier candidates now abstained because they could not be placed in a linear reserve component.
- Second-buy: 246 same signatures, 2 different signatures, 51 abstentions.
- Third-buy: 196 same signatures, 3 different signatures, 49 abstentions.
- Wait-4: 378 same signatures, no different signatures, 49 abstentions.
- Wait-6: 372 same signatures, no different signatures, 47 abstentions.

This shows that receipt ordering and reserve-chain ordering agreed for nearly all selected triggers that could be ordered. The main change is more honest abstention for unorderable candidates and counting multiple TradeEvents from one signature as a single transaction. It does not create a better entry signal.

## Limitations

1. Receipt elapsed time still defines the provisional 2s/10s windows and screen slot. It is not chain execution time.
2. Reserve-chain order is available only within connected linear components. Isolated and disconnected events remain unordered and can cause abstentions.
3. The historical data has no transaction_index or blockTime. The reserve graph's continuity order is not a transaction_index field.
4. The fixed 65,000-lamport network fee remains a proxy. Actual raw transaction fees join to only 33.33% of unique TradeEvent signatures in the archived tapes. The new collector metadata fields are for future collections and do not backfill history.
5. Constant-product reserve quotes are not SDK quotes or signed transaction simulations. Priority-fee variability, inclusion latency, account creation/rent, failed execution and sellability are not modeled.
6. This is per-mint research. The three-position capacity cap, capital contention, simultaneous launches, correlated exposure and portfolio drawdown are not applied.
7. Sessions 1–5 are exploratory and not an independent holdout. Session 6 remains sealed.

## Next decision

Do not tune waits, ordinal triggers, TP/SL or filters on sessions 1–5. The next meaningful improvement is a fee-aware, portfolio-capacity replay using complete per-signature transaction metadata on a future collection, while preserving a frozen independent Session 6 protocol. Live signing and real-money execution remain disabled.
