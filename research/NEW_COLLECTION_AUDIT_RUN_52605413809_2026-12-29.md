# Parsed Collection Audit — Run 52605413809 (Run #15)

**Date:** 2026-12-29  
**Workflow:** [Collect Pump.fun data run #15](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52605413809)  
**Artifact:** [pumpfun-raw-52605413809-1](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52605413809/artifacts/18183172109)  
**Collector commit:** `45f0b13efc7c91984b50e6e71ef5d6e2a9aa6dc5`  
**Purpose:** Verify the fixed-boundary decision and per-mint capture implementation, then evaluate the frozen launch filter and creator-distribution hypothesis. This is not a strategy promotion or profitability claim.

## 1. Collection configuration and completion

Run #15 used Parsed Streams, a 10-minute launch-discovery window, and `trade_event_capture_seconds=1800` (30 minutes per launch). The run completed successfully.

| Measure | Observed |
|---|---:|
| Discovery window | 600 seconds |
| Per-mint capture setting | 1,800 seconds |
| Actual elapsed time | 2,410 seconds |
| Stop reason | `duration_complete_with_capture_tail` |
| Helius notifications / successful transactions | 267,464 |
| WebSocket connections | 9 |
| Reconnects | 8 |
| Subscription errors | 0 |
| Duplicate notifications | 0 |
| Launches detected | 2,396 |
| Mayhem launches excluded | 1,165 |
| Filter decisions emitted | 1,068 |
| Passed / rejected decisions | 58 / 1,010 |
| TradeEvent rows | 113,108 |
| Unique TradeEvent signatures | 109,525 |
| Mints with TradeEvents | 1,048 |
| Detailed raw transaction records | 24,712 |

The stream ended at 20:58:37.653Z. The launch-discovery deadline was 20:28:27.692Z; the latest eligible mint capture deadline was 20:58:27.652Z, followed by the configured 10-second completion tail.

Each of the eight five-minute connection closures was followed by a reconnect approximately 1.04–1.10 seconds later. These are real observation gaps and may hide transactions; they are not five-minute gaps. The artifact reports no subscription errors and no duplicate notifications.

## 2. Fixed-boundary decision and per-mint capture verification

The workflow ran against commit `45f0b13`, which contains the timer-based launch decision and per-mint capture-tail fix. The run emitted 1,068 decisions: 58 pass and 1,010 reject. There were no missing decisions among launch records marked both `eligible_for_session_cohort=true` and `mayhem_mode=false`.

This confirms the timer path is active in a real collection. It does not prove every launch in the artifact belongs to the discovery cohort: the artifact also contains launches observed in the completion tail and excluded Mayhem launches.

The 1,800-second setting controls how long the collector is willing to retain each mint's TradeEvents after its launch. It does not guarantee a mint will continue trading for 30 minutes. From launch notification receipt to the last retained TradeEvent receipt, among 1,048 non-Mayhem mints with TradeEvents:

| Observed trade span | Mints |
|---|---:|
| At least 1 minute | 734 |
| At least 3 minutes | 518 |
| At least 5 minutes | 429 |
| At least 10 minutes | 246 |
| At least 15 minutes | 157 |
| At least 20 minutes | 97 |
| At least 25 minutes | 45 |
| At least 29m 50s | 3 |

Median observed trade span was 176.2 seconds; the 90th percentile was approximately 1,164.2 seconds. No mint had a retained trade span of 30 minutes. This is an activity-span measure, not evidence that the collector failed to keep the stream open: a quiet mint produces no new TradeEvent rows even while its capture window remains open.

There were 418 TradeEvents explicitly skipped outside their applicable capture windows. The collector status records the 1,800-second per-launch policy and the correct final capture-tail stop reason.

## 3. Quote-asset separation and metadata coverage

Of 113,108 TradeEvent rows:
- Native-SOL quote sentinel `11111111111111111111111111111111`: 76,169 rows (67.3%).
- Non-SOL quote mints: 36,939 rows (32.7%).

Non-SOL quote rows are excluded from the reserve-price comparison below. They must not be treated as SOL prices.

Metadata coverage:
- TradeEvent signature, slot, instruction indexes, local receipt time, transaction fee, fee payer, protocol fee bps and creator fee bps: 100%.
- TradeEvent blockTime, transaction index and compute units consumed: 0%.
- Raw transaction blockTime, transaction index, compute units consumed and pre/post balances: 0%.
- Unique TradeEvent signatures joined to retained raw transaction records: 23,402 / 109,525 (21.37%).

Local notification receipt time is not chain execution time. Same-slot ordering cannot be inferred from the current metadata.

## 4. Frozen two-second launch filter: exploratory reserve-path comparison

No filter threshold was changed. The decision event reports the 2,000ms boundary and its successful-buy, distinct-buyer and successful-sell counts. The pass cohort contains 58 decisions and the reject cohort 1,010.

For a reserve-path comparison, only native-SOL quote TradeEvents with positive virtual quote and token reserves were used. The reserve proxy is `virtual_quote_reserves / virtual_token_reserves`. The reference is the first usable snapshot at or after launch +2 seconds. A horizon is included only when the mint has a retained event at or beyond that horizon. Peak multiple is the maximum proxy observed up to the horizon; final multiple is the last proxy at or before it. These are not executable fill prices, net returns, or evidence of sellability.

| Horizon | Passed complete | Passed peak >=1.5x | Rejected complete | Rejected peak >=1.5x |
|---|---:|---:|---:|---:|
| 60 seconds | 48 | 16 (33.3%) | 290 | 57 (19.7%) |
| 300 seconds | 33 | 14 (42.4%) | 160 | 42 (26.2%) |
| 600 seconds | 16 | 7 (43.8%) | 85 | 27 (31.8%) |
| 900 seconds | 9 | 6 (66.7%) | 49 | 17 (34.7%) |
| 1,800 seconds | 0 | — | 0 | — |

The longer-horizon passed samples are small and selectively complete. They must not be compared as if they were random samples. At 60 seconds, median peak multiple was 1.2382x for passed and 1.0881x for rejected; median final multiple was 0.9174x and 0.9994x respectively. At 300 seconds, median peak was 1.3552x and 1.1441x, while median final was 0.4347x and 0.9913x.

**Interpretation:** The pass cohort shows more large reserve-proxy spikes in these complete short-horizon subsets, but its median final path deteriorates sharply by five minutes. This is consistent with a fast-spike/reversal hypothesis. It does not establish a profitable entry or exit rule, and the 900-second result is especially vulnerable to small-sample selection.

## 5. Original-creator sell observations

Creator attribution uses the original create instruction's `creator_arg`, not the mutable creator field emitted on each TradeEvent. For native-SOL quote sells where `TradeEvent.user` equals that original creator:

| Measure | Passed (58) | Rejected (1,010) |
|---|---:|---:|
| Mints with at least one observed creator sell | 45 (77.6%) | 373 (36.9%) |
| Creator sell observed within 10s | 22 (37.9%) | 210 (20.8%) |
| Creator sell observed within 30s | 30 (51.7%) | 252 (24.9%) |
| Creator sell observed within 60s | 36 (62.1%) | 284 (28.1%) |

This association is not a causal rule. The pass cohort is defined by intense early buying, which can create more opportunity for an original creator to sell. A creator sell can also occur after a price spike. The next analysis must order creator sells against reserve changes and external flow, quantify sell size relative to virtual/real reserves, and use only information available at the candidate decision time. Do not add a blanket creator-sell veto.

## 6. What this run validates — and what it does not

Validated:
1. The merged collector runs successfully in Parsed Streams mode with the new timer and per-mint capture code.
2. The run used the intended 10-minute discovery / 30-minute per-mint capture configuration.
3. The collector remained active through the latest mint's capture deadline plus its completion tail.
4. The fixed-boundary decision path emitted decisions for all non-Mayhem launches marked eligible for the session cohort.
5. Quote assets are explicitly identifiable, and SOL reserve analysis can be isolated.

Still limited:
1. Eight reconnects each caused about one second of observation gap; automatic RPC gap recovery remains disabled in Parsed mode.
2. TradeEvent receipt timestamps are not chain execution timestamps.
3. Only 21.37% of unique TradeEvent signatures join retained raw transactions.
4. Block time, transaction index, compute units and balance deltas are absent.
5. The 30-minute per-mint capture window does not create 30 minutes of trade activity; no mint had a complete 30-minute observed trade span in this run.
6. Reserve-proxy multiples do not include exact entry/exit fills, slippage, priority-fee quotes, or verified sellability.

## 7. Research decision and next experiment

**Do not promote or loosen the launch filter from this run.** Its passed cohort has a stronger short-term spike rate but a weak five-minute median final reserve path. The creator-sell association is worth testing, but not as a standalone veto.

The next replay should use the existing archive adapter and integrated rule strategy components, not another strategy facade or archive adapter. It should:
- retain only SOL-quote reserve chains for the primary comparison and analyze non-SOL pairs separately;
- bind original creator, create payer, current TradeEvent creator and fee payer as distinct identities;
- measure creator sell timing, SOL size, share of reserves and the reserve/flow response after each sell;
- distinguish the initiating buy from persistent external follow-on demand;
- evaluate pullback/reclaim and flow-exhaustion exits only with ordered, same-chain evidence;
- report complete-horizon coverage and unresolved cases, not resolved-only performance alone;
- keep execution costs and actual fill evidence separate from reserve-price proxies;
- preserve a holdout split before any threshold selection.

**Decision:** Run #15 validates the collector correction and supplies a new early-path dataset. It does not validate a profitable strategy. No entry or exit threshold is promoted.
