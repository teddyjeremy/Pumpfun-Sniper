# Frozen first-10s holdout replay — 2026-12-22

## Run and artifacts

- Holdout collection run: [51107721959](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51107721959)
- Frozen replay run: [51112958486](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51112958486)
- Replay artifact: `pumpfun-holdout-replay-51107721959-1`
- Baseline replay run: 51106776663
- Research only; no transactions were sent.

## Collection / reconstruction audit

The collection covered a 15-minute session. It saw 629 launch records; 259 Mayhem launches were excluded, 2 completion-tail launches were excluded, leaving 368 normal-mode launches.

The replay audit reconstructed 2,955 transaction records and matched 848 successful transactions to launch windows: 597 buys and 251 sells. There were no malformed transactions, failed matched transactions, missing slots, or missing receipt times.

The compact collector feed contained 1,981 trade events. Reconstruction merged 984 and deduplicated 991; 6 were unmatched to a mint. 322 windows contained events and 46 were empty.

Price profile:
- 238/368 launches (64.7%) had at least one decoded trade price.
- 169 had at least two decoded trade prices.
- 73 had a provisional post-2s buy entry.
- 1,739 decoded trade events with reserves and trader/creator identity.
- Only 91/238 coins with events were fully linked into a reserve-continuity chain.
- Only 650/1,739 events (37.38%) were in each coin's longest chain; 147 coins had gaps.

Important timing limitation: Helius Parsed Streams notifications are confirmed-only, with null blockTime and no transaction index. Event order is provisional local receipt-time ordering, not exact chain execution ordering. Do not interpret the replay as a precise sub-second execution simulation.

## Frozen Strict Early Impulse v0.3 — holdout result

The frozen screen produced:
- Baseline: 9 screen passes, 8 entry-eligible; at 0ms delay, n=8, mean net +15.31%, median +16.11%, 6 TP / 2 SL, 75% positive.
- Untouched holdout: **0 screen passes, 0 entry-eligible**.

The strategy therefore did not transfer to this holdout. The baseline's 8 trades are a small in-sample sample; they do not establish a reliable edge.

The frozen screen requires, within the first 500ms: at least 5 distinct buy signatures, at least 4 external buyer wallets, zero external sells, at least 8 SOL external buy volume, largest buyer at least 4 SOL and at least 40% of external buy volume, and creator buy volume no more than 1 SOL.

Diagnostic near-misses (not a retuned strategy):
- One holdout mint met 6/7 conditions, missing only the 5-signature requirement: 4 signatures, 4 wallets, zero sells, 17.09 SOL external buys, largest wallet 16.95 SOL, creator buys 0. This is a single near-miss, not evidence to lower the threshold.
- Other near-misses failed concentration, signature count, wallet count, or sell/creator conditions.

## Other replay diagnostics (not a recommended strategy)

### All external-buy signal replay

These are repeated signal-level attempts, not unique independent coins or a portfolio simulation.

| Entry delay | n | Mean net | Median net | Positive | TP | SL | Time exit |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0ms | 605 | +0.94% | -2.89% | 39.7% | 205 | 264 | 136 |
| 100ms | 593 | -1.17% | -4.69% | 34.9% | 175 | 288 | 130 |
| 250ms | 577 | -2.06% | -5.76% | 33.3% | 171 | 289 | 117 |
| 500ms | 556 | -1.87% | -5.20% | 35.8% | 176 | 274 | 106 |

This broad entry rule is not profitable in the tested replay assumptions. Results deteriorate as delay increases; it is not a usable edge.

### First atomic batch per mint

| Entry delay | n | Mean net | Median net | Positive | TP | SL | Time exit |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0ms | 13 | +15.03% | +15.52% | 76.9% | 10 | 3 | 0 |
| 100ms | 13 | -5.14% | -7.51% | 23.1% | 3 | 9 | 1 |
| 250ms | 13 | -5.05% | -7.51% | 23.1% | 3 | 9 | 1 |
| 500ms | 13 | -5.97% | -7.51% | 23.1% | 3 | 10 | 0 |
| 1000ms | 13 | -4.65% | -8.32% | 23.1% | 3 | 10 | 0 |

This is a very small, exploratory sample. The 0ms result is especially sensitive to near-immediate entry and is not evidence of a deployable edge. The sharp deterioration after 100ms is a timing-risk signal worth investigating, not a validated strategy.

## Price movement profile comparison

| Metric | Baseline | Holdout |
|---|---:|---:|
| Launches | 1,242 | 368 |
| Launches with decoded prices | 1,061 (85.4%) | 238 (64.7%) |
| Launches with 2+ prices | 943 | 169 |
| Fully linked coins | 1,042/1,061 | 91/238 |
| Events in longest chains | 99.37% | 37.38% |
| Median first-to-last trade change | +0.48% | +12.39% |

The holdout's apparently stronger first-to-last price movement must not be treated as a bullish finding: its reserve-chain continuity is dramatically worse, so disconnected event chains can distort first/last comparisons.

## Replay assumptions and limitations

- $1 stake; SOL price fixed at $58.
- Network fee assumption: 65,000 lamports per transaction.
- Curve-quote model uses decoded reserves and fee fields; +8% TP / -5% SL; otherwise last unambiguous state before 10s.
- No rent/ATA creation costs or dynamic priority-fee bidding.
- No live fills, signing, or actual sellability checks.
- Receipt-time ordering is provisional; not exact chain execution time.
- The replay output is not a portfolio simulation and does not prove executable PnL.

## Conclusion / next research

1. Do not call Strict Early Impulse v0.3 a winning strategy: it generated zero holdout passes.
2. Do not loosen its thresholds using this holdout and then report the same data as validation. Any new threshold must be developed on a training set and tested on a fresh untouched session.
3. Fix/quantify event-order reconstruction and coverage before trusting first-to-last or sub-second strategy results. The 37.38% longest-chain coverage is a major blocker.
4. Audit the 46 empty windows and the 130 launches without decoded prices; distinguish truly quiet launches from missing or uncollected transactions.
5. Treat the 13-mint atomic-batch result as a hypothesis only; independently test whether multi-wallet same-signature events represent distinct buyer actions and whether a realistic latency/quote model can capture the apparent 0ms edge.
6. Keep the project in research/simulation mode; no live trading.
