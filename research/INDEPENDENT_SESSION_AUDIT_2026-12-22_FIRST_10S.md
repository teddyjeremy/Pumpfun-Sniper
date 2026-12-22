# Independent Session Audit — 2026-12-22 First 10 Seconds

## Executive result

This is the first independent-session check of the frozen Strict Early Impulse v0.3 screen. It did **not** reproduce yesterday's promising result:

- 854 launches detected.
- 528 Mayhem launches excluded.
- 323 explicitly normal-mode launches; 3 launches had unknown mode and were excluded.
- 1,436 successful normal-mode compact TradeEvents retained.
- 245 of the 323 normal launches had at least one compact TradeEvent; 78 had none in the retained tape.
- Strict Early Impulse v0.3: **0 / 323 passed**. There were therefore no strict entries to simulate.

Do not relax the thresholds based on this one session and call the revised version a winner. Record this as a failed independent replication of the previous in-sample candidate.

## Collection integrity and limits

Session: `2026-12-22T09-41-15-315Z`

- 30-minute collection plus 10-second tail completed normally.
- 35,025 Parsed Streams deliveries; estimated 35,025 credits.
- 100,000 event cap was not reached.
- 35,025 unique signatures; zero duplicate notifications.
- 7 WebSocket connections, 6 reconnects, no subscription errors.
- 35,025 successful transactions and zero failed transactions.
- 528 Mayhem launches and 23,158 Mayhem TradeEvents excluded.
- 3 launch records had unknown Mayhem mode and were excluded from the normal cohort.

The collector's 2-second shortlist evaluated 178 launches, passing 7 and rejecting 171. This is a separate early collection filter (v0.2), not the frozen v0.3 strategy.

### Timing and coverage caveats

All `elapsed_ms` values use local confirmed-notification receipt time. They are not exact chain execution times. `transaction_index` is null, so same-slot transaction order cannot be recovered from this dataset. Six reconnects occurred. Each disconnect-to-next-subscription-ack interval was 1.194–1.471 seconds, totaling about 7.98 seconds across the session. This is a small but real observation gap; no automatic RPC gap recovery was run because this was the credit-budgeted profile.

The compact tape has events for 245 normal launches, while 78 normal launch records have no compact TradeEvent row. Treat these as no retained event coverage, not as proof that the coin had no on-chain activity. Three additional TradeEvent mint keys do not map into the explicitly normal launch cohort.

Reserve-ratio marks are not executable bonding-curve fills. This audit does not include actual $1 swap simulation, slippage, priority fees, transaction latency, failed entry/exit transactions, or sellability.

## Frozen Strict Early Impulse v0.3 test

The screen is applied in the first 500ms after launch, excluding creator trades:

1. At least 5 successful external buy transactions.
2. At least 4 distinct external buyers.
3. Zero external sells.
4. At least 8 SOL external buy volume.
5. Largest external buyer at least 4 SOL and at least 40% of external buy volume.
6. Creator buy volume no more than 1 SOL.

Result: **0 passes from 323 normal-mode launches.**

Individual condition counts (conditions are not mutually exclusive):

| Condition | Launches meeting condition |
|---|---:|
| At least 5 external buys | 10 / 323 |
| At least 4 external buyers | 17 / 323 |
| Zero external sells | 320 / 323 |
| External buy volume at least 8 SOL | 3 / 323 |
| Largest external buyer at least 4 SOL | 2 / 323 |
| Largest buyer at least 40% of volume | 59 / 323 |
| Creator buy no more than 1 SOL | 208 / 323 |

The strongest early external-volume examples show why the conjunction failed:

- `78uJReTMLsY41kmn3iAsdQHy8An7WnvqWtZLjyMppump`: 14.657 SOL external volume, but only 2 buyers; largest 7.983 SOL (54%), creator buy 3.000 SOL.
- `3L7ZtX3oYYDHH91PxYPYmVoGNDvuj6xQxRevjfBTpump`: 11.736 SOL, 4 buyers, largest 2.934 SOL (25%), creator buy 2.963 SOL.
- `9VZwKdZLmS93EuTwjTmTe6WKUyonnW4RwFuxrPENpump`: 8.877 SOL, 6 buyers, largest 1.791 SOL (20%), creator buy 0.316 SOL.

This is not evidence that any one threshold is wrong by itself. It shows that this session's early flow did not exhibit the particular combination of broad participation, concentrated lead buyer, sufficient external volume, and low creator buying that v0.3 requires.

## Collector v0.2 shortlist replay

The seven launches passing the collector's 2-second screen were replayed separately. Entry proxy: first external buy at or after 2 seconds. Exit proxy: first observed reserve-ratio mark crossing +15% or -8%, otherwise last mark in the retained first-10s tape. A simplified 2.5 percentage-point round-trip cost was deducted.

| Mint (shortened) | 2s buys / buyers | 2s sells | Entry | Exit | Net proxy |
|---|---:|---:|---:|---|---:|
| `99BbXehk…` | 8 / 8 | 0 | 2.450s | Time | -2.38% |
| `BaNf4sX8…` | 5 / 5 | 0 | 2.326s | Time | -8.96% |
| `Efz3iXRS…` | 5 / 5 | 1 | 3.699s | +15% target crossed | +16.99% |
| `AUphgTj1…` | 9 / 12 | 0 | No external buy after 2s | No entry | — |
| `6K7smR7H…` | 6 / 6 | 0 | 7.988s | Time, no later mark | -2.50% |
| `Vj1zQu7D…` | 6 / 6 | 0 | No external buy after 2s | No entry | — |
| `PiTChwxM…` | 5 / 5 | 0 | 3.128s | Time | -8.17% |

Only 5 of 7 had a post-2s external-buy entry proxy. Of those 5, 1 was positive after the simplified cost proxy; mean was -1.01%, median -2.50%, positive rate 20%, and fixed-$1 proxy sum was approximately -$0.050. This is a tiny, provisional sample—not a robust performance estimate.

The single +16.99% proxy winner had one external sell in the first 2 seconds, so it would fail a strict zero-sell variant. Conversely, several no-sell passes lost. “No early sells” alone did not protect these entries.

## Decision

- **Strict Early Impulse v0.3:** not independently replicated; keep frozen as a hypothesis, not a live/approved strategy.
- **Collector v0.2 2-second activity shortlist:** weak result in this session; do not promote.
- **No-sell-only interpretation:** rejected as a sufficient filter.
- **Threshold tuning:** do not tune against these seven outcomes. That would turn this holdout into training data.

## Next research steps

1. Audit the six reconnect intervals and quantify any launch-window coverage loss before treating this session as complete.
2. Examine the seven v0.2 passes and the three high-volume first-500ms examples at transaction level, particularly creator-vs-external flow and reserve changes.
3. Compare the same frozen screens on another independent session before changing any thresholds.
4. Only after replication, build a fixed-$1 bonding-curve execution model with realistic entry/exit impact, fees, priority fees, latency, and failed-transaction/sellability handling.

No live transactions or signing were performed.


## Transaction-level inspection of the seven v0.2 passes

The compact tape reveals why buyer count alone was misleading. Creator activity is material and must be reported separately from external flow:

| Mint | Creator buys in first 2s | Creator sells in first 2s | External buys in first 2s | What happened next |
|---|---:|---:|---:|---|
| `99BbXehk…` | 12.346 SOL | 0 | 2.100 SOL | After the 2s screen, only two tiny external buys were observed; price barely moved. |
| `BaNf4sX8…` | 1.086 SOL | 0 | 2.008 SOL | Entry at 2.326s; the same wallet later sold 0.679 SOL at 8.434s; net proxy -8.96%. |
| `Efz3iXRS…` | 3.951 SOL | 1.473 SOL | 0.973 SOL | Creator continued selling (about 6.395 SOL total in the first 10s); later external buying burst around 3.7–5.4s drove the only +15% target exit. Net proxy +16.99%. |
| `AUphgTj1…` | 0.247 SOL | 0 | 7.390 SOL | A fast multi-wallet buy burst, but no external buy after 2s; later sells appeared. No entry. |
| `6K7smR7H…` | 2.963 SOL | 0 | 4.244 SOL | External sells began around 3.27s; only a small buy at 7.988s remained as a possible entry, with no later mark. |
| `Vj1zQu7D…` | 1.916 SOL | 0 | 0.614 SOL | No external buy after 2s; two external sells appeared around 4.25–4.46s. No entry. |
| `PiTChwxM…` | 0.988 SOL | 0 | 2.765 SOL | Entry at 3.128s; a 0.961 SOL external sell appeared at 6.4s; net proxy -8.17%. |

Two important observations:

1. The v0.2 screen's external-buyer breadth did not describe total flow pressure. One pass (`99BbXehk…`) had a 12.346 SOL creator buy versus 2.100 SOL external buys. Another (`Efz3iXRS…`) had creator selling during the early window. Creator buys and sells need their own features; they must not be silently merged into external-wallet counts.
2. A large early external-buy burst was not enough. `AUphgTj1…` accumulated 7.390 SOL of external buys in the first 2 seconds across many wallets, yet there was no post-2s external-buy entry. The early burst did not provide a usable continuation entry under this rule.

Repeated wallets across these seven shortlisted launches:

- `nya666pQkP3PzWxi7JngU3rRMHuc7zbLK8c8wxQ4qpT` bought `AUphgTj1…` and `PiTChwxM…`, then sold in the latter.
- `6fAV85kfyqXexp7uJVqByxDehU61WGVq8YD3CSWrYwQ8` bought and sold `AUphgTj1…` and `Vj1zQu7D…`.
- `E2x1ewwXUwxABtFcssgxQLY6PrcRQuhLJRWPCR3WyeJb` bought `BaNf4sX8…` and `PiTChwxM…`.

This is repeated participation in a tiny shortlist, not evidence of common ownership or a coordinated cluster. No funding relationship is inferred.

Research implication: add creator buy/sell flow and post-screen external follow-through as separate diagnostic dimensions in future holdouts. Do not introduce a creator-sell veto or tune thresholds from these seven examples; the sole profitable proxy also had substantial creator selling before the later buying wave.
