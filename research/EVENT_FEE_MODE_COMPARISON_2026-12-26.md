# Event-specific fee comparison — 2026-12-26

## Status

**Completed research replay. No strategy is approved.** The corrected four-session comparison successfully evaluated the historical fixed-fee assumption against protocol-plus-creator fees recorded on each TradeEvent.

- Walk-forward workflow: [run 51934093250](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51934093250) — successful.
- Artifact: [17906449102](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51934093250/artifacts/17906449102).
- Validation: [run 51934093243](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51934093243) — successful.
- Source revision used by the workflow: `56bffaa3dac44beb5233d466430eee7e15e758c3`.
- Data: the same four archived sessions used by the prior walk-forward. No new collection and no Helius requests.

The initial run #12 completed green but produced invalid event-fee results because the reserve-chain JSON omitted fee fields. The replay engine was corrected to join each chain event's `input_line` back to the original TradeEvent row. A regression test now deliberately omits fee fields from the chain fixture and verifies the join. The corrected validation and run #13 both passed. Run #12's event-fee results must not be used.

## Method

The experiment replays the same 1,206 all-mint diagnostic attempts and 26 frozen-screen attempts across four chronological sessions:

1. December 22 14:35 UTC
2. December 22 16:19 UTC
3. December 22 17:19 UTC
4. December 25 07:51 UTC full-session tape

Entry remains restricted to the first 10 seconds. Exit remains restricted to a later-slot event in the same exact linear reserve chain. No interpolation, stale marks or fabricated time exits are used.

Two fee modes were compared:
- **fixed:** historical 95 bps per side.
- **event:** protocol fee basis points plus creator fee basis points from the corresponding entry and exit TradeEvents. The exit fee is joined from the original TradeEvent by the reserve-chain event's source line.

Both modes use the same $1 hypothetical stake, SOL/USD assumption of $58, fixed 65,000-lamport network fee per side, and adverse slippage of 50/100/200/300 bps per side. The event mode is more complete than fixed 95 bps, but it is not an all-in execution model: it does not yet separately account for cashback, buyback/holder-reward allocation, any separately represented Block0 component, quote-transfer costs, variable network fees, priority fees, inclusion latency, or failed sell execution.

## All-mint diagnostic results

| Fee mode | Slippage per side | Attempts | TP | SL | Unresolved |
|---|---:|---:|---:|---:|---:|
| Fixed | 0.5% | 1,206 | 1 | 32 | 1,173 |
| Event | 0.5% | 1,206 | 1 | 33 | 1,172 |
| Fixed | 1.0% | 1,206 | 1 | 34 | 1,171 |
| Event | 1.0% | 1,206 | 1 | 67 | 1,138 |
| Fixed | 2.0% | 1,206 | 0 | 85 | 1,121 |
| Event | 2.0% | 1,206 | 0 | 85 | 1,121 |
| Fixed | 3.0% | 1,206 | 0 | 86 | 1,120 |
| Event | 3.0% | 1,206 | 0 | 87 | 1,119 |

At 1% slippage per side, the event-fee replay resolves 68 attempts (1 TP, 67 SL), compared with 35 (1 TP, 34 SL) under the fixed 95-bps assumption. The additional 30 bps per side from the recorded creator fee moves 33 more paths across the modeled -5% stop threshold. It creates no additional take-profit.

At 0.5% slippage, event fees add one SL. At 2% the resolved counts are unchanged. At 3% event fees add one SL. No configuration shows a recurring or robust take-profit pattern.

### Resolved-subset caution

At 1% slippage, fixed mode has 35 resolved attempts (mean -12.65%, median -8.33%); event mode has 68 (mean -9.15%, median -5.36%). The less-negative event-mode mean is **not** evidence that event fees improve performance. The event mode resolves 33 additional near-stop cases that remain unresolved under the lower fixed fee. These are different, selectively resolved subsets; compare TP/SL counts and unresolved coverage, not the means as if they were the same cohort.

All 68 event-mode resolved attempts at 1% used 125 bps at entry and 125 bps at exit (95 protocol + 30 creator). The single TP is from the earliest December 22 session; no later session produced a TP.

## Frozen-screen cohort

Across the 26 frozen-screen attempts:
- At 0.5% and 1% slippage: zero TP and zero SL; all 26 unresolved in both fee modes.
- At 2% and 3%: zero TP, five SL and 21 unresolved in both fee modes.

The strict frozen screen therefore still has no confirmed TP across the four sessions.

## Adaptive policy

Every configuration produced:
- 24,002 causal snapshots.
- Zero paper candidates.
- 24,002 abstentions.

The policy remains conservative and correctly declines to trade. No expert or regime has demonstrated a positive, sufficiently supported utility.

## Interpretation and decision

1. The old 95-bps assumption omitted the 30-bps creator fee present on the resolved TradeEvents. The 125-bps event-specific mode is a better historical fee representation for the resolved sample.
2. Correct fee accounting materially changes the 1%-slippage stop labels: 33 additional SLs and no additional TP.
3. The large unresolved fraction remains the dominant limitation. Fee corrections do not fix missing reserve transitions.
4. The one low-slippage TP is a single old observation, not a repeatable edge.
5. Keep the first-10-second entry boundary, strict reserve-chain exit rule and current abstention policy. Do not loosen thresholds or promote a strategy based on these sessions.

## Next research

1. Extend the replay output with explicit counts of later chain events whose fee schedule is missing, rather than silently skipping such exit events.
2. Audit reserve continuity and isolation by `trade_instruction_name`, buy/sell variant, quote mint and slot interval.
3. Keep non-SOL quote assets out of SOL replay until a separate quote-reserve model is implemented and validated.
4. After data coverage and fee accounting are improved, validate frozen hypotheses on a genuinely later untouched session. Do not tune against the existing four sessions.

No live trading, wallet signing or additional Helius collection was used.
