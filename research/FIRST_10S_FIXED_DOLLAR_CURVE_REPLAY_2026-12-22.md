# Fixed-$1 First-10s Bonding-Curve Replay — 2026-12-22

## Purpose

Replace spot-price return proxies with a small-stake quote replay using Pump bonding-curve reserves, event-specific protocol/creator fees, and a network-fee scenario. Mayhem-mode coins are excluded. All analysis is limited to each mint's first 10 seconds. No live transactions are sent.

## Quote model and validation

The official Pump public IDL documents \`buyExactSolIn\` as:

1. \`net_sol = floor(spendable_sol * 10,000 / (10,000 + protocol_fee_bps + creator_fee_bps))\`.
2. Protocol and creator fees are separately rounded up from \`net_sol\`.
3. \`tokens_out = floor((net_sol - 1 lamport) * virtual_token_reserves / (virtual_sol_reserves + net_sol - 1 lamport))\`.

For a sell of a fixed token amount, the curve's gross SOL output is reconstructed as:

\`gross_sol = floor(tokens * virtual_sol_reserves / (virtual_token_reserves + tokens))\`.

Protocol and creator fees are separately rounded up and deducted from gross proceeds. \`buyback_fee\` is a portion of protocol fees, not an additional fee. Source: [Pump public IDL](https://github.com/pump-fun/pump-public-docs/blob/main/idl/pump.ts).

The reserve/event reconstruction checks passed:
- Dec 21: 7,065 first-10s TradeEvents; all 7,065 virtual-SOL and virtual-token reserve deltas matched recorded trade amounts.
- Dec 22: 1,436 first-10s TradeEvents; all 1,436 reserve deltas matched.
- Exact \`buyExactSolIn\` quote formula: 441/441 Dec 21 events and 158/158 Dec 22 raw-transaction-matched events matched recorded token output exactly.
- Sell quote formula: 2,637/2,637 Dec 21 events and 495/495 Dec 22 events matched recorded gross SOL output exactly.

This validates the quote arithmetic against these observed event records. It does not validate hypothetical transaction landing, mempool ordering, or actual wallet execution.

## Replay assumptions

- Fixed stake: $1.00, translated at an approximate $58/SOL reference into 17,241,379 lamports. The SOL/USD conversion is only a sizing approximation; the curve calculations themselves are in lamports and token base units.
- Hypothetical entry: Pump \`buyExactSolIn\` quote at the pre-trade reserves of the first eligible observed state after the signal.
- Fees: actual protocol and creator fee basis points from the selected entry and exit events.
- Network fee: 65,000 lamports per transaction (entry and exit), the observed Dec 22 median for matched single-external-user transactions. This is a scenario, not a promise of future fees and not measured for Dec 21 bot transactions.
- Exit: +8% take-profit or -5% stop-loss based on the hypothetical position's sell quote after curve fees; otherwise the final unambiguous observed state before 10 seconds.
- Timing: all cross-transaction ordering uses local confirmed-notification receipt timestamps. Entry must be at a strictly later timestamp than the signal. Same-timestamp records from multiple signatures are excluded as ambiguous. Intra-transaction instruction order is used.
- Repeated entries can occur on the same mint in the broad baseline; these are independent diagnostic trials, not a portfolio backtest.

## Atomic multi-wallet batch replay

Signal definition: the first transaction within 500ms of launch containing at least two distinct external buyers for the same mint, with all included trade instructions being buys. One signal per mint. Entry is the first unambiguous later observed state after the configured additional delay. The replay uses a single $1 hypothetical buy.

| Additional delay | Dec 21 n | Dec 21 mean | Dec 21 median | Dec 21 positive | Dec 22 n | Dec 22 mean | Dec 22 median | Dec 22 positive |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Next strictly later state | 15 | +13.38% | +10.06% | 80.0% | 13 | +8.84% | -2.20% | 38.5% |
| 100ms | 15 | -2.94% | -7.06% | 33.3% | 13 | -7.62% | -8.19% | 0.0% |
| 250ms | 15 | -4.76% | -8.92% | 26.7% | 13 | -7.64% | -8.19% | 0.0% |
| 500ms | 15 | -4.14% | -7.59% | 26.7% | 13 | -6.43% | -6.68% | 7.7% |
| 1,000ms | 15 | -6.43% | -10.19% | 26.7% | 9 | -0.34% | -3.24% | 22.2% |

Dec 22 had 14 atomic-batch mints; 13 had an eligible later entry at the next-state/100–500ms settings. At 1,000ms, only nine had a later entry and exit mark inside the window.

The apparent next-state returns are not a usable zero-latency result: even 100ms additional delay made both sessions negative, with no positive Dec 22 trades. Dec 22's next-state mean is also skewed by a few large winners: its median was negative and fewer than 40% of trades were positive.

### Network-fee sensitivity

The following compares the same atomic signals at the next-state and +100ms entries. Each scenario deducts the stated network fee on both entry and exit:

| Fee per transaction | Dec 21 next-state mean | Dec 22 next-state mean | Dec 21 +100ms mean | Dec 22 +100ms mean |
|---:|---:|---:|---:|---:|
| 5,000 lamports | +14.08% | +9.54% | -2.24% | -6.93% |
| 65,000 lamports | +13.38% | +8.84% | -2.94% | -7.62% |
| 915,000 lamports | +3.52% | -1.02% | -12.80% | -17.48% |

915,000 lamports is the observed Dec 22 median for the small matched multi-user transaction subset; it is a stress scenario, not the assumed fee for a normal single-user bot transaction.

## Broad external-buy baseline

Every unambiguous external buy was treated as a signal, then entered at the next eligible observed state. This is deliberately not a proposed strategy; it checks whether indiscriminate buying can survive realistic curve quotes.

| Additional delay | Dec 21 n | Dec 21 mean | Dec 21 median | Dec 21 positive | Dec 22 n | Dec 22 mean | Dec 22 median | Dec 22 positive |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Next strictly later state | 2,594 | -3.21% | -6.54% | 27.7% | 476 | -3.93% | -6.74% | 23.3% |
| 100ms | 2,554 | -4.32% | -6.81% | 24.1% | 464 | -5.22% | -6.94% | 19.2% |

This confirms that entry selection matters; the general stream of external buys is not an edge.

## Decision

- **No strategy is promoted.** Atomic batches remain a wallet-intelligence / market-state alert only, not an entry or copy-trading instruction.
- The batch signal's apparent advantage is highly latency-sensitive and does not survive a 100ms additional delay in either session.
- The broad external-buy baseline is negative in both sessions.
- Do not retune thresholds to fit these two datasets. Preserve the atomic-batch module as a research feature and test only on a new untouched session with better chain ordering and realistic execution/priority-fee capture.

## Limitations

- Confirmed-notification receipt time is not exact execution time; transaction index is unavailable across signatures.
- Same-timestamp cross-signature states are omitted, reducing sample size but avoiding invented order.
- The replay uses observed post-trade states as possible exit checkpoints; actual transaction landing and sellability are not guaranteed.
- The $58/SOL conversion is approximate and only affects the translation of the $1 stake.
- No account-creation rent, token-account rent, failed transactions, dynamic priority-fee bidding, wallet-specific fee payer attribution, or platform fee is included.
- This is a per-trade research replay, not a bankroll, concurrency, or portfolio simulation.


## Observed signal-to-entry receipt gaps

The delay setting is a minimum wait, not a guaranteed fill exactly at that delay. The replay enters at the first unambiguous observed trade state at or after the threshold. Actual signal-to-entry receipt gaps were:

| Configured additional delay | Dec 21 median gap | Dec 21 p90 | Dec 22 median gap | Dec 22 p90 |
|---:|---:|---:|---:|---:|
| Next strictly later state | 2ms | 30ms | 11ms | 684ms |
| 100ms | 392ms | 1,195ms | 655ms | 993ms |
| 250ms | 658ms | 2,383ms | 665ms | 993ms |
| 500ms | 799ms | 2,383ms | 684ms | 993ms |
| 1,000ms | 1,195ms | 2,383ms | 1,618ms | 4,258ms |

These are receipt-time gaps between observed chain notifications, not measured bot execution latency. They show why a nominal 100ms delay often becomes a much later observed entry in this sparse event tape. The next-state case is still not a guaranteed 1–11ms executable fill.


## Frozen Strict Early Impulse v0.3 — fixed-$1 replay

The existing v0.3 screen was applied without changing its thresholds: in the first 500ms, at least five successful external buy transactions, at least four external buyers, zero external sells, at least 8 SOL external buy volume, largest buyer at least 4 SOL and at least 40% of external volume, and creator buys no more than 1 SOL. Entry trigger is the first external buy at or after 500ms; the hypothetical $1 buy is placed at the first unambiguous later state. This adds one causal event after the trigger rather than pretending to fill on the trigger transaction.

| Additional delay after trigger | Dec 21 n | Mean net | Median net | Positive | TP / SL | Median trigger-to-entry gap |
|---:|---:|---:|---:|---:|---:|---:|
| Next strictly later state | 8 | +15.31% | +16.11% | 75.0% | 6 / 2 | 203ms |
| 100ms | 8 | +18.21% | +15.73% | 87.5% | 7 / 1 | 228ms |
| 250ms | 8 | +1.82% | +12.82% | 62.5% | 5 / 3 | 420ms |
| 500ms | 8 | -12.14% | +3.59% | 50.0% | 4 / 4 | 669ms |

Dec 22 remained 0 screen passes / 0 entries. The Dec 21 sample is only eight in-sample entries. At 250ms and 500ms, a small number of delayed entries suffered severe stop overshoots (worst outcomes about -58% and -64%): the replay can only sell at the next observed reserve state after a threshold has been crossed, not at the theoretical -5% trigger. This is an important execution-risk warning, not a prediction that every stop will gap by that amount.

**Decision:** the fixed-$1 curve replay does not rescue v0.3 as a validated strategy. It is still an unreplicated in-sample result with a failed independent holdout and strong sensitivity to the timing of the next executable state. Keep it unapproved; do not tune it on these sessions.
