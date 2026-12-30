# Run16 Loss-Reduction Replay — Unified Trader V0.5 Challenger

Date: 2026-12-30
Parent comparison: V0.4 constructed replay
Status: paper-replay specification. The tests below are not measured results. V0.4 remains unchanged.

## 1. Problem

V0.4 reported 83 accepted trades, 25 profitable exits, 53 stop exits and 5 timeouts. Mean net return was +17.05%, but median was -12.92%. One reserve-mark stop crossed the -12% trigger and printed approximately -86.8%.

The objective is not to maximize win rate by deleting every volatile coin. It is to reduce weak entries and ordinary loss size while preserving the small number of exceptional +50% opportunities. Every rejected +50% path must remain in a missed-opportunity ledger.

A stop trigger is not a guaranteed fill. Never replace a gap-through stop with its trigger price.

## 2. V0.4 loss diagnosis

V0.4 entry conditions were:
- 0.30 SOL buy volume over 10 seconds;
- buy/(sell + 0.02) >= 2.0;
- at least 5 buyers;
- largest buyer share <=85%;
- original creator sells <0.25 SOL over 10 seconds;
- preceding 10-second price rise <=50%;
- first qualifying entry, age 5–300 seconds.

The most concerning conditions are:
1. 85% top-buyer share lets one wallet provide most of the buying and still pass.
2. 50% pre-entry rise allows a late chase after much of the move has already occurred.
3. Five buyers do not prove fresh demand; they may be repeat wallets or one atomic multi-instruction transaction.
4. A 10-second aggregate buy/sell ratio can hide a sell burst immediately before entry.
5. There is no explicit price-efficiency test to detect buying that no longer moves the curve.

These are hypotheses to test, not proven causes for a measured share of losses.

The 53 stop exits must be separated into bad entry, seller wave, creator/holder distribution, failed breakout, demand exhaustion, observation gap, stale/ambiguous ordering, normal adverse excursion followed by recovery, and genuine structural invalidation.

The approximately -86.8% gap-through demonstrates that a nominal -12% stop cannot cap losses when the replay only has sparse reserve marks.

## 3. Entry challenger tests — one mechanism at a time

Keep V0.4 as control. Run each variant independently on the same tape before combining.

| Variant | Change from V0.4 | Purpose |
|---|---|---|
| E1 | Top buyer share <=60% | Test single-wallet dependency |
| E2 | Top buyer share <=70% | Intermediate concentration test |
| E3 | Add top-three share <=80% | Test broader distribution |
| E4 | Prior 10s price rise <=20% | Avoid late entries |
| E5 | Prior 10s price rise <=30% | Intermediate chase control |
| E6 | >=3 distinct buyers in latest 5s, including >=2 not active in prior 5s | Require fresh demand |
| E7 | Latest 3s buy/sell ratio >=1.5 and no sell-dominant final 1s | Prevent old 10s totals hiding immediate reversal |
| E8 | Positive price response in both 5s halves; flag declining price gain per SOL bought | Reject exhausted buying |
| E9 | Breadth must include >=2 distinct signatures; one atomic transaction cannot satisfy independent-arrival count | Avoid false breadth |
| E10 | Test creator sell caps of 0, 0.10 and 0.25 SOL over 10s, plus cumulative 30s | Measure creator-distribution trade-off |

For every variant report entries removed, baseline losers avoided, baseline winners removed, +50% net-MFE paths removed, median/mean, worst trade, 5th percentile, drawdown and exact missed-opportunity reasons.

Do not combine every filter. Do not search thousands of combinations and select the best in-sample row. The cohort is too small and the V0.4 grid was selected on the same data.

## 4. Early invalidation challengers

Use observed event-time data only. Do not interpolate through silence.

| Variant | Rule |
|---|---|
| X1 | Exit on two consecutive completed 1s sell-dominant windows AND price below entry |
| X2 | Exit on a new curve-price low after entry if a 2s reclaim fails |
| X3 | Exit if latest 5s sell volume >=1.25x buy volume AND at least 3 distinct sellers |
| X4 | Exit if price response per SOL bought falls >=50% from the entry window for two consecutive windows |
| X5 | Keep the -6% structural trigger, but require a valid exit quote; otherwise record unresolved/gap, not a fictional -6% fill |

A single sell transaction or one atomic multi-wallet transaction is not proof of a persistent seller wave. Keep distinct seller wallets, signatures and atomic batch size separate.

## 5. Exit comparison

Compare trigger levels without assuming fills at the trigger:
- structural trigger: -6%, -8%, -10%;
- emergency trigger: -12%, -15%;
- time invalidation: 15s, 30s, 60s;
- maximum hold: 120s, 180s, 300s;
- target exits: +20%, +30%, +50%;
- partial take-profit ladder versus full exit at first target.

For each configuration calculate the next observable exit mark/quote, trigger-to-exit slippage and worst gap-through. If no executable quote exists, classify unresolved.

First compare: V0.4 control; X1 alone; X2 alone; X3 alone; X4 alone; -8% structural/-12% emergency; and 120s max hold. Combine only mechanisms that independently reduce losses without deleting too many +50% opportunities.

Do not tighten stops solely because the median is negative. A tighter stop can increase churn and remove the few high-MFE trades.

## 6. Loss taxonomy

Assign every trade one primary loss cause using evidence available up to exit:
- CONCENTRATED_BUYING
- FRESH_BUYER_FAILURE
- ATOMIC_BATCH_FALSE_BREADTH
- CREATOR_DISTRIBUTION
- SELLER_WAVE
- PRICE_RESPONSE_EXHAUSTION
- CHASED_ENTRY
- FAILED_RECLAIM
- CURVE_BREAKDOWN
- GAP_THROUGH_STOP
- STALE_OR_AMBIGUOUS_TAPE
- COST_OR_IMPACT
- TIMEOUT_NO_FOLLOW_THROUGH
- UNCLASSIFIED

A secondary tag is allowed. Do not force a cause when evidence is insufficient.

## 7. Portfolio controls

- Keep maximum 3 concurrent positions.
- One position per mint; no same-cohort re-entry.
- Do not open a new position while an earlier exit is unresolved.
- Use the same $1-equivalent notional for baseline comparison; do not compound.
- Preserve all candidates blocked by concurrency.
- Report independent trade sum separately from chronological portfolio equity.
- Report max peak-to-trough drawdown, worst rolling 5-trade sequence and loss clustering by cohort time.

## 8. Promotion criteria

A variant is not better merely because it has a higher win rate or fewer trades. It must show:
1. improved or preserved median net return;
2. improved worst-tail loss and 5th-percentile outcome;
3. fewer avoidable stop exits;
4. no disproportionate destruction of +50% net-MFE opportunities;
5. better chronological portfolio drawdown;
6. stability under conservative fee and impact assumptions.

Use two stages. First select a small number of defensible mechanisms on Run16 with all losers and missed winners reported. Then freeze thresholds and test unchanged on a new cohort. Do not optimize on the holdout.

## 9. Immediate priorities

1. Test top-buyer concentration at 60%, 70% and the V0.4 85% control.
2. Test pre-entry chase limits at 20%, 30% and the V0.4 50% control.
3. Require fresh demand and independent signatures, not buyer count alone.
4. Detect late sell pressure and declining price response.
5. Model actual exit gaps instead of assuming stop fills.
6. Inspect every losing trade against the taxonomy before selecting combined rules.

No V0.5 threshold is approved by this document. It specifies the replay needed to prove which changes reduce losses while preserving high-magnitude opportunities.
