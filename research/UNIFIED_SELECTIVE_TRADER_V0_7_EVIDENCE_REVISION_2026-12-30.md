# Unified Selective Pump.fun Strategy — Evidence Revision V0.7

Date: 2026-12-30
Status: research candidate only; not approved for live execution.
Parent evidence: cross-repository experiments, Unified V0.3–V0.6, Run16 pressure sensitivity workflow #6.

## 1. Decision from the experiments

This revision does not replace the previous strategy with a newly invented filter. It consolidates what the experiments actually support and separates measured findings from untested hypotheses.

The objective remains selective trading: pursue a small number of strong opportunities, preserve large winners, and target at least a 3:1 resolved win/loss count ratio. A high win rate is not sufficient if the strategy removes the large winners or loses money after costs.

### Evidence to retain

- Earlier Run5 multi-buyer replay: 78 wins / 16 losses (4.88:1), +$19.3576 reserve-mark paper PnL across 94 trades. This is exploratory and not independently validated.
- Run16 initial family scan: continuation 29.8% positive (225 signals); broad absorption 29.8% positive (584); pullback/reclaim 51.1% positive (90), mean +3.35%, median +2.31%. Pullback/reclaim is the strongest of these three broad family scans, but its sample is small and its result is not yet executable-fill evidence.
- Run16 baseline pressure replay: 167 wins / 99 losses (1.69:1), 266 resolved, mean +26.60%, median +8.92% reserve-quote proxy.
- Run16 pressure sensitivity workflow #6 (28 cells): entry pressure >10% of post-entry virtual SOL reserves plus at least two external sells in the five-event exit window produced 34 wins / 11 losses (3.09:1), 45 resolved, 2 unresolved, mean +53.70%, median +33.17% reserve-quote proxy. It also had 18 trades with proxy return >=50%.
- The broader >8% pressure / two-sell variant produced 51 wins / 18 losses (2.83:1), 69 resolved, 5 unresolved, mean +42.27%, median +13.59%, and 22 trades with proxy return >=50%.
- The continuation-value model underperformed the baseline on matched Run16 trades: mean paired difference −15.72 percentage points; it was better on 116 and worse on 150. Do not use it as the primary exit policy.
- Run13 breadth audit: pressure-only had 103 selected, 68.0% positive, +170.85 mean net bps and +145.58 median; adding a universal >=2 buyer + low-concentration gate reduced selection to 6 and produced 33.3% positive, −111.49 mean and −252.83 median. Do not make low concentration or buyer breadth a universal hard veto.
- Run16 V0.4 constructed replay: 83 accepted trades, 25 profitable exits, 53 stop exits, 5 timeouts; mean +17.05%, median −12.92%. This shows that a positive mean can hide a poor typical trade and severe tail losses.

## 2. Critical evidence boundary

The Run16 pressure sensitivity outcomes are constant-product reserve-quote proxies. They do not include actual size-specific bonding-curve SDK quotes, realistic entry/exit slippage, transaction delay, priority fees, failed transactions or signed fills. The 3.09:1 result is in-sample and was selected from a 28-cell grid on Run16. It is not a validated 3:1 live or executable edge.

The 18 >=50% outcomes in the strict cell are reserve-proxy net returns under the replay's fee assumptions, not proof that 18 trades could have been bought and sold for +50% executable net return.

Do not report the strict cell as the final strategy's win ratio until it survives execution-cost stress and an untouched cohort.

## 3. Unified candidate engine

Use one candidate engine with three alternative setup routes. A mint is one candidate even if multiple routes trigger.

### Route A — pressure continuation (primary measured challenger)

- Require normalized external net SOL pressure >10% of post-entry virtual SOL reserves for the strict/high-selectivity tier.
- Keep >8% as the broader challenger for measuring the trade-off between selectivity and missed winners.
- Do not treat raw buyer count or top-buyer concentration as a universal veto.
- Confirm positive price response and no verified creator distribution.
- Preserve independent transaction signatures and atomic-batch grouping; same-signature instructions are not independent arrivals.
- Require a fresh, continuous curve state and valid route.

The >10% threshold is a candidate threshold from Run16 in-sample sensitivity, not an approved universal constant. Re-test >8% and >10% unchanged on the next cohort.

### Route B — post-sell absorption/recovery (conditional, not broad)

Do not enter merely because a sell burst occurred. Require:
- a measurable sell burst;
- curve price holds the post-sell low;
- subsequent external buying absorbs the sell volume;
- seller acceleration stops or declines;
- net external flow turns positive;
- price response improves after the selling;
- evidence is current and chain ordering is unambiguous.

The broad Run16 absorption family was weak (29.8% positive). This route remains disabled unless the complete causal evidence is available and its incremental value is demonstrated in paired replay.

### Route C — impulse pullback/reclaim (promising challenger)

Require:
- a confirmed prior impulse;
- a pullback that remains within the predeclared volatility band and holds the impulse structure low;
- a reclaim of the pullback pivot;
- renewed positive external flow and price response;
- a fresh signal, with no unresolved curve-state gap.

The broad Run16 scan was the best of the three initial families (51.1% positive), but this is not enough to approve it. Keep it as a separately tagged route and measure it on the same candidates and execution model as Route A.

### Route D — historical multi-buyer confirmation (context only)

The Run5 result is promising but has not generalized to the Run16 continuation family. Use its independent-arrival and fresh-demand concepts as confirmation features, not as a universal gate. A single atomic transaction cannot satisfy an independent-arrival count. Wallet breadth and concentration are contextual evidence, not blanket pass/fail rules.

## 4. Common hard execution and safety gates

Every route must pass these gates before entry:

1. Normal Pump.fun bonding-curve route for this version; migrated pools remain separate.
2. Candidate age <=300 seconds at entry; no entry after 10 minutes.
3. Market cap $5k–$10k only where timestamped USD evidence exists. Missing USD evidence is UNKNOWN, not PASS.
4. Valid curve state and continuous reserve history; reject unexplained gaps or ambiguous event ordering.
5. Exact-size buy and sell quotes from the actual route, with quote age <=1 second at decision time.
6. Calculate trade-size-dependent curve impact separately for entry and exit. Reject if conservative one-way impact >3% or round-trip impact >6%.
7. Apply the actual token fee pair and all network/priority costs; no universal fee assumption.
8. Require conservative net reward/risk >=1.30 after quoted fees and impact.
9. Use immutable original launch creator identity. Keep mutable event creator, signer, fee payer, fee recipient and fee-sharing configuration distinct.
10. Veto verified material creator distribution or high-confidence linked distribution supported by more than correlation alone.
11. Reject failed sellability, stale quotes, unresolved route, or missing evidence that could change the decision.

These gates are inherited research requirements; the Run16 pressure sensitivity result did not prove that every candidate passes them.

## 5. Entry selection and capacity

- Rank only candidates that pass all hard gates.
- Strict tier: Route A pressure >10% plus positive price response and no distribution veto.
- Broader tier: Route A pressure >8%, or a separately validated Route C pullback/reclaim.
- Route B remains disabled until its causal absorption test proves incremental value.
- At most five shortlisted candidates per 30-minute cohort; this is a ceiling, not a quota.
- At most three concurrent positions; one position per mint and no same-cohort re-entry.
- Zero trades is valid.
- Preserve every rejected or capacity-blocked candidate, including whether it later reached +20/+30/+40/+50% on the observed path.

Do not combine Route A and Route C into one opaque score until the replay reports each route independently and then reports the deduplicated combined portfolio.

## 6. Exit policy

The sensitivity replay supports a candidate flow-exhaustion confirmation, not the continuation-value model:

- Evaluate the latest five external events in valid chain order.
- Exit on the first qualifying completed five-event window where external net SOL flow <=0 and at least two of the five events are external sells.
- Do not count multiple instructions in one signature as separate independent events.
- If the exact five-event chain window is incomplete, do not infer the trigger.
- The exit condition is a signal, not a guaranteed fill. Obtain a fresh position-bound sell quote and record the actual quote/fill and all costs.
- Emergency creator/distribution or route invalidation may override the normal flow exit.
- Retain the V0.4 structural/time/partial-profit exits as separately labelled challengers; do not blend their results into this exit's baseline.
- Do not adopt the continuation-value early-exit model because its matched Run16 result underperformed the baseline.

## 7. Required next replay before promotion

Run a paired, deterministic replay on the same candidate set with these variants:

1. Frozen baseline pressure policy (2% pressure, existing exit).
2. Strict pressure candidate (>10%, >=2 sells in five-event exit window).
3. Broader pressure candidate (>8%, >=2 sells).
4. Pullback/reclaim route alone.
5. Strict pressure + pullback/reclaim, deduplicated by mint and timestamp.
6. Each of the above under conservative, medium and optimistic execution stress.

Execution stress must separately vary:
- entry slippage and exit slippage, based on curve reserves and exact notional;
- decision-to-inclusion delay and adverse movement during delay;
- per-side protocol and creator fees;
- base, priority and failed-transaction costs;
- quote freshness and no-fill probability.

For each variant report:
- resolved wins, losses, breakeven and unresolved; win/loss count ratio;
- mean, median, total net PnL on equal notional, profit factor and expectancy;
- P10, worst trade and CVaR10;
- executable net MFE/MAE and counts reaching +20/+30/+40/+50%;
- number of large winners captured and missed;
- losses avoided and winners deleted by every added gate;
- fees, entry/exit impact, delay loss, no-fill and unresolved rates;
- chronological portfolio return and max drawdown with three-position concurrency;
- results per setup route and combined, without double-counting mints.

Never assume a stop fills at its trigger. If a valid quote/fill is absent, record unresolved or gap-through loss using the next observable evidence; do not fabricate a fill.

## 8. Promotion rule

Run16 is development data. Freeze the thresholds before the next untouched cohort. Promote only if the same policy improves net expectancy and tail risk, retains a meaningful share of >=50% opportunities, and meets the >=3:1 win/loss target on executable outcomes without depending on a handful of outliers.

If the next cohort misses 3:1, do not retune on that holdout and call it validation. Diagnose losses, make a new version, and test it on a later untouched cohort.

## 9. Current decision

Use >10% pressure plus two-sell-confirmed flow exhaustion as the strict Run16 research candidate; retain >8% as the coverage challenger. Keep pullback/reclaim as a separately measured alternative route. Do not enable broad absorption or continuation-value exits. No route is approved for live execution until exact-size quote/slippage replay and out-of-sample validation are complete.
