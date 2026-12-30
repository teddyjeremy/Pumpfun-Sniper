# Run16 Combined Entry-Family Replay — 2026-12-30

Status: completed historical replay; research only. This is not an executable-fill or out-of-sample validation.

## What was actually replayed

Input: artifact `run16-prior-intelligence-replay-52718638025` (artifact ID `18227716841`), containing 95,880 point-in-time decision rows, 95,880 chain states, 802 unique mints and 891 linear reserve components.

Every mint was restricted to its earliest observed linear component. Candidate entries were deduplicated to one per mint. Exit was the first later exact five-event window with external net SOL flow <=0 and at least two external sells. No forced close was assigned when no qualifying exit existed.

The replay includes per-record entry and exit fee_bps and deducts 65,000 lamports network fee per side. Outcomes are constant-product reserve-quote proxies, not actual bonding-curve SDK quotes or signed fills.

## Results

| Entry family | Candidates | Resolved | W | L | W/L | Mean net | Median net | >=50% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Strict pressure >10% | 47 | 45 | 34 | 11 | **3.09:1** | +53.70% | +33.17% | 18 |
| Broad pressure >8% | 74 | 69 | 51 | 18 | 2.83:1 | +42.27% | +13.59% | 22 |
| Pullback/reclaim | 272 | 261 | 83 | 178 | 0.47:1 | +0.35% | -3.26% | 8 |
| Naive deduplicated union | 293 | 280 | 120 | 160 | 0.75:1 | +11.14% | -1.92% | 28 |

The pullback/reclaim route used only prior reserve states: a local peak and trough in the preceding 5–6 states, a 2–20% retracement, >=2% reclaim from the trough, current price above the immediately previous state, and positive current external net SOL flow. First signal per mint. This transparent definition is a challenger, not the original broad scan definition.

Overlap: 35 mints triggered both strict pressure and pullback; 237 pullback mints were not strict-pressure mints. The naive union therefore adds many weak pullback entries and materially damages the result. **Pullback/reclaim is disabled in the current candidate.** The evidence does not support merging every setup family into one OR rule.

## Strict-pressure execution stress

Additional flat haircuts are applied to each resolved trade's net return after the recorded fee pair and 65,000-lamport per-side network fee. They are stress scenarios, not measured slippage.

| Extra haircut | W | L | W/L | Mean net | Median net | >=50% |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 34 | 11 | 3.09:1 | +53.70% | +33.17% | 18 |
| 1% | 33 | 12 | 2.75:1 | +52.70% | +32.17% | 18 |
| 3% | 33 | 12 | 2.75:1 | +50.70% | +30.17% | 18 |
| 5% | 33 | 12 | 2.75:1 | +48.70% | +28.17% | 18 |
| 7.5% | 30 | 15 | 2.00:1 | +46.20% | +25.67% | 17 |
| 10% | 28 | 17 | 1.65:1 | +43.70% | +23.17% | 17 |

## Decision

The only Run16 entry family meeting the 3:1 count target is strict pressure >10%, with the five-event / two-sell flow-exhaustion exit. It is the current lead candidate. The broad >8% route misses the target even before extra haircut; pullback/reclaim and the naive union are rejected.

This is still an in-sample result. The 3.09:1 strict result falls to 2.75:1 with only a 1% additional flat haircut. Therefore it has **not** established a robust 3:1 executable strategy.

## What remains unproven

- Actual size-specific Pump.fun bonding-curve buy/sell quotes and curve impact.
- Transaction inclusion delay, adverse movement during delay, priority fees, failed transactions, and no-fill/gap-through behavior.
- The requested market-cap, age, security/sellability, portfolio concurrency and creator-distribution gates were not fully reconstructed in this replay.
- No untouched cohort has yet validated the frozen >10% threshold.
- No stop is assumed filled at its trigger; this replay does not establish stop execution.

## Reproduction

```bash
python analysis/run16_combined_family_replay.py \
  --decisions decision_examples.jsonl \
  --states chain_states.jsonl \
  --out combined_family_replay.json
```

The script emits route-separated ledgers, a deduplicated union, overlap counts, and flat-haircut stress summaries. Use the exact archived artifact above for reproducing these numbers.
