# Full Trading Strategy V1 — Spot, Select, Enter, Execute, Exit, Replay

Status: strategy design contract; not a live-trading authorization  
Date: 2026-12-30  
Primary research candidate: Strict Pressure Continuation V1

## Purpose

Define one complete, deterministic, rule-based Pump.fun trading system. It must specify how coins are discovered, screened, selected, entered, sized, executed, managed, and exited. The replay must estimate executable outcomes rather than treating reserve marks as fills.

Labels used throughout:
- **TESTED**: directly exercised in existing repository replay or cohort analysis.
- **PROPOSED**: a concrete candidate rule that still requires controlled validation.
- **NOT OBSERVABLE YET**: the present dataset cannot establish the fact or execution outcome reliably.

The target is at least 3 winning trades per losing trade on resolved, realistically costed trades, while retaining a meaningful number of +50% opportunities. This is a research target, not a promise.

## 1. Discovery universe

**PROPOSED**
1. Subscribe to Pump.fun create and trade activity.
2. Create a candidate record at the first observed launch transaction; retain mint, launch signature, creator, bonding-curve account, slot, and local receive time.
3. Follow each mint for up to 30 minutes for research capture. The intended trading eligibility age is at most 5 minutes, but age is only enforceable when a verified launch slot/time is available.
4. Prefer the pre-migration Pump.fun bonding curve. If migrated, only consider a pool when pool identity, reserves, and liquidity state can be verified and the same execution quote model supports it.
5. Do not confuse first observed transaction with launch time.

**NOT OBSERVABLE YET**
- Current Parsed Streams collector records slot and local confirmed-notification receipt time; its own code documents that blockTime is null and exact chain-time transaction ordering is unavailable.
- Therefore do not enforce a five-minute age gate using local receipt time as if it were launch time.
- Same-slot ordering and transaction inclusion/priority cannot be reconstructed exactly from the current fields.

## 2. Coin eligibility funnel

The funnel separates hard safety/execution vetoes from soft ranking variables. Unknown evidence is not a pass.

### 2.1 Hard vetoes

**PROPOSED safety policy**
Reject a candidate when any of the following is verified:
- Mint/freeze authority or token-program extension state violates the approved policy.
- Bonding-curve or migrated-pool account cannot be identified and decoded.
- Liquidity/reserves are stale, inconsistent, or insufficient for the intended order size.
- Sellability cannot be verified or a test quote indicates the position cannot be exited.
- Creator or linked-wallet activity shows a verified high-risk control pattern under a separately documented rule.
- Token age exceeds 5 minutes, but only when launch time is verified.
- Migration occurs and no supported migrated-pool quote path is available.

Treat unknown/stale checks as **defer/reject for live execution**, but keep them in research data so we can measure how many candidates the rule excludes. Security evidence must be point-in-time and cite source, slot, and observation time. The existing `strategy/security-evidence-v1.schema.json` is an evidence schema, not a completed safety policy.

### 2.2 Market-cap and activity candidate band

**PROPOSED starting band, not a validated threshold**
- Initial market-cap research band: $5,000–$10,000.
- Record the exact source and valuation method. Do not combine SOL reserve value and token supply estimates without a consistent circulating-supply definition.
- Do not hard-code a minimum volume or buyer count yet.
- Record 2s, 5s, 10s, 30s, 60s, and 5m buy/sell counts, unique buyers, external net SOL, buy-size distribution, top-wallet share, creator net flow, and reserve movement.
- Replay alternative market-cap bands and activity cutoffs on development cohorts; freeze one configuration before a held-out cohort.

Reason: existing work has not shown that $5k–$10k, a universal buyer-count threshold, or a universal concentration threshold improves out-of-sample profitability. Run13 found a universal >=2 buyer + low-concentration gate damaged results; do not reintroduce it as a universal veto.

### 2.3 Early activity screen

**TESTED AS A COLLECTION ENRICHMENT RULE, NOT PROFITABILITY**
The repository's `strategy/collection-filter-v0.2.json` uses a 2-second decision:
- at least 5 successful buy transactions,
- at least 4 distinct buyers,
- at most 1 successful sell,
- exclude launch transaction,
- require matching mint token transfer and native outflow evidence.

It was measured on 1,373 reconstructed launches, retaining 58 (4.22%) in the tested candidate set. The file explicitly says this is research-only and makes no profitability claim. Use it to prioritize detailed data collection, not as a live buy condition until independently replayed.

The older `strategy/initial-10s-v1.json` baseline used 3 buys, 3 buyers, and at most 1 sell in 2 seconds, retaining 127/1,373 (9.25%). It is also research-only.

## 3. Opportunity scoring and selection

**PROPOSED**
- First apply hard vetoes.
- Among remaining coins, compute and store feature values at each decision point.
- Do not rank using future outcomes or retrospective top-k slices.
- For V1, do not add a buyer-count, top-buyer-share, creator-flow, or momentum gate to the frozen pressure entry. Existing ranking results were in-sample and tie-sensitive; they did not establish a stable live ranking.
- When more than three candidates signal simultaneously, admit candidates in chronological signal order, subject to execution feasibility and the three-position cap. Do not impose an arbitrary five-entry-per-30-minute limit.

## 4. Entry signal

**TESTED CANDIDATE — frozen Strict Pressure Continuation V1**
1. Use the earliest eligible chain component per mint.
2. Evaluate the decision at chain position 1.
3. Compute:

   `pressure_ratio = external_net_sol / (post_event_virtual_sol_reserves / 1e9)`

4. Enter only when `pressure_ratio > 0.10` (strictly greater, not >=).
5. One entry per mint.
6. Do not add other entry gates to this frozen signal while validating it.

Existing independent cohort evidence:
- Run16: 34 wins / 11 losses = 3.09:1.
- Independent cohort 1: 11 / 7 = 1.57:1.
- Independent cohort 2: 10 / 8 = 1.25:1.
- Combined: 55 / 26 = 2.12:1, before realistic execution reconstruction.
This does not meet the 3:1 target consistently. It is the best frozen candidate among the tested families, not a proven final strategy.

## 5. Position sizing and portfolio admission

**PROPOSED — must be replayed**
- Maximum 3 simultaneous open positions.
- Use a fixed notional per trade for the first clean comparison, with a configurable stake parameter; do not compound during strategy selection.
- Before admission, calculate the exact-size buy quote and estimated round-trip costs.
- Reject if the quoted output is zero, quote is stale, impact exceeds the tested cap, or the estimated worst-case loss exceeds the configured per-trade risk budget.
- Do not use a fixed SOL stake that exceeds the curve's executable depth.
- Run separate size ladders (for example 0.01, 0.02, 0.05, 0.10 SOL where supported by the data and account balance) and report the maximum viable size per candidate. These are test sizes, not a recommendation to deploy that capital.
- When three positions are open, skip new signals until a slot is free. Record blocked signals and their eventual outcomes for missed-opportunity analysis, but never use those future outcomes to change admission order.

## 6. Buy execution model

A reserve-price mark is not a fill. For each entry, replay:

1. Signal observation time/slot.
2. Decision and submission delay scenarios.
3. The state immediately before the hypothetical transaction, using exact chain order if available.
4. The protocol-accurate Pump.fun buy quote for the intended SOL size, including fee treatment and integer rounding.
5. Expected token output, effective entry price, price impact versus pre-trade spot, protocol/creator fee, base fee, priority fee, and rent/account costs where applicable.
6. Quote age and reserve movement between quote and assumed inclusion.
7. Failure/no-fill scenario separately from successful fill.

**Execution scenarios**
- Best case: next executable state with zero added delay (optimistic bound only).
- Base case: measured or explicitly parameterized delay, with state advanced to the first eligible post-delay event.
- Stress: longer delay, adverse reserve movement, priority fee increase, and failed transaction/no-fill.
Do not assign a fill at the signal's theoretical price if the next state has moved.

## 7. Exit and position management

### 7.1 Primary frozen exit

**TESTED CANDIDATE**
After entry, scan subsequent decision positions in chronological order. Exit at the first position where all are true:
- `recent_5_event_external_count == 5`
- `recent_5_event_external_net_sol <= 0`
- `recent_5_event_external_sell_count >= 2`
- exact corresponding chain state exists.

If no qualifying exit appears before capture ends, label the position unresolved. Never silently force a win, loss, or fill.

### 7.2 Additional protective exits

**PROPOSED, not yet validated**
These must be tested as separate V2 variants, not silently added to the frozen V1 replay:
- Security invalidation: exit if a previously passing critical security state changes to fail.
- Liquidity/sellability invalidation: exit if a fresh exact-size sell quote is unavailable or below the permitted execution threshold.
- Maximum holding time: compare explicit time limits (e.g. 30s, 60s, 120s, 300s) on development data; choose one only before holdout.
- Hard loss protection: simulate trigger and actual executable fill separately, including gap-through and no-fill. Never book at trigger price.
- Profit-taking/trailing: test partial exits and trailing rules against the same entry set; report winners clipped and losses avoided.

Do not bolt on untested stop-loss or take-profit percentages and call them proven.

## 8. Realistic sell execution and slippage replay

For every exit, calculate the sell quote for the actual token quantity held, not a generic spot-price percentage.

### 8.1 Curve/pool quote
- Decode the correct program state and fee configuration for the exact protocol version and slot.
- Use the protocol's integer arithmetic and rounding rules.
- For a bonding curve, derive token output/input from the virtual reserves and actual fee rules used by the on-chain instruction.
- For a migrated pool, use that pool's actual invariant and fee configuration. Never reuse bonding-curve math for a different pool.
- Include protocol and creator fees on the correct side and in the correct order.

### 8.2 Slippage and latency
For each size and latency scenario, compare:
- signal-time spot,
- signal-time executable quote,
- post-delay executable quote,
- actual/reconstructed fill if available.

Report:
- buy and sell price impact,
- quote-to-fill adverse movement,
- total slippage in bps,
- fee bps and absolute fee,
- network/priority costs,
- failed transaction cost,
- no-fill count,
- gap-through loss,
- net return after every cost.

Current reserve replay uses constant-product reserve quotes, recorded per-record `fee_bps`, fee-adjusted entry quote, and 65,000 lamports network fee per side. It does **not** model measured SDK quotes, priority fees, actual signed fills, delay, failed bot transactions, or gap-through. Its results must be labelled reserve-quote proxy only.

### 8.3 Data limitation and collection changes needed
The current Parsed Streams collector has `includeFailed: false`, records local notification receipt time, and documents `blockTime` as null. It does not supply exact transaction index ordering. Therefore:
- current raw data cannot calibrate failed transaction rates for our hypothetical bot;
- cannot precisely infer submission-to-inclusion latency;
- cannot claim exact same-slot ordering;
- cannot claim actual fill/slippage for an unsubmitted hypothetical order.

To improve realism, add targeted archival/transaction retrieval for candidate and execution slots, retain full transaction metadata and balance deltas, capture the program state/fee configuration at quote and execution slots, and run exact-size quote calculations through the same program logic/SDK version as the intended bot. If the historical RPC source cannot return a fact, label it unavailable and run sensitivity scenarios.

## 9. Replay protocol

1. Build candidate universe from every observed launch, including rejected candidates.
2. Apply discovery, security, age, market-cap, activity, and execution screens using only information available at that time.
3. Generate entries only from the frozen pressure signal.
4. Process signals chronologically with max three concurrent positions.
5. Simulate exact-size buys, fees, delays, fills, and failures.
6. Track each open position until the exit condition, protective exit, timeout, or capture end.
7. Simulate exact-size sells and all exit costs.
8. Keep unresolved, failed, and no-fill trades separate from resolved wins/losses.
9. Report both per-trade and portfolio-level performance.
10. Compare blocked/rejected candidates with their later outcomes to quantify winners missed and losses avoided.
11. Evaluate each proposed threshold on development cohorts only; freeze settings before the next untouched cohort.
12. Never tune the holdout cohort after seeing its results.

## 10. Required report

Every replay must publish:
- raw launches, eligible candidates, each rejection reason, and unknown/stale checks;
- candidate-to-entry conversion and entries by minute/age/market-cap band;
- buys submitted, buys filled, buys failed, no-fills;
- sells triggered, sells filled, sells failed, unresolved;
- win/loss count and ratio after realistic costs;
- net PnL, mean, median, P10, worst trade, CVaR10, max drawdown;
- +20%, +30%, +40%, +50% winners retained;
- profitable opportunities missed by every screen, and losses avoided;
- impact/slippage distributions by order size and latency;
- fees, priority fees, network costs, rent, and failed transaction costs;
- max-three portfolio results and blocked-signal counterfactuals;
- sensitivity by size, latency, fee and adverse movement;
- exact data coverage, timestamp/ordering limitations, and unresolved reasons.

## 11. Implementation status (2026-12-30)

### Implemented in repository
- `analysis/full_execution_replay.py`: strict-pressure candidate extraction, one earliest component per mint, exact-size constant-product buy and sell calculations using the reserve state at the assumed fill position, per-fill fee schedule, explicit adverse output haircut on both sides, event-count entry/exit delay scenarios, deterministic failed-attempt retry delays and extra network-fee charges, max-three slot-level admission, unresolved/no-quote accounting, and +20/+30/+40/+50% reporting.
- `tests/test_full_execution_replay.py`: tests for size-dependent quotes, fee effects, slippage haircut, network-fee deduction, capacity, and unresolved positions.
- `.github/workflows/full-strategy-execution-replay.yml`: manual workflow that downloads a raw artifact, builds the causal paired dataset, tests the replay, and runs the scenario grid.
- `.github/workflows/validate-full-execution-replay.yml`: CI test workflow.

### Important realism boundary
The replay is materially more realistic than the old reserve-mark result, but it is still not a historical actual-fill replay. It reconstructs a size-dependent constant-product quote from the next observed reserve state and applies explicit slippage haircuts. Event-count delay is not measured wall-clock inclusion latency. The historical archive cannot establish hypothetical bot transaction failures, priority-fee inclusion, exact same-slot cross-mint order, or signed fills. Those remain explicit limitations, not silently assumed facts.

### Next implementation order
1. Run CI and fix any test or syntax failures.
2. Run the execution replay on both already identified independent raw cohorts (artifact IDs `18183172109` and `18179381228`) and compare the no-delay/zero-haircut baseline with delay and slippage grids.
3. Add archival exact-slot Pump SDK quote observations for candidate states, with account bytes and quote context, then reconcile the reconstructed curve math against the official SDK. Current live read-only quote harness cannot retroactively quote every old slot.
4. Add measured bot submission/inclusion/failure telemetry or a clearly labelled failure-probability sensitivity model. Do not claim failed-transaction rates are historical when no hypothetical bot transaction existed.
5. Implement point-in-time market-cap, age, volume and security screen replay. The $5k–$10k band, five-minute age limit, volume threshold and liquidity cutoff remain unvalidated.
6. Only after those components are joined should we call it a full realistic strategy replay or consider live execution.

The strategy is not ready for live execution until the complete replay passes the target with realistic costs and the data-quality gaps above are addressed.
