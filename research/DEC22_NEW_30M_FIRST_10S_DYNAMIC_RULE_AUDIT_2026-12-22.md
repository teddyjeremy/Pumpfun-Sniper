# Dec 22 New 30-Minute Session: First-10s Dynamic Rule Audit

**Run:** GitHub Actions 51083999841  
**Artifact:** `pumpfun-raw-51083999841-1` (19,394,943 bytes)  
**Collection:** 2026-12-22 14:35:42.827Z–15:05:52.877Z  
**Mode:** Helius Parsed Streams, confirmed, Mayhem excluded  
**Scope:** Pump.fun launch first 10 seconds only

## 1. Collection integrity and coverage

Collector status:
- 42,458 delivered notifications / unique signatures; 0 duplicate notifications; 0 failed transactions.
- 874 `create_v2` launches: 437 Mayhem and 437 normal mode.
- 2,757 retained normal-mode TradeEvents; 2,118 detailed transaction records.
- 9,375 TradeEvents outside launch windows were not retained as first-10s trade data.
- 26 normal launches had no retained TradeEvent tape; 411/437 normal launches (94.1%) had at least one tape event.
- 233 normal mints had at least two TradeEvents. 130 events had a zero virtual-SOL reserve mark, so price-ratio analysis must not treat those as valid price marks. After excluding zero-price marks, 223 mints had at least two usable price marks.
- All 2,757 TradeEvents have `transaction_index=null`. There are same-slot event collisions. Exact transaction ordering within a slot cannot be reconstructed from this artifact.
- Event time is local confirmed-notification receipt time / collector elapsed time, not a block timestamp. It is not a direct measure of on-chain execution latency.

## 2. Price and flow observations

Spot mark is `virtual_sol_reserves / virtual_token_reserves`. This is a reserve-derived mark, not a guaranteed $1 execution price or an executable exit.

Across the 223 mints with at least two positive reserve marks:
- Median last-observed mark change from first mark: +3.20%.
- Mean: +19.05%, heavily influenced by a small number of very large movers.
- 149/223 finished above the first observed mark.
- 70/223 had a last-observed mark at least +20%; 29/223 at least +50%.
- Several mints suffered approximately 60–66% mark declines within the observed 10s window. The sample contains both explosive expansion and severe failure; broad entry is not justified.

These are descriptive endpoint statistics, not strategy returns. A mark at 10s is not necessarily a fillable exit.

## 3. First-two-second flow as a candidate state variable

For each mint with sufficient tape, calculate external net SOL flow during the first 2,000ms, excluding the creator's TradeEvents:
`external net flow = external buy SOL - external sell SOL`.

A useful candidate filter in this session was:
- at least 2 distinct external buyer wallets in the first 2s;
- external net flow at least 0.50 SOL in the first 2s;
- enter on the first external buy observed at or after 2s;
- simulate +8% take-profit / -5% stop-loss on reserve-derived marks, with a simplified 2.5 percentage-point round-trip cost proxy.

Results:
- 26 simulated entries;
- mean net mark-based return +1.81%;
- median +5.50%;
- 17 TP, 5 SL, 4 ended without either barrier;
- positive-return share 65.4%.

Entry-delay sensitivity (delay the first eligible external buy; same TP/SL and cost proxy):
- 100ms: n=26, mean +1.31%, positive 61.5%.
- 250ms: n=26, mean +0.79%, positive 57.7%.
- 500ms: n=26, mean +0.79%, positive 57.7%.
- 1,000ms: n=25, mean +0.60%, positive 56.0%.

Flow-threshold sensitivity with at least 2 buyers:
- >=0.25 SOL: n=32, mean +1.48%, median +5.50%, positive 59%.
- >=0.50 SOL: n=26, mean +1.81%, median +5.50%, positive 65%.
- >=0.75 SOL: n=24, mean +1.51%, positive 62%.
- >=1.00 SOL: n=19, mean +1.14%, positive 58%.
- >=2.00 SOL: n=10, mean -0.79%, positive 40%.

Chronological thirds of the 26-trade >=0.50 SOL cohort:
- first third: n=8, mean -0.24%, positive 50%.
- middle third: n=9, mean +2.30%, positive 67%.
- final third: n=9, mean +3.15%, positive 78%.

Interpretation: the 0.50 SOL threshold is a candidate, not a discovered stable edge. Results improve in later chronological thirds, which could be regime change, sampling noise, or an unmodelled time effect. The small sample and threshold search create substantial selection risk. The threshold is not yet validated out of sample.

## 4. Previous quiet-start / second-wave rule did not replicate

The earlier candidate required:
- first 2s price increase no more than 5%;
- after 2s, a +0.5% break above the preceding 1s high;
- at least 2 external buyers in the trailing 500ms;
- at least 0.50 SOL net external buy flow in that 500ms;
- entry on a strictly later external buy.

In this session it produced only 5 entries; all 5 hit the -5% stop (mean and median after the 2.5pp cost proxy: -7.5%). This is a strong warning against carrying the old rule forward unchanged. The quiet-start condition appears particularly unhelpful in this sample.

Other breakout variants were not convincing:
- +0.5% break, >=2 buyers, >=0.15 SOL net flow over 500ms: n=23, mean -0.33%, median +5.50%, positive 56.5%.
- +0.25% break, >=2 buyers, >=0.25 SOL net flow over 1s: n=28, mean -0.54%, median +5.50%, positive 53.6%.
The mixed mean/median reflects a bimodal outcome: many TP exits, but enough SL exits to erase the average advantage.

## 5. Dynamic properties worth testing next

The data suggests treating the first 2s as a state-estimation window rather than relying on one breakout trigger. Test these as pre-entry features, without lookahead:
1. External net SOL flow and distinct-wallet count, measured separately over 250ms, 500ms, 1s and 2s.
2. Flow concentration: largest wallet share of external buy flow; top-2 wallet share; buyer count per SOL; wallet arrival intervals.
3. Flow/price disagreement: positive net flow while price stalls, price rises with falling net flow, and sell flow absorbed without a new low.
4. Price acceleration and efficiency: change in price velocity, reserve-derived price change per net SOL, and whether flow is producing progressively less price movement.
5. Sell pressure: external sell SOL, seller count, largest sell share, and price response after sells.
6. Reserve depth: estimated impact of a fixed $1 buy/sell from virtual reserves, clearly labelled as a curve approximation rather than an SDK quote.
7. Wallet recurrence and co-buy clusters, only where the retained tape supports attribution. Do not infer common ownership from synchronized timing alone.

## 6. Execution and inference limitations

- The 2.5pp cost proxy is not a verified execution model. It does not replace exact-size Pump curve / PumpSwap SDK quotes, fee accounting, priority fees, latency, failed fills, or sellability checks.
- Reserve-derived spot marks are not guaranteed fills.
- Transaction index is absent; same-slot ordering remains uncertain.
- The sample is one 30-minute session. The 26-entry candidate is too small to establish profitability.
- The candidate's threshold was inspected after observing this session; it must be frozen and tested on a later untouched session before it can be considered robust.
- No live trading is implied or recommended. Research remains simulation-only.

## 7. Current conclusion

The previous quiet-start/second-wave candidate failed badly in this session. A simpler first-2s external-flow gate (>=0.50 SOL net and >=2 distinct external buyers, then first external buy after 2s) is more promising on this sample, and is less sensitive to 100–1,000ms entry delay than the prior breakout rule. However, its small sample, chronological drift, spot-mark assumptions and simplified costs mean it is a research candidate only—not a validated profitable strategy.
