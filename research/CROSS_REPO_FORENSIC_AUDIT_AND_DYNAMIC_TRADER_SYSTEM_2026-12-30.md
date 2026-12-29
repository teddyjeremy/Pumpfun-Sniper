# Cross-repository forensic research synthesis and dynamic trader system
**Version:** 1.0  
**Date:** 2026-12-30  
**Canonical strategy repository:** `teddyjeremy/Pumpfun-Sniper`  
**Mode:** deterministic, rule-based research and paper execution only  
**Status:** comprehensive research synthesis; strategy is not proven profitable and entry authorization remains blocked until executable evidence is approved.

> This document consolidates the evidence found in the related repositories and defines the next research system. It does not claim that every historical workflow artifact or every line of every commit has been independently re-executed. Commit histories were paginated to their end and repository trees/key research documents were inspected. Where an archive, workflow run, or dataset could not be independently reconstructed from the accessible repository evidence, the limitation is stated rather than filled with an assumption.

---

## 1. Scope and repository history audit

The repositories below are the relevant Solana/Pump.fun research line. Commit totals are from paginated GitHub commit-history responses, oldest to newest, not estimates from visible recent commits.

| Repository | Commits retrieved | First commit | Latest commit in retrieved history | Role in the project |
|---|---:|---|---|---|
| [Pumpfun-Sniper](https://github.com/teddyjeremy/Pumpfun-Sniper) | 1,463 | 2026-12-21 | 2026-12-29 | Current canonical research, replay, evidence contracts and strategy |
| [pumpfun-scalper](https://github.com/teddyjeremy/pumpfun-scalper) | 195 | 2026-11-23 | 2026-12-03 | Launch-sniper experiments, paper execution and exact-curve replay |
| [pumpfun-paper-trader](https://github.com/teddyjeremy/pumpfun-paper-trader) | 516 | 2026-11-04 | 2026-11-15 | Historical backtests, rule gates, fee-aware paper-trader architecture |
| [entry-and-exit](https://github.com/teddyjeremy/entry-and-exit) | 183 | 2026-11-11 | 2026-12-29 | Launch cohort research, price/flow reconstruction and later Helius coin research data |
| [scalping-bot](https://github.com/teddyjeremy/scalping-bot) | 641 | 2026-11-24 | 2026-11-25 | Historical collection, data-quality and November 1 research foundation |
| [chtrader](https://github.com/teddyjeremy/chtrader) | 243 | 2026-11-08 | 2026-12-29 | Earlier broad Solana program research, paper stream and strategy scaffold |

The separate `btc-okx-market` repository is not included in the Pump.fun strategy synthesis because its BTC/OKX research is a different market and execution problem.

### 1.1 Pumpfun-Sniper — chronological development

The history begins with the data collector on December 21. The early commits establish collection, launch detection, reserve reconstruction and first-ten-second analysis. The December 22–24 work expands into first-ten-second buyer choreography, atomic batches, wallet relationships, early pressure, sell shocks, pullback/reclaim, frozen holdouts and dynamic regime research. The December 25–26 work adds reserve-gap reconstruction, fee reconciliation, creator inventory, wallet history, participant profiles, dynamic exits, adaptive trailing and risk-budget experiments. December 27 is a major correction phase: creator identity is separated from mutable TradeEvent creator fields; transaction-final states, same-signature atomicity, chain ordering, signer evidence and transaction fee accounting are corrected. December 28 moves into the 10-second-to-5-minute entry window, exact reserve replay, hard-loss attribution, exit-trigger/fill gaps and dynamic strategy architecture. December 29 adds source-native wallet and market adapters, security evidence, cost evidence, official Pump SDK quote readiness, portfolio reservations and the cross-repository rulebooks.

Important history landmarks include:
- Initial collector: `fbf90f4f` (2026-12-21).
- Creator attribution, signer and migration corrections throughout December 27.
- Exact transaction-final reserve replay and causal fee integration on December 27.
- Entry timing and Run 13/15 replay audits on December 27–29.
- Integrated dynamic strategy pipeline: `cfcec91e` (2026-12-29).
- Current cross-repository trader rules and selective rulebook: commits `5a99a7fe` and `f2e44b0b` (2026-12-29).

The repo tree contains 565 tracked paths, including 66+ research/collection/replay workflows, a large analysis suite, test coverage, raw evidence contracts and strategy modules. The workflows are not all equivalent: some are collection/backfill jobs, some are manual replay, some are CI, and some have path-based push triggers. A documentation-only change should not be assumed to start collection, but changes to shared scripts can trigger data jobs. Check workflow path filters before editing collection or replay code.

### 1.2 pumpfun-scalper — launch-sniper development

The repository began on November 23 with a paper-mode engine and explicit acknowledgement that no profitable rule had yet been established. The first data and Lane K observer work followed on November 25. November 26 introduced the isolated launch sniper and Runs 1–5; November 27 added quality, wallet, latency and flow-gate comparisons; November 28 concentrated on exact curve replay, atomicity, canonical block order, reserve gaps and post-entry follow-through; November 29–December 3 focused on feed integrity, durable dispatch, recovery, executable simulation, four-lane paper integration and processed Helius transaction coverage.

The master history records Runs 1–17, with Run 15 failed/incomplete and later reprocessed. Runs 16 and 17 are complete observation runs. The central correction was that an observed signal or reserve mark is not the same thing as a possible transaction fill. A Solana transaction is atomic; intermediate inner events are not independent fill opportunities. Same-slot ambiguity, missing transaction indexes, reserve gaps, latency and quote availability materially changed replay results.

### 1.3 pumpfun-paper-trader — historical strategy and execution

The repository began November 4 and has 516 commits through November 15. It progressed from launch observation and rule gates to fee-aware exact-size quote preflight, wallet/creator evidence, durable paper positions, historical replay and portfolio accounting. The history also shows repeated recovery, decoder, pagination, Helius budget and report corrections. The historical profitability work distinguishes strict risk-cleared strategy trades from price-path proxies; this separation must remain.

### 1.4 entry-and-exit — historical launch cohorts

The repository has 183 commits from November 11 through December 29. The initial November 11 work is heavily concentrated in launch discovery and hourly cohort capture. The later December history includes repeated Helius coin research-data additions. The first-pass research record reports 1,614 launches observed and 389 deeply collected, with decoded buy/sell events, curve-state observations and unclassified wallet flows. Its strict impulse/pullback/reclaim hypothesis produced zero strict entries on the tested 389-launch cohort; the relaxed cohort was negative after illustrative costs. The data decoder also exposed a critical classification risk: balance deltas can include transfers, rent and unrelated movements, so decoded venue trade events must remain primary.

### 1.5 scalping-bot — data-collection foundation

The repository has 641 commits on November 24–25. The chronology is unusually dense because the collector was built, repaired, reset, extended and validated in one short period. It includes:
- Helius multi-key pacing and bounded retries;
- Hugging Face batch upload, checkpoint restore, readback and idempotent per-coin publishing;
- Pump and StonkFun/LaunchLab launch verification;
- Pump bonding-curve reserve decoding and quote-asset support;
- PumpSwap and Raydium CPMM migration/pool decoding;
- creator, developer, sniper, bot, bundle and wallet relationship heuristics;
- holder concentration, network/priority fee and venue/transfer-fee fields;
- failed-transaction capture, data quarantine, and explicit partial/complete states;
- November 1 historical replay, per-coin ledgers and ten-minute time-bucket coverage.

The November 1 rule lab explicitly states that the initial verified audit had zero globally verified research-ready coins. A later scan of only the first 60 ledger entries found ten transaction-complete ten-minute captures, but all ten still had `researchReady=false` because price, holder, liquidity or failed-transaction evidence was incomplete. That scan was not the entire dataset and must not be represented as a global total. The strongest candidate had 1,776 decoded events, 1,003 buys, 773 sells, 526 buyers, 384.95 SOL buys and 349.3202 SOL sells, but fee data was absent and the quote-denominated path had a 65.64% maximum drawdown. It was not a net-profit result.

### 1.6 chtrader — earlier broad Solana research

The repository has 243 commits from November 8 through December 29. It scans Pump bonding curves, PumpSwap, Raydium AMM/CPMM/CLMM, Meteora and Jupiter routes. Its own method warns that routed swaps can overlap direct venue activity, the early artifact covered only the final moments of October 31, and historical pool states, executable quotes, decimals, creator funding graphs and complete cost basis need enrichment.

The December 29 paper report is especially useful as a reality check: 243,000 input records, 11,851 parsed swap records, 2,710 swap-event records and 578 tokens with swaps. Its pullback/reclaim diagnostics opened 17 shadow trades: 3 wins, 14 losses, 17.65% win rate and -$3.163656 shadow PnL. **Zero strategy-eligible paper trades were opened** because creator-risk and bonding-curve exit verification remained blocked. The shadow trades were based on historical swap-price proxies, not executable bonding-curve fills. This is a negative research result, not a reason to relax the gates.

---

## 2. Consolidated evidence: what has and has not worked

### 2.1 First-buyer and first-non-creator entry — rejected

In `pumpfun-scalper`, the original first non-creator buy baseline was poor:
- Run 1: 8 closed, 2 wins / 6 losses, -$0.5773.
- Run 4: 301 trades, 126/175, -$17.8034.
- Run 5: 324 trades, 156/168, -$3.9356.
- Run 16: 295 trades, 117/178, -$20.4627.
- Run 17: 371 trades, 142/229, -$28.4820.

The -12% stop was a trigger, not a guaranteed maximum loss; the observed median stop-loss move in Run 16 was materially worse. Conclusion: **never enter merely because the first non-creator wallet buys.**

### 2.2 Multi-buyer confirmation — promising clue, not proven edge

Runs 2–3 reported:
- Same signal transaction with at least two distinct non-creator buyers: 124 trades, 68 wins / 56 losses, +$16.9331 reserve-mark PnL.
- Single-buyer cohort: 1,751 trades, 713 wins / 1,038 losses, -$126.0368 reserve-mark PnL.

Run 5 one-position multi-buyer lane: 94 trades, 78 wins / 16 losses, +$19.3576. These are meaningful exploratory differences, but they were counterfactual/reserve-mark or shadow results. Later execution corrections and fresh sessions weakened the claim. Run 16 exact-curve flow-gated replay was negative at 0.5s, 1.0s and 1.5s. Therefore multi-buyer confirmation remains a candidate feature, not an unconditional hard gate or proven alpha.

The correct interpretation is not “more buyers is always better.” A later breadth/concentration screen in Run 13 produced only six cases and negative mean reserve marks. Buyer count, buyer independence, buy size, buyer novelty, linked funding, persistence and price response must be evaluated together.

### 2.3 Generic three-transaction confirmation — rejected

The strict three-transaction sequence (multi-buyer signal, multi-buyer confirmation with 0.50 SOL gross buys and +5% within-transaction price movement, then a third positive-flow transaction) produced 24 exact-replay trades: 6 wins / 18 losses, -$3.1005, profit factor 0.3868. The generic act of waiting for a third transaction does not establish durable follow-through. Do not reintroduce it as a rule under a different name.

### 2.4 Launch age and repeated entries

A retrospective high-conviction V3 variant with <=10-second age and one entry per mint improved some earlier samples, but did not survive fresh validation: Run 16 V2 and V3 each had 2 wins / 10 losses and both lost. Later entries beyond 10 seconds were poor in the sniper sample, but the wider Pumpfun-Sniper research studies entry from 10 seconds to 5 minutes and finds no universal age edge. Use age as an eligibility constraint and state variable, not as proof of alpha. Never repeatedly re-enter a mint after a failed setup without a separately defined new setup and new evidence.

### 2.5 Wallet intelligence — context and veto evidence, not blind copying

Research across the repos covers:
- creator and deployer behaviour;
- creator previous launches and selling history;
- signer, fee payer and funding relationships;
- early buyer/seller behaviour;
- realized and unrealized wallet PnL;
- repeated synchronized funding, co-arrival, same-slot activity and wallet clusters;
- buyer novelty, wallet recurrence and sell lead/lag.

A first-loss wallet guard looked positive retrospectively, but did not survive a proper sequential prospective test. Wallet labels such as bot/sniper/insider/bundler are heuristics, not identity proof. Wallet history must be point-in-time and must exclude future trades. Wallet intelligence can lower confidence or veto clear distribution; it cannot create an entry by itself.

### 2.6 Creator attribution correction — mandatory

A critical audit found 121/121 suspicious creator-sell rows across 24 mints and 19 wallets were signed/fee-paid by the original launch creator even though the mutable TradeEvent creator field had changed. This means creator identity cannot be taken from a single mutable event field.

Persist separately:
1. immutable launch creator;
2. current creator field on the event;
3. fee-sharing/config creator;
4. transaction signer(s);
5. fee payer;
6. source and confidence for every attribution.

Use signed transaction and instruction/account-role evidence to classify creator flow. If attribution conflicts or cannot be resolved, abstain rather than count the sale as external.

### 2.7 Pressure-led entry families — best research candidate, still weak

The December 30 event-state comparison used Session 5 and Run 13, selecting the earliest qualifying state per mint/family. It marked exact reserve-chain states +1/+3/+5/+10 positions later, applying recorded protocol and creator fees. These are fee-adjusted reserve quote marks, not executable fills.

Buy-dominant positive-flow proxy:
- Session 5: 72 selected; +5 mean +230 bps, median -94 bps, positive 44.3%; +10 mean +128 bps, median -190 bps, positive 41.8%.
- Run 13: 209 selected; +5 mean +230 bps, median -179 bps, positive 42.0%; +10 mean +283 bps, median -178 bps, positive 38.9%.

Sell-present positive-flow was weaker. Negative-spot/positive-flow cohorts were too small (6 and 20) and medians stayed negative. All three families had negative median +1 marks. Therefore:
- buy-dominant positive flow is the least adverse candidate proxy;
- positive mean is right-tail sensitive;
- median and positive rate remain adverse;
- no family or threshold is promoted.

### 2.8 Post-sell absorption and creator sells — no standalone entry

A creator sell crossing alone is not a buy signal. Matched creator-sell analysis found that later successor states avoided some immediate sell impact, but median successor economics remained negative. Even buy→buy continuation after the crossing remained negative on median in both sessions. A genuine absorption setup needs a measured sell burst, post-sell low, ordered low-hold evidence, offsetting follow-on demand and improving price response per unit of net buy flow.

### 2.9 Exits — no fixed exit rule has earned promotion

Research tested fixed take-profit/stop-loss, trailing and adaptive exits, flow exhaustion, creator sells, short holds, time caps, continuation-value models and trigger-to-fill delays. Adaptive v3/v5/v6 variants on the same 54 candidates remained negative on mean net results; v6 did not improve the result. Flow-exhaustion samples looked attractive on some resolved-only subsets but had substantial unresolved coverage. Continuation-value exit did not outperform the flow-exhaustion baseline. Fixed 30/60/90-second timers and fixed percentage stops must not be treated as guaranteed loss limits or universal optimal exits.

Use thesis invalidation, structural failure, sell pressure, creator/early-wallet distribution and fresh executable exit quotes. If no valid exit is observed before the data window ends, mark the position unresolved/censored, not realized at the last mark.

### 2.10 Execution corrections that materially changed results

Mandatory replay principles from the sniper work:
- Aggregate all events within one Solana signature and use transaction-final state.
- Never fill between inner instructions of one atomic transaction.
- Never infer same-slot order across signatures without canonical block transaction ordering.
- Do not bridge disconnected reserve-chain components.
- Use exact integer reserve/fee arithmetic where supported.
- Include actual venue and creator fees, network and priority fees, slippage, impact, latency, failed attempts, no-fill risk and route/sellability.
- Distinguish trigger time from actual next possible fill time.
- Keep missing raw transaction metadata and unknown fee components visible.

The Run 14 atomicity correction changed one Puds example from +$0.04 to -$0.44 and changed a corrected 500ms lane from 21W/5L +$1.81 to 20W/6L +$1.33. This is why reserve marks and intermediate-event marks cannot be presented as realized strategy returns.

### 2.11 Fees and small-account economics

Fees are venue-, quote-asset-, creator- and time-dependent. Do not hard-code a single fee pair. Pump historical data commonly showed a 95 bps protocol plus 30 bps creator fee pair, but other fee pairs exist. Network transaction fees are not the same as the bot's incremental cost, and fee payer attribution does not automatically establish the strategy's own fee burden. Priority fees, account creation/rent, failed transactions, slippage and execution impact can dominate a small notional. At a $1 stake, even a few cents round trip is a large fraction of the position.

A trade must be evaluated using a size-specific buy quote and sell quote, not a chart target. The user's 1.7x desired outcome is an opportunity objective, not an expected return and not a reason to buy. The historical 1.5x-within-30-min screen is a retrospective label only and cannot be used as a live entry filter.

---

## 3. The dynamic deterministic trading system

This is a rule engine, not an AI decision-maker. It does not train itself, change thresholds based on recent wins, or learn from a trade while that trade is open. It uses versioned formulas, state machines and predeclared thresholds. New research may propose a version change; only an independently evaluated and explicitly approved version can replace the active one.

### 3.1 Decision outputs

Every mint at every decision timestamp receives exactly one state:
- `REJECT`: a verified hard disqualifier exists.
- `ABSTAIN`: required evidence is missing, stale, contradictory or not causally available.
- `WATCH`: eligible and a setup is forming, but confirmation is incomplete.
- `CANDIDATE`: a complete setup sequence has occurred and is awaiting execution economics.
- `PAPER_ENTER`: every evidence, safety, quote, net-utility and portfolio gate passes in the paper engine.
- `OPEN`: paper position is active.
- `EXIT_PENDING`: a thesis invalidation exists but a sell quote/fill has not yet been established.
- `CLOSED`: a simulated executable exit is confirmed.
- `UNRESOLVED`: observation ends, source data gaps, or no executable close is available.

Never collapse `ABSTAIN` into `REJECT`. Missing data is not evidence of danger, but it is also not permission to trade.

### 3.2 Gate 0 — eligible universe

For the primary Pump.fun curve strategy:
- exact mint, launch signature, launch time and curve identity verified;
- decision age <=300 seconds;
- market-cap context $5,000–$10,000, with timestamped SOL/USD conversion and explicit supply basis;
- minimum volume is a configured and documented value/window; if not configured or unavailable, abstain;
- exact quote mint and decimals known;
- active Pump bonding curve confirmed; migrated pools require a separate venue strategy and independent pool adapter;
- no entry after five minutes; tokens older than ten minutes are outside the research entry universe entirely.

These are universe constraints, not alpha.

### 3.3 Gate 1 — source integrity and causality

Hard block if any of the following fail:
- mint, curve, quote asset and reserve state are cross-checked and consistent;
- transaction signatures are unique and successful; failed transactions remain recorded separately;
- all same-signature trade events are aggregated; transaction-final reserve state is used;
- slot, transaction index, instruction/event index and source timestamp are preserved;
- same-slot cross-signature order is unknown unless canonical block ordering proves it;
- reserve state is continuous inside the selected component;
- no future feature, wallet history or security state leaks into the decision;
- data freshness is inside the configured maximum age;
- the required source stream coverage is complete for the relevant window.

A reserve gap, missing transaction index, conflicting decoder, unknown quote mint or stale feed is an abstention.

### 3.4 Gate 2 — security and sellability

This is a hard gate, not a weighted score:
- mint identity and token program verified;
- mint authority and freeze authority state decoded at the decision time;
- Token-2022 extensions and transfer restrictions inspected;
- metadata/update authority represented separately;
- curve/pool ownership and program identity verified;
- migration state explicitly known;
- if migrated, canonical pool and LP lock/burn/liquidity-control evidence verified by authoritative state or transaction proof;
- exact-size sell quote or equivalent supported sellability evidence exists;
- security evidence carries slot/time, decoder version, source, freshness and status.

States are `VERIFIED_PASS`, `VERIFIED_FAIL`, `UNKNOWN`, `STALE`, `CONFLICT`. Only pass proceeds. A bonding-curve account reference alone is not proof of safe mint authority or safe liquidity.

### 3.5 Gate 3 — creator and participant intelligence

Build an as-of-decision participant ledger:
- launch creator, current creator field, fee-sharing creator, signer and fee payer are separate;
- creator prior launches and prior sell behaviour are evaluated only from history already available at the decision time;
- early buyer and seller inventory, realized/unrealized PnL, time-to-sell and net flow are tracked;
- funding links require actual transfer evidence, signature and time; co-arrival and synchronized timing are weaker relationship clues;
- bot/sniper/insider/bundler tags remain confidence-scored heuristics;
- top-buyer/top-seller concentration is calculated on actual quote flow, not raw token amounts;
- repeated wallet clusters are not assumed to be one owner without direct evidence.

Hard veto on verified creator distribution that is accelerating into the candidate demand, or a verified linked-wallet distribution event that invalidates the thesis. Soft risk flags lower setup confidence; they must not become automatic identity claims. If launch creator attribution is unresolved, abstain.

### 3.6 Gate 4 — market state and regime

Compute deterministic features from exact ordered events and reserve states:
- age and curve progress;
- virtual and real reserves, reserve changes and price impact;
- rolling buy/sell count and quote volume over 1s, 3s, 5s, 10s, 15s, 30s and 60s;
- net external quote flow and buy/sell imbalance;
- unique buyers/sellers, new-buyer rate, repeat-buyer share and buyer concentration;
- largest trade and top-wallet share;
- price response per unit of net buying;
- realized short-window volatility, range, local high/low, drawdown and rebound;
- sell pressure normalized by available virtual/real reserve and executable depth;
- creator and early-wallet inventory changes;
- quote freshness, spread/impact, fee burden and execution latency.

Regime labels are deterministic and mutually exclusive:
1. `THIN`: insufficient event count/depth or unstable quotes.
2. `ACCUMULATION`: positive net flow, stable/ improving price response and broadening independent participation.
3. `IMPULSE`: positive flow and rising reserve price with efficient impact.
4. `DISTRIBUTION`: sell pressure or concentration rising, price response deteriorating.
5. `ABSORPTION`: measurable sell burst followed by a held low and renewed demand.
6. `PULLBACK`: a prior impulse has retraced without structural failure.
7. `RECLAIM`: price has reclaimed a defined pivot after a held higher low with renewed flow.
8. `EXHAUSTION`: buyers lose impact, sellers gain impact, or flow turns negative.
9. `BROKEN`: structural low/curve/route/security failure.

Do not force a regime label if evidence is ambiguous; return `UNKNOWN`.

### 3.7 Entry family A — independent-demand continuation (primary hypothesis)

This is the most defensible candidate family from the combined research, but it is not proven profitable.

Sequence:
1. A meaningful initiating external buy occurs on a verified curve state.
2. A later, strictly ordered buyer contributes additional non-dust demand. The second buyer must not be the creator or an obviously linked wallet. Distinct address alone does not prove independent ownership.
3. Updated recent-event net flow remains positive; recent buys exceed sells.
4. Net flow is material relative to post-event virtual SOL reserve and intended order size. Store numerator, denominator and normalized ratio. Do not promote the historical 2% exploratory threshold as a production cutoff.
5. Price/reserve response remains efficient: additional buying must still move the curve in the expected direction without disproportionate impact or deteriorating marginal response.
6. Creator/early-wallet distribution is not accelerating.
7. The next executable state remains fresh; do not chase an already extended move.
8. All security, sellability and net-utility gates pass.

A first buyer alone = `WATCH`, never entry. Two buyers alone = not sufficient. Generic three-transaction confirmation = rejected. A high raw buyer count = not sufficient.

### 3.8 Entry family B — post-sell absorption (secondary)

Require:
1. a measured sell burst relative to curve depth;
2. exact post-sell low and ordered reserve states;
3. the low holds across subsequent completed transactions;
4. follow-on external buying offsets a meaningful part of the sell pressure;
5. price response per unit of net buying improves;
6. creator/early-wallet selling is not accelerating;
7. the initiating seller/cluster does not continue distributing;
8. fresh buy and sell quotes are available and conservative net utility is positive.

A creator sell crossing, one positive successor event or a green candle is not absorption. Current evidence says this family is unproven and often incomplete.

### 3.9 Entry family C — pullback and reclaim (secondary)

Require:
1. a confirmed impulse before the pullback;
2. a measurable pullback from a causal local high;
3. a structural low forms and holds on the exact reserve chain;
4. the pivot is reclaimed in a later ordered transaction;
5. fresh positive external flow and buyer participation accompany the reclaim;
6. no creator/early-wallet distribution or reserve deterioration;
7. quote and net-utility gates pass.

Do not use a negative spot move plus positive flow as a substitute for a genuine reclaim. Previous strict pullback/reclaim tests produced zero strict entries or negative relaxed cohorts; keep this family separate and lower priority.

### 3.10 Dynamic score and confidence — never override hard gates

After Gates 0–3 pass, calculate a transparent score from independently reported feature families. Initial family weights are research configuration, not established alpha:
- flow/depth pressure: 25%;
- independent participation and buyer persistence: 20%;
- price/reserve response efficiency: 15%;
- wallet/creator quality: 15%;
- structural setup quality: 15%;
- execution quality and quote confidence: 10%.

Each family returns score, raw values, coverage and confidence. Missing data does not receive a neutral score; it causes abstention if the family is mandatory. Do not double-count correlated features (buyer count, unique wallets and breadth are related). Score can rank `WATCH` candidates but cannot waive a hard gate or authorize entry while the estimator approval registry is empty.

Thresholds must be frozen before a holdout. Regime adaptation means selecting among predeclared rules based on current observed state, not automatically optimizing cutoffs from recent outcomes.

### 3.11 Execution economics — mandatory entry authorization

For the exact intended stake:
- obtain size-specific buy quote and independent size-specific sell quote;
- use the actual fee schedule for the venue, creator and quote asset at the observation;
- include entry/exit venue and creator fees, network fee, priority fee, account/rent/ATA costs where incremental, slippage, price impact, latency, failure probability and no-fill risk;
- apply conservative adverse execution assumptions and a buffer;
- calculate net entry cost, net exit proceeds, net reward, net loss and net expected utility;
- require positive conservative net utility and a predeclared minimum net reward/risk ratio;
- if the required estimator or fee evidence is unapproved, return `ABSTAIN`.

Do not use reserve marks as executable PnL. Do not use fee estimates as exact fees. Do not assume a buy quote proves sellability.

### 3.12 Dynamic exit engine

No universal timer, fixed percentage stop or fixed take-profit is promoted. Exit is state/thesis driven.

Exit evaluation is position-bound and runs on every new verified state:
1. **Emergency:** security state fails, token becomes unsellable, canonical route disappears, liquidity/pool control breaks, or transaction/account reconciliation becomes unsafe. Attempt the safest supported paper exit and mark unresolved if no quote/fill exists.
2. **Structural invalidation:** the post-entry structural low breaks on an ordered reserve chain and selling confirms the break.
3. **Flow invalidation:** recent external net flow turns non-positive and persists across the configured complete windows; use position-bound sell quote.
4. **Distribution:** creator or early-wallet sell acceleration invalidates the original demand thesis.
5. **Impact deterioration:** additional buys stop producing positive price response while sell impact increases.
6. **Failed continuation:** the setup's required follow-through disappears before a valid extension; exit only when the frozen setup-specific invalidation condition is met.
7. **Hold:** if the thesis remains intact and no executable exit advantage exists, continue observing. Do not force an exit because a clock expired.

Every trigger stores trigger timestamp, source event, exact reserve state, decision price, quote timestamp, quote output, first possible fill state, actual modeled fill and costs. Trigger and fill are separate records. If the observation window ends first, mark `UNRESOLVED`; never book the last mark as realized PnL.

### 3.13 Portfolio and risk controller

- One position per mint.
- No averaging down, martingale or automatic re-entry after a loss.
- Reserve funds before entry; release only after confirmed paper close.
- Limit simultaneous exposure by configured capital and worst-case loss, not a fixed trade quota.
- Size is bounded by the smaller of configured notional and the amount whose conservative loss plus costs fits the portfolio risk budget.
- Maintain fee reserve separately from tradable equity.
- Daily/weekly loss controls disable new entries, never emergency exits.
- On uncertain transaction state, stale data, unresolved prior order or ledger mismatch, freeze new entries.
- Zero trades is a valid and expected result.

### 3.14 Why dynamic does not mean self-learning

The active strategy is deterministic and versioned. It can:
- classify market regime from current causal data;
- select a predeclared entry/exit family;
- adjust risk limits within approved bounds;
- abstain when confidence, coverage or execution quality is insufficient.

It cannot:
- train itself from its own PnL;
- change thresholds during a test;
- use future price paths, future wallet trades or future safety state;
- re-label failed rules as successful after seeing outcomes;
- promote a new rule without a frozen protocol and independent evaluation.

---

## 4. Data collection: next controlled research phase

The next phase is not another broad all-coin threshold sweep. It is a small, high-quality, auditable cohort designed to tell us which exact rules pass and what happened to every paper trade.

### 4.1 Collection objective and window

- Collect **30 minutes per selected coin** from verified launch time.
- Entry decision eligibility remains 0–300 seconds after launch.
- Continue recording after the entry window so every candidate and paper position has follow-through, exit and unresolved-state evidence.
- Do not use a 30-minute outcome to choose an entry retrospectively.
- Do not extend to one-hour capture for this phase.

### 4.2 Selection policy

Use a two-tier design:
1. **Discovery ledger:** preserve every discovered launch and its minimal identity/status, including no-trade and rejected launches. This prevents a shortlist from erasing the denominator.
2. **Deep 30-minute cohort:** select a small predeclared number of candidates using only information available at selection time. Include qualifying candidates, near-misses and controls. Never select only coins that later pump or survive.

Target a manageable daily cohort (for example, 5–10 deep captures), not hundreds of expensive full histories. The number is an operational capacity target, not a reason to weaken criteria. Every selected coin gets the same capture window and required stream set.

### 4.3 Required streams per coin

1. Launch identity: mint, launch signature/time, immutable creator, curve, program, quote mint, decimals.
2. Complete successful and failed transaction observations: signature, slot, block time, transaction index, instruction/event index, signer, fee payer, program IDs and raw provider reference.
3. Exact decoded trade events: side, wallet, token and quote amounts, exact event price, protocol/creator/venue/transfer fees and event provenance.
4. Curve/pool state: virtual and real reserves, price, curve progress, quote asset, migration and pool transitions.
5. Wallet activity: first-seen time, buys/sells, inventory, realized/unrealized PnL, funding edges, repeated participation and cohort confidence.
6. Creator/deployer activity: create account roles, prior launch/sell history where point-in-time available, creator inventory and sells.
7. Security state: mint/freeze authority, Token-2022 extensions, metadata authority, curve/pool ownership and migrated LP lock/burn evidence.
8. Market snapshots: price, market cap/FDV basis, volume, trade count, buyers/sellers, reserve depth, drawdown and volatility.
9. Execution evidence: exact-size buy and sell quote, fee schedule, impact, slippage, route, latency, priority fee and failed/no-fill evidence.
10. Coverage ledger: every time bucket, source page/cursor, gap, retry, duplicate and decoder version.

### 4.4 Time resolution and coverage

Preserve raw events. Derived snapshots should support 1-second decision features and 5-second reporting buckets. For every coin record:
- launch-to-30m requested and actual coverage;
- per-source event count and pagination exhaustion;
- gaps by interval, not just a boolean;
- missing fields and reasons;
- signature/event-key duplicate counts;
- raw-to-derived reconciliation;
- exact quote-asset and unit coverage.

No events in a bucket means zero activity only if the source coverage for that bucket is proven complete. Otherwise it is a gap.

### 4.5 Per-coin completion contract

A coin is `COMPLETE` only after:
- launch identity verified;
- 30-minute coverage complete or all gaps explicitly measured and accepted;
- transaction pagination exhausted to the window boundary;
- raw records and derived events reconcile;
- all stable event keys are unique;
- timestamps, mint, venue, quote asset, decimals and units validate;
- security and sellability states are explicitly pass/fail/unknown;
- fees and quote coverage are represented without fabricated zeros;
- upload/readback hashes, sizes and counts match.

Statuses: `COMPLETE`, `PARTIAL`, `METADATA_ONLY`, `INVALID`, `UNVERIFIED`. Partial data is never included as a complete strategy sample.

### 4.6 Per-coin paper decision ledger

Every decision timestamp writes:
- strategy version and rule-family version;
- market regime and raw features;
- Gate 0–3 statuses;
- score by feature family and coverage;
- WATCH/CANDIDATE/ABSTAIN/REJECT decision;
- exact reason codes;
- quote and cost evidence;
- portfolio state and capital reservation;
- paper entry/exit order lifecycle;
- trigger and fill timestamps;
- gross/net PnL and each cost component;
- MFE/MAE and unresolved status.

For every candidate that is not traded, keep its subsequent path. This lets us count losses avoided and winners missed, not just the wins in the paper ledger.

### 4.7 Research evaluation

For each frozen rule family and strategy version report:
- number discovered, deeply captured, complete, eligible, watched, candidate, entered, closed and unresolved;
- all rejection and abstention reason counts;
- net expectancy and profit factor using executable paper fills only;
- median, mean, p10, p5, worst trade and CVaR;
- win rate and payoff ratio;
- MFE, MAE, time-to-target and time-to-invalidation;
- fees and execution costs as share of gross gains;
- results by launch date/session, regime, age, market cap, venue and setup family;
- missed winners and avoided losers among non-entered candidates;
- confidence intervals and sample size.

Split chronologically. Freeze the strategy before the holdout. Do not tune on the holdout. Do not merge overlapping candidate families as if they were independent trades. Keep unresolved positions censored rather than silently dropping them.

### 4.8 Improvement loop

After the 30-minute cohort:
1. Compare every rule against its predeclared pass condition.
2. Identify whether failures came from signal quality, security, missing evidence, quote economics, latency, or exit logic.
3. Change only one logically isolated rule family at a time.
4. Record the reason and expected effect before replay.
5. Test on development data, then a new untouched cohort.
6. Promote only if net executable results improve without worsening tail risk, coverage or safety.
7. Preserve the prior version and all failed candidates.

No repeated parameter sweep. No threshold change merely because the latest few trades lost.

---

## 5. What I understand as the trader

The market is not rewarding the earliest possible buy. The first buyer is often just the first person willing to take risk; it may be an initiator, a bundled wallet, or future exit liquidity. A token needs demand that continues after the initiator, but raw buyer count is not enough: a crowd can arrive late, buyers can be linked, and volume can be dominated by one wallet.

The relevant question is whether **independent external demand is still moving the curve efficiently after costs**, while creator and early-wallet supply is not overwhelming it. That requires looking at who bought, how much quote they spent, whether they are actually independent, whether the reserve price responded, whether sellers are gaining impact, and whether the intended position can be exited at a real size-specific quote.

The curve is the market. A chart percentage is not a fill. A decoded event is not an order. A stop trigger is not a guaranteed loss limit. A positive reserve mark is not realized profit. A wallet label is not proof of identity. A missing event is not proof that nothing happened. A migrated pool is not the same execution venue as the bonding curve.

My current trader conclusion:
- **Primary hypothesis:** selective early demand continuation after meaningful independent follow-through, positive depth-normalized flow, efficient reserve response and no distribution.
- **Secondary hypotheses:** genuine post-sell absorption and structurally confirmed pullback/reclaim.
- **Hard vetoes:** security/sellability failure, unresolved identity or reserve chain, stale/missing quotes, creator/linked distribution, and negative conservative net economics.
- **Exit principle:** leave when the original demand/structure thesis fails and an executable exit exists; do not force a timer.
- **Portfolio principle:** one position per mint, risk-budgeted sizing, no forced trade quota, no averaging down.
- **Evidence status:** no strategy is currently proven profitable. The primary hypothesis is the best candidate to test, not an approved money-making system.

---

## 6. Existing implementation and approval boundary

The current repo already contains the integrated strategy contract and components:
- `analysis/integrated_rule_strategy.py`
- `analysis/integrated_rule_strategy_batch.py`
- market and wallet source adapters;
- regime experts/adaptation;
- security policy and evidence gate;
- execution-cost evidence and utility;
- portfolio reservations and durable position-event evidence.

The existing architecture is intentionally fail-closed. The independent net-utility estimator approval registry is empty. Therefore the system must not issue an authorized entry merely because a setup score is high. The next data phase should supply the missing evidence and validate the estimators, not bypass them.

Existing research documents remain the detailed primary sources:
- `research/INTEGRATED_RULE_BASED_SCALPING_STRATEGY_V1_2026-12-29.md`
- `research/SELECTIVE_COMPLEX_RULEBOOK_2026-12-30.md`
- `research/TRADER_OPERATING_RULES_CROSS_REPO_V1_2026-12-30.md`
- `research/EVENT_STATE_ENTRY_FAMILY_COMPARISON_2026-12-30.md`
- `research/CROSS_PROJECT_EXPERIMENT_EVIDENCE_REGISTER_2026-12-29.md`
- `research/INDEPENDENT_ESTIMATOR_APPROVAL_CHECKPOINT_13_2026-12-29.md`
- `research/P0_REPOSITORY_AND_DATA_COVERAGE_AUDIT_2026-12-28.md`

## 7. Explicit no-claims and no-actions

This synthesis does not claim:
- that all six repositories' every data artifact has been re-downloaded and independently replayed;
- that a positive reserve-mark cohort is executable profit;
- that a 1.7x target is likely or guaranteed;
- that bot/sniper/insider labels prove wallet ownership or intent;
- that the historical security records certify every token as safe;
- that the current strategy is approved for live trading.

No new Helius collection, RPC backfill, live transaction, wallet signing or strategy threshold sweep is part of this document. The next step is a controlled 30-minute-per-coin paper research cohort using the frozen deterministic rules above.


---

## 8. Second-pass raw-data and artifact audit (2026-12-30)

This section corrects the scope of the first synthesis. The repository trees contain substantially more raw data than the first pass described. In particular, `entry-and-exit` and `chtrader` contain multi-gigabyte / gigabyte-scale tracked JSONL archives. The first pass did not parse every raw record in those archives; the aggregate files below are the evidence actually inspected in this second pass.

### 8.1 Exact repository tree inventory

| Repository | Tree entries | Markdown/text docs | Data-like files | Tracked data bytes | Workflow files |
|---|---:|---:|---:|---:|---:|
| Pumpfun-Sniper | 566 | 205 | 9 | 20,693 | 78 |
| pumpfun-scalper | 253 | 26 | 1 | 328,788 | 15 |
| pumpfun-paper-trader | 268 | 20 | 10 | 383,827 | 23 |
| entry-and-exit | 5,404 | 3 | 4,204 | 2,510,899,929 | 1 |
| scalping-bot | 85 | 3 | 6 | 17,386 | 18 |
| chtrader | 109 | 4 | 82 | 1,514,076,396 | 3 |

All six recursive Git trees returned `truncated=false`. The `entry-and-exit` raw archive is approximately 2.51 GB and `chtrader` is approximately 1.51 GB. Tree inventory and aggregate report inspection do not equal complete row-by-row parsing of these raw archives. The large JSONL archives still require a reproducible local/streaming analysis pass before claiming every record was inspected.

### 8.2 entry-and-exit — actual November 10 00:00 UTC cohort

Inspected the committed `cohort-summary.json`, `analysis-summary.json`, `strategy-replay-summary.json` and per-coin replay CSV. This is a real complete one-hour historical cohort, not merely a README description.

Discovery denominator:
- 1,614 launches in the hour;
- 389 qualified and deeply collected;
- 1,225 rejected by the initial screen;
- the discovery screen required at least five buyers in the first ten seconds and capped bundle supply share at 20%, with invalid/missing bundle evidence kept out of deep collection.

Raw analysis:
- 158,844 raw records read;
- 92,685 unique transaction signatures;
- 56,094 curve-state events;
- 29,833 decoded buys and 26,011 decoded sells;
- 5,773 unclassified wallet flows;
- 3,182 unique wallets in decoded events;
- 66,159 duplicate records across mint and curve addresses were detected/removed;
- zero parser errors and zero failed transactions in the analysis output.

The replay summary is decisive:
- 389 coins replayed;
- 34 price-only confirmed setups without the mandatory three-window flow filter: 8 wins / 26 losses, gross mean -3.52%, gross median -10.73%; after an illustrative 4% haircut, mean -7.38%, median -14.30%;
- 25 of the 34 confirmed setups failed the three-window flow gate; the remaining 9 lacked three evaluable flow windows;
- all 25 evaluated flow candidates failed the minimum five distinct buyers across windows, at least one window's >3:1 buy/sell quote ratio, at least one window's minimum three unique buyers, and seller-count constraint; 23/25 also failed the <=72% largest-buyer share;
- zero official strategy trades passed.

The strict hypothesis was therefore not “profitable but too cautious.” It was **zero qualified entries** in this cohort. The 34 price-only trades were explicitly counterfactual, not official strategy trades. The 4% cost haircut was illustrative, not executable. The decoder did not decode Pump instruction bytes; it used token transfers and signed balance deltas. Native SOL balance deltas may include fees, tips, rent and unrelated transfers. The summary explicitly says no historical quote simulation, slippage, wallet clustering, realized PnL or final BUY decision was produced.

The configured historical entry rule was: 20% impulse, 10–40% pullback, 1% pivot reclaim, 1–2 second confirmation, three consecutive 2-second flow windows, each >3:1 buy/sell quote ratio, at least three unique buyers per window, at least five overall, sellers no more than half of buyers, largest buyer share <=72%, entry within 60 seconds. Exit parameters in that replay were -5% hard stop, trailing activation +10%, 40% giveback, profit-lock floors (at +10% lock +5%, +50% lock +15%, +100% lock +40%, +200% lock +80%) and 300-second max hold. These were research settings, not validated live rules.

### 8.3 chtrader — 243,000-record November 10 paper replay

Inspected the committed paper-trading report and raw signal examples. The report was generated 2026-12-29 from 73 source JSONL files (72 numbered ~20.9 MB chunks plus one additional file):
- 243,000 input records, zero malformed;
- 11,851 parsed swap records;
- 2,710 swap-event records;
- 578 tokens with swaps;
- 1,228 pullback/watch signals;
- 221 reclaim-pass candidates, 202 flow-pass candidates, 29 technical-pass candidates and 29 next-event confirmations;
- 17 shadow entries, all closed: 3 wins / 14 losses, 17.65% win rate, -$3.163656 shadow PnL;
- **zero official paper trades opened**.

The strategy used 20% impulse, 10–40% pullback, 1% reclaim, three consecutive 2-second windows with >3:1 buy/sell quote, >=3 unique buyers per window, >=5 distinct buyers overall, <=72% largest-buyer share, and <=50% sellers relative to buyers. Its illustrative fee assumptions were 1% per side venue fee, 0.5% per side slippage, and $0.001 network fee per side: $0.032 estimated round-trip cost on a $1 trade (3.2%). The report says these are approximations.

Crucial source limitations: prices and flow were reconstructed from parsed swap events, not one-second bonding-curve snapshots; same-second transaction order was unavailable; shadow fills bypassed creator, tax, reserve and exit-route checks; creator risk, curve reserves and executable exit impact were unknown. Official paper entries were blocked pending creator-risk and bonding-curve exit verification. Therefore the 17 shadow losses are a warning about the price/flow pattern, not a definitive executable Pump curve strategy PnL. The 243,000 records are useful historical raw evidence and should be retained; they must not be confused with 243,000 trades or 243,000 complete coin histories.

### 8.4 pumpfun-paper-trader — 746-token historical report

Inspected `data/helius/backtest-report.json`. The dataset contained 746 tokens, but only 167 had a price path; 409 lacked a price path and were excluded from PnL. The report warns that public lists over-weighted November 13–14 and coins still tracked by Gecko/GMGN.

The reported train/validation results:
- Unfiltered launch: validation 102 trades, 37.25% wins, +$0.01964 expectancy, +$2.0029 PnL; worst return -87.5%.
- Launch-snipe 1m/2x/15m: validation 77 trades, 40.26% wins, +$0.02882 expectancy, +$2.2193 PnL; worst return -81.04%.
- Strict rug: validation 24 trades, 45.83% wins, +$0.03732 expectancy, +$0.8958 PnL; worst return -78.36%.
- Five-minute momentum: validation 49 trades, 32.65% wins, -$0.00441 expectancy, -$0.2160 PnL; worst return -96.99%.
- Graduation: validation 36 trades, 27.78% wins, +$0.02626 expectancy, +$0.9454 PnL; worst return -78.36%.

The selected launch-snipe family used a light risk screen, not the later dynamic curve/creator/flow framework. It had 60 trades after portfolio concurrency in the holdout, +$1.8377 portfolio PnL and 17.54% max drawdown. Cost assumptions included 125 bps venue fee, 30 bps slippage floor, 15,000 lamports per transaction and rent. Copy trading was not selected because the wallet file lacked mint-level buy timestamps; only 3/61 wallets were copy-eligible. The results are promising historical price-path evidence, but the missing price paths, severe tail losses, selection bias and lack of executable bonding-curve quotes prevent direct promotion into the current strategy.

### 8.5 scalping-bot — November 1 collection reality

Inspected the actual `nov1_coin_readiness.csv` and source coverage manifest. The CSV has ten transaction-complete ten-minute captures marked research-incomplete plus two partial captures. The leading coin had 59/60 ten-second buckets and 1,776 trade events (1,003 buys, 773 sells, 526 buyers, 449 sellers, 384.95 SOL buys, 349.32 SOL sells, two creator sells, top buyer share 2.30%, max drawdown 65.64%). It lacked USD price, holder snapshots, locked-liquidity verification and failed-transaction history. The next nine records had only 0–27 observed buckets; one was a valid zero-activity control. Two additional captures had only one bucket and were partial. None was marked research-ready.

The source manifest covers November 1–23 as a target window, but the external Loopholetape source only had launch data for November 1–5 and documented a November 1 04:42–05:33 UTC recorder gap. Pumpdata's free endpoint began November 23, not November 1–22. External sampled features were explicitly not substitutes for our own raw 10-minute transaction archive. At the manifest timestamp, the primary archive reported `own_raw_coin_records_uploaded=0` and `full_backfill_started=false`; ten external supplement files were uploaded/readback verified, but those are not our own complete coin archives. This is the key collection-status distinction.

### 8.6 pumpfun-scalper — corrected executable simulation

Inspected the final corrected event-driven simulation report. Run 15 was incomplete: 47 closed, 36W/11L, +$3.842970, PF 2.0105, but is not a full-session result. Run 16: 10 closed, 1W/9L, -$0.373003, PF 0.2198. Run 17: 14 closed, 5W/9L, -$2.727459, PF 0.4042. Pooled 71-trade result is +$0.742508 only because the incomplete Run 15 is included. The two complete sessions together were 24 closed, 6W/18L, -$3.100462, PF 0.386765. Run 17 also had one pending stop exit with no eligible later-slot fill before capture ended; no forced liquidation was fabricated.

The final corrected replay recovered 103 missing Pump inner event-CPI trades (331 target-mint event-CPI events vs 228 log-decoded rows); the 19 apparent reserve-gap candidate paths became continuous after canonical slot/transaction/inner-instruction ordering. The corrected simulation workflow succeeded. This confirms the replay tape was materially improved, but it does not rescue the negative complete-session results.

### 8.7 Updated trader conclusions from the actual data

1. The strict 20% impulse + 10–40% pullback + reclaim + three-window buyer breadth/pressure pattern is **too restrictive in the November 10 one-hour cohort (zero official entries)** and the corresponding chtrader shadow implementation lost money on 17 proxy fills. Do not make it the universal primary entry system.
2. The older launch-snipe family had positive historical price-path expectancy on the 746-token dataset, but its extreme tail losses and incomplete price coverage mean it needs exact curve, creator and cost reconstruction before it can be trusted.
3. The multi-buyer sniper result was promising in early reserve-mark sessions, but corrected complete-session curve replay in Runs 16–17 was negative. It remains a conditional feature, not a standalone entry.
4. The best next research direction is a **family-based state machine**, not one rigid conjunction: (A) early independent-demand continuation, (B) post-sell absorption, (C) pullback/reclaim, with separate eligibility and exit rules. The system must retain rejected and missed candidates to measure opportunity cost.
5. The collector must not call a coin complete because transaction pagination is complete. A ten-minute/30-minute sample also needs full time-bucket coverage, market/curve state, security, creator, fee and exit quote evidence. Collection readiness is multidimensional.
6. Do not discard the large raw archives. Build reproducible streaming parsers and derived compact per-mint feature tables; avoid repeatedly downloading or parsing gigabytes for every experiment.

