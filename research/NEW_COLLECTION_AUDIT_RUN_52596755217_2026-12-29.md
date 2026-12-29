# New Parsed Collection Audit — Run 52596755217

**Date:** 2026-12-29  
**Workflow:** [Collect Pump.fun data run #14](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52596755217)  
**Artifact:** [pumpfun-raw-52596755217-1](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52596755217/artifacts/18179381228)  
**Collector commit:** `d8756cbd53b0a4aff11a5df8df914b262525580e`  
**Purpose:** Validate existing research hypotheses; this is not a strategy promotion or profitability claim.

## 1. Collection inventory

| Measure | Observed |
|---|---:|
| Planned collection window | 30 minutes |
| Actual stream elapsed | 1,810 seconds, including 10-second completion tail |
| Launches detected | 1,759 |
| Mayhem launches excluded | 773 |
| Non-Mayhem launches | 986 |
| Launch-filter decisions emitted | 827 |
| Passed decisions | 61 |
| Rejected decisions | 766 |
| Non-Mayhem launches without a decision | 159 |
| Mints with retained TradeEvents | 860 |
| TradeEvent rows | 67,136 |
| Unique TradeEvent signatures | 64,803 |
| Raw transaction records | 12,319 |
| Trade signatures joined to raw records | 12,016 / 64,803 (18.54%) |
| WebSocket connections / reconnects | 7 / 6 |
| Subscription errors | 0 |
| Helius notifications | 169,284 |

The 159 non-Mayhem launches without a decision comprise 99 launches with no retained TradeEvent and 60 with TradeEvents. All 60 latter mints stopped producing observed TradeEvents before 1.4 seconds after launch. One had five decoded TradeEvent buys from five users and no decoded TradeEvent sells within roughly 0.6 seconds. However, only 38 of the 82 unique TradeEvent signatures across these 60 mints join to retained raw transactions, and the available raw transfer records do not confirm five filter-qualified buys for that mint. It is therefore **not a verified missed pass**; the decision omission leaves those launches unclassified and the available raw evidence is incomplete.

## 2. Per-mint observation coverage

The workflow's 30-minute duration is a **global launch-discovery/session window**, not 30 minutes of observation for every mint. With `trade_event_capture_seconds=0`, compact TradeEvents were retained until the global session ended. Each mint therefore received a different observation length depending on its launch time and subsequent activity.

Coverage is measured from the launch notification receipt to the last retained TradeEvent notification receipt. It is an observed span, not proof of uninterrupted activity.

| Observed span | Mints |
|---|---:|
| At least 1 minute | 554 |
| At least 3 minutes | 365 |
| At least 5 minutes | 285 |
| At least 10 minutes | 131 |
| At least 15 minutes | 69 |
| At least 20 minutes | 42 |
| At least 25 minutes | 7 |
| At least 30 minutes | 0 |

Median observed span was 118.6 seconds; the 90th percentile was 787.2 seconds. No mint has a complete 30-minute post-launch window in this run. A 30-minute global run cannot provide 30 minutes after launch to coins created near the end of that run.

## 3. Quote-asset separation

TradeEvent quote mints must not be pooled into a single SOL price series.

- Native-SOL quote sentinel (`11111111111111111111111111111111`): 45,583 rows (67.9%).
- Other quote mints: 21,553 rows (32.1%).

For the reserve-price comparison below, only mints whose retained TradeEvents consistently used the native-SOL quote sentinel were included. This produced 55 passed and 332 rejected mints with a usable SOL-quote reserve path. The reserve price proxy is `virtual_quote_reserves / virtual_token_reserves`; it is not a fill price.

## 4. Existing first-two-second filter: preliminary outcome comparison

The unchanged filter requires, within 2,000 ms of launch:
- at least 5 successful buy transactions;
- at least 4 distinct buyer accounts;
- no more than 1 successful sell transaction;
- buy evidence based on matching mint token transfer plus native outflow from the token recipient.

For each SOL-quote mint, the comparison entry reference is the first usable reserve snapshot observed at or after launch +2 seconds. Outcomes are measured only when the complete horizon was observed. Reserve-price multiples are not executable returns.

| Horizon | Passed complete | Passed peak >=1.5x | Rejected complete | Rejected peak >=1.5x |
|---|---:|---:|---:|---:|
| 30 seconds | 50 | 11 (22.0%) | 221 | 31 (14.0%) |
| 60 seconds | 45 | 12 (26.7%) | 189 | 35 (18.5%) |
| 120 seconds | 41 | 12 (29.3%) | 164 | 36 (22.0%) |
| 300 seconds | 36 | 11 (30.6%) | 123 | 33 (26.8%) |
| 600 seconds | 21 | 5 (23.8%) | 57 | 17 (29.8%) |

The filter cohort shows a modestly higher frequency of large reserve-price spikes at the shorter horizons, but the advantage is not stable at 10 minutes. It does **not** establish a profitable entry rule.

At 60 seconds, median final reserve-price multiple was 0.829x for passed mints and 1.000x for rejected mints. At 300 seconds it was 0.439x and 0.952x respectively. Only 17/45 passed mints and 76/189 rejected mints finished the fully observed 60-second horizon above the entry reference. The filter appears to select some fast-spiking, high-reversal paths; exit quality is therefore central.

## 5. Creator-sell observation worth testing

Using the original `creator_arg` from the create instruction, not the mutable per-trade creator field, 52 of 55 SOL-quote passed mints had at least one later successful sell whose `user` matched the original creator. First observed creator sell was within:
- 5 seconds for 18/55;
- 10 seconds for 25/55;
- 30 seconds for 36/55;
- 60 seconds for 44/55.

Among the 45 passed SOL-quote mints with complete 60-second observation, 20 had a creator sell within 10 seconds of launch. Ten of those 20 later reached a 1.5x reserve-price peak, but their median 60-second final multiple was 0.508x. The 25 without an observed creator sell in the first 10 seconds had 2/25 reach 1.5x and a 0.925x median final multiple.

This is a **hypothesis for a point-in-time creator-distribution audit**, not a hard veto: the creator sell may occur after a price spike, and notification-time ordering is not chain execution time. It must be evaluated with creator identity semantics, sell timing, size relative to reserves, and causal price response before any rule is promoted.

## 6. Metadata and replay limitations

- TradeEvents have signature, slot, instruction indexes, local receipt time, fee lamports, fee payer and fee-basis-point fields.
- TradeEvents have no blockTime, transaction index or compute-units-consumed values in this run.
- Raw transaction records have no blockTime, transaction index, compute units or pre/post native balance arrays.
- Only 18.54% of unique TradeEvent signatures join to retained raw transaction records.
- Six WebSocket reconnects occurred. Parsed-mode automatic RPC gap recovery was disabled.
- Notification receipt time is not chain execution time. Slot and instruction indexes can help order events, but same-slot transaction ordering is unavailable.
- Reserve snapshots are a quote-state proxy and do not include a verified executable fill, slippage, priority-fee quote or sellability proof.

## 7. Engineering defect found and correction

The collector previously emitted a launch-filter decision only when a matching transaction arrived after the 2-second window. A launch with no later transaction could remain undecided forever, even when its observed first-two-second activity met the filter. This run contains one such would-be pass.

The fix schedules an explicit decision at the configured boundary (with a short processing grace), keeps post-window events out of the counters, prevents duplicate evaluation, and clears pending timers on shutdown. The collector also now keeps the stream open until the last eligible mint's configured per-launch capture window ends, and bounds detailed raw-transaction retention to the same per-mint window. A focused Node test covers timer-only evaluation, duplicate prevention and already-decided states.

## 8. Research conclusions and next work

1. Keep the current filter thresholds frozen; do not optimize them from this one collection.
2. Treat the 61 pass decisions as an exploratory cohort, not 61 strategy entries.
3. Prioritize a creator-distribution/flow-exhaustion replay on the SOL-quote cohort, with the original creator identity and point-in-time event order preserved.
4. Separate native-SOL and non-SOL quote assets in all downstream metrics.
5. Use the new per-mint capture tail for the next experiment: 10 minutes of launch discovery plus 1,800 seconds (30 minutes) of capture per eligible mint. This gives every launch in the discovery window a full 30-minute post-launch observation window, with a maximum run of about 40 minutes plus reconnect overhead. A 30-minute discovery window plus 30-minute per-mint capture can run close to 60 minutes.
6. Do not report reserve-price multiples as net PnL. Execution costs, exact fill evidence, slippage and sellability remain separate gates.

**Decision:** No entry or exit threshold is promoted by this run. The dataset is useful for early-path and creator-distribution hypotheses, but per-mint horizon coverage and chain-time/execution evidence remain incomplete.
