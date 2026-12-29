# Integrated Rule-Based Pump.fun Scalping Strategy — v1

**Date:** 2026-12-29  
**Status:** canonical strategy specification; research/paper only; NOT approved for live execution  
**Destination:** `teddyjeremy/Pumpfun-Sniper`  
**Purpose:** combine the strongest reusable findings from `entry-and-exit`, `scalping-bot`, `pumpfun-paper-trader`, `pumpfun-scalper`, and the current Pumpfun-Sniper research into one deterministic, causal, selective strategy.

> **Truth in labelling:** this document defines a complete rule-based decision system and its research hypotheses. It does not claim that the integrated policy is profitable. No entry/exit provider is approved for live use. Until independent replay demonstrates positive conservative net utility, the only permitted output is research decisions / paper shadow decisions / abstention.

---

## 1. Strategy objective and non-negotiable principles

The objective is to identify a small subset of launches where participant behaviour, market structure, security, and executable liquidity jointly support a positive conservative net outcome. Trade count is not an objective. Five opportunities in an hour is an acceptable example, not a target; zero is better than a weak trade.

The strategy is deterministic and rule-based. It does not use opaque AI decisions, self-learning in production, or future information. Features may be statistically calibrated offline, but every decision must be reproducible from a frozen model version and the evidence available at that decision time.

### Non-negotiable principles

1. **Selective, not exhaustive:** screen the full launch universe, but only trade the rare subset that passes every mandatory gate.
2. **Causal point-in-time:** every wallet, creator, market, security, quote and portfolio feature is computed only from evidence available by the decision timestamp and chain position.
3. **Unknown is not zero:** missing, stale, contradictory, partial or un-attributed evidence is UNKNOWN. Unknown mandatory evidence means ABSTAIN, not pass.
4. **Evidence before score:** hard security, identity, sellability, execution, data-integrity and portfolio gates cannot be overridden by a high score.
5. **Executable economics:** distinguish reserve marks, historical candle marks, simulated quotes, executable quotes and actual fills. Never report one as another.
6. **Full costs:** include protocol and creator fees, network and priority fees, rent/capital lock, quote impact, slippage, latency, failed/blocked transactions and adverse fill gaps.
7. **No fixed holding timer:** no forced exit because a clock elapsed. Holding duration is an observed consequence of the event-driven exit. Incomplete post-entry paths remain unresolved.
8. **No arbitrary threshold hunting:** freeze a hypothesis before its confirmation archive; change rules only on training data; require a new untouched holdout after any change.
9. **No single-feature mythology:** first buy, buyer count, positive flow, wallet label, creator sell count, HHI, impulse or trailing stop are not standalone edges.
10. **Portfolio-aware:** evaluate net utility, downside, occupancy, correlation and concurrent risk, not only per-token win rate.
11. **No lookahead or survivorship filtering:** include failed, dead, untracked, migrated, unpriced and unresolved launches in funnel/coverage reporting.
12. **No live signing or money movement:** this specification does not authorize signing, custody, real-money execution or deployment.

## 2. Reusable evidence and what it actually supports

| Source project | Reuse | Evidence status / restriction |
|---|---|---|
| `entry-and-exit` | impulse/pullback/reclaim feature definitions, rolling flow windows, buyer/seller and concentration diagnostics, decoder caveats | Its strict official strategy generated zero entries; relaxed counterfactual was negative after illustrative costs. Do not copy its numeric thresholds as approved rules. |
| `scalping-bot` | raw transaction/event schema, Pump/PumpSwap/LaunchLab/Raydium event separation, creator vs fee-payer identity, quote-aware reserves, wallet/holder snapshots, resumable coverage | Primarily collector infrastructure. Nov-1 lab had zero research-ready records at initial audit; proposed strategy ideas were not proven. |
| `pumpfun-paper-trader` | creator/rug filters as hypotheses, fee/rent accounting, exit state machine, migration lifecycle, portfolio controls | Positive candle-path holdout was survival/coverage biased (409/746 missing paths); not execution-grade evidence. |
| `pumpfun-scalper` | baseline failures, multi-buyer and net-flow experiments, reserve-normalized flow, sell/buy acceleration, anti-chase and post-entry diagnostics | Several positive observations were small, counterfactual or outcome-selected. Re-test only with a new mechanism and independent data. |
| Current `Pumpfun-Sniper` | causal reserve-chain replay, dynamic regimes, wallet/creator point-in-time history, security evidence contracts, typed quote evidence, selective entry, dynamic exits, durable portfolio architecture | Best canonical implementation location. Still no validated profitable execution-grade strategy; approval registries remain empty. |

### Prior findings to preserve as constraints

- First external buy / first buy is not a standalone entry signal.
- Broad buyer count and high breadth do not establish quality; high breadth sometimes performed poorly.
- Concentration is a risk descriptor, not a universal reject threshold. Distinguish wallet concentration from beneficial-owner concentration.
- Creator sell count alone is invalid. Creator identity must be anchored to the earliest create TradeEvent and point-in-time creator-field transitions must be handled correctly.
- A recurring wallet cluster or same-slot multi-wallet arrival is not proof of common ownership or an edge. A reported repeated three-wallet co-arrival pattern was followed by lower next observed reserve price on all nine observed launches; atomic-batch attractiveness disappeared with a 100ms delay.
- Broad external buys were negative in fixed-$1 curve replay. The 2% reserve-normalized flow candidate remains exploratory and must be independently confirmed.
- A 250ms sell-burst followed by positive flow looked better as a spot-path screen, but did not survive a simplified 2.5% round-trip cost haircut.
- >5% early extension from first observed mark by 3 seconds was associated with worse later marks in prior scalper research. Use as an anti-chase research feature, not a universal fixed veto until independently validated.
- Dynamic exit comparisons have substantial unresolved coverage and policy-dependent tail outcomes. No hard-loss, trailing or flow exit is promoted as optimal.
- Continuation-value model was trained on only 41 launches; wallet augmentation had low support and worse diagnostics. Do not use it as a live exit estimator.
- Historical paper-trader profitability is biased by missing token paths and tracking/survival selection.
- **New Run 52527353823 breadth/concentration audit:** Session5 training learned a top-buyer-share median of 1.0 among 41 reserve-normalized pressure candidates. Run13 pressure-only selected 103/321 mints (all 103 had first-successor marks), mean +170.85 bps and median +145.58 bps, but the archive was previously inspected and outcomes are reserve-quote proxies. Adding >=2 buyers plus low concentration selected only 6/321 and lost on mean (-111.49 bps), median (-252.83 bps) and positive rate (33.3%). Therefore no universal buyer-count or low-concentration gate is justified; keep breadth/concentration contextual and prioritize richer wallet-history/price-response interactions. See [audit report](BREADTH_CONCENTRATION_AUDIT_RUN_52527353823_2026-12-29.md).
- A reserve state is not globally ordered merely because slot or receipt time is known. Use exact chain links and transaction/instruction coordinates where verified.

## 3. Strategy state machine

Each mint moves through explicit states. Transitions are append-only decision events; a later state never rewrites what was known earlier.

```text
DISCOVERED
  -> DATA_VALIDATING
  -> SECURITY_AND_MARKET_ELIGIBLE
  -> INTELLIGENCE_BUILDING
  -> REGIME_CLASSIFIED
  -> WATCH / REJECT / ABSTAIN
  -> ENTRY_READY
  -> RESERVED (paper portfolio capacity only)
  -> ENTRY_FILLED (only with verified fill evidence)
  -> POSITION_OPEN
  -> EXIT_TRIGGERED
  -> EXIT_FILLED (only with verified close evidence)
  -> CLOSED

Any mandatory failure -> REJECT
Any required unknown/stale/contradictory evidence -> ABSTAIN
No confirmed entry fill -> never create an open position
No confirmed close -> never release position exposure
```

The engine may revisit WATCH as new causal events arrive. REJECT is terminal for the current launch decision policy unless a new, explicitly versioned policy permits re-evaluation; it must not silently re-enter based on a later favourable mark. ABSTAIN may be retried only when the missing evidence becomes available and remains timely.

## 4. Layer A — launch universe, age and market candidate screen

This is a **candidate screen**, never an entry signal.

### A1. Launch identity and age
- Verify the canonical mint, create event, launch timestamp, launch slot and Pump bonding-curve or supported pool identity.
- Compute age from trustworthy launch and decision timestamps; do not infer age from first collector receipt.
- Current research screen: maximum launch age **300,000 ms (5 minutes)**. Missing or contradictory launch time => ABSTAIN; beyond the window => REJECT for new entry.
- Keep launch time, transaction block time, slot, transaction index, instruction index, inner instruction and event index separately. Do not substitute slot for a missing transaction index.

### A2. Market-cap and volume band
- Initial research candidate band: **$5,000–$10,000 market cap**, using point-in-time quote conversion with source and timestamp.
- Market cap outside the band => WATCH / not eligible under this candidate policy; missing conversion => ABSTAIN.
- Volume must be above a configurable, pre-registered minimum chosen from training evidence. No minimum volume number is approved in this document; do not invent one or silently default it.
- Track volume since launch and rolling 30-second volume separately. Distinguish native quote volume from USD-converted volume.
- Reject fabricated volume assumptions: wash-like self-trading, creator/associated-wallet recycling, repeated same-wallet round trips and concentrated volume must be flagged for later gates.

### A3. Quote asset and venue
- Native-SOL strategy features require a verified SOL quote mint and correct decimals.
- Non-SOL quote pairs are retained as separate cohorts with native quote units. Never label their quote reserves/flow as SOL.
- Support pre-migration Pump bonding curve and migrated PumpSwap only when the venue, pool, reserves, fee schedule and quote path are decoded and verified.
- Unknown venue, ambiguous pool linkage or unsupported instruction version => ABSTAIN.

## 5. Layer B — security, token control and liquidity integrity (hard gates)

The current conservative security policy is intentionally fail-closed. Security contract validity is not security clearance.

### B1. Mint and token authorities
- Decode the correct SPL Token or Token-2022 mint layout and program owner.
- Verify mint authority and freeze authority state at the decision slot.
- Decode all Token-2022 extensions; explicitly classify transfer fees, permanent delegate, transfer hook, pausable/default-frozen and every unsupported extension.
- Verify Metaplex Metadata PDA ownership, derivation, embedded mint and mutability when relevant; do not treat Token-2022 metadata as proof of legacy Metaplex state.
- Unsupported extension or incomplete decoder => ABSTAIN. Known unacceptable authority/control state => REJECT under the frozen security policy.

### B2. Bonding curve / liquidity / migration
- Verify Pump curve PDA and complete account layout against a pinned program IDL/version.
- For pre-migration tokens, verify curve linkage and reserve state; do not invent LP-lock requirements for protocol-controlled curve reserves.
- For migrated pools, verify migration transaction, pool identity, LP mint/supply, token accounts, authority, burn/lock program, withdrawal restrictions and full supply reconciliation.
- A key-controlled LP authority is not a verified lock. Unknown beneficial owner remains unknown.
- Do not infer a lock from a burn event alone if current supply does not reconcile.
- Migration is a venue transition, not an automatic sell instruction. Re-resolve the new venue and obtain a fresh size-specific quote; otherwise ABSTAIN from new action and preserve position state.

### B3. Sellability
- Require a fresh, supported, size-specific sell simulation/quote for the exact mint, amount, quote asset, route and decision timestamp.
- Check transfer restrictions, freeze/authority status, pool/curve state, route availability, minimum output and price impact.
- Unknown sellability => ABSTAIN. Do not assume that a buy quote implies sellability.

## 6. Layer C — evidence integrity and market microstructure

Before calculating a signal, validate the data that supports it.

### C1. Event normalization
Preserve raw transaction, decoded protocol event, reserve transition, wallet balance delta and inferred label as distinct evidence classes. Every derived event stores source, decoder version, raw signature, mint, quote mint, slot, transaction/instruction coordinates, event time, receipt time and confidence.

Do not count generic transfers as Pump buys/sells unless the instruction/event semantics prove it. Wallet SOL balance deltas may include rent, tips, fees and unrelated movements. Creator fee payer, launch creator, current TradeEvent creator and user/signer are separate fields.

### C2. Ordering and chain continuity
- Build reserve chains only from exact state continuity (prior post-state equals next pre-state) and verified event identity.
- Same-slot events without transaction/instruction ordering remain ambiguous; do not impose receipt order.
- Detect gaps, duplicate signatures, duplicate event IDs, conflicting reserve states, out-of-order arrival and reconnect gaps.
- Use event-time windows only where canonical ordering is established. Otherwise widen uncertainty or ABSTAIN.
- Do not bridge reserve gaps by interpolation. Do not score a discontinuous component as a continuous executable path.

### C3. Data-health score (not an alpha score)
Track per-decision completeness: event coverage, reserve continuity, identity attribution, quote freshness, fee schedule, holder snapshot age, price conversion provenance, RPC/stream gaps, transaction metadata coverage and clock/receipt latency. A missing critical dimension blocks; noncritical partial coverage widens uncertainty. Report all coverage denominators.

### C4. Manipulation and volume quality diagnostics
Candidate features:
- creator/fee-payer/launch-associated flow share;
- wallet round-trip and self-cross patterns;
- repeated small wash-like transactions;
- unusually high volume per unique independent buyer;
- same-slot/bundled activity and funding-network overlap;
- buy/sell recycling across linked wallets;
- transaction failure and revert rates;
- event bursts inconsistent with reserve movement;
- market-cap/volume conversion inconsistencies.

These are evidence flags, not proof of manipulation. They may reduce confidence or trigger manual/strict review; do not assert common ownership from co-arrival alone.

## 7. Layer D — longitudinal wallet intelligence

Wallet intelligence is a first-class feature family, but no current wallet score is an approved entry veto or positive edge.

### D1. Point-in-time wallet profile
For each wallet, build a versioned profile from launches completed before the decision:
- prior launch count, observation count and history age;
- entry timing distribution relative to launch and curve progress;
- buy/sell sizing distribution and size relative to available virtual SOL depth;
- repeated buys, scaling, partial exits, re-entry and holding-duration distribution;
- realized net return only when executable chronological entry/exit paths and costs are supported;
- win/loss size, median, lower tail, CVaR and drawdown, not just win rate;
- early selling frequency, sell-into-demand behaviour and response to drawdowns;
- performance by regime (impulse, absorption, distribution, exhaustion);
- transaction inclusion/latency and execution gap only where exact evidence exists;
- failed/blocked transaction history where captured;
- sample size, recency, missingness and confidence.

### D2. Shrinkage and cold-start
- Never rank a wallet by a handful of wins or gross SOL volume.
- Shrink sparse wallet estimates toward a population/regime prior; expose posterior uncertainty and effective sample size.
- Separate known-history, cold-start and unknown wallets. Unknown is not bad; it simply supplies no positive intelligence.
- Decay stale history and detect behavioural drift. A historically strong wallet can change behaviour.
- Prevent leakage: a wallet's future launches, later funding links, later realised PnL and later role labels cannot influence earlier decisions.

### D3. Wallet cohorts and relationship graph
Create a time-aware graph with nodes for wallets, launches, mints, creators, fee payers and transactions. Edge types include direct SOL funding, token transfers, creator/deployer relation, buys/sells, repeated co-arrival, sequential participation and same-slot activity.

Every edge stores timestamp/chain position, direction, evidence source, confidence, direct-vs-inferred status and first-seen time. Distinguish:
- direct on-chain funding/transfer evidence;
- repeated behavioural correlation;
- same-slot co-occurrence;
- inferred cluster membership.

No cluster label proves common beneficial ownership. Use cluster-level concentration bounds: (a) raw wallet-level distribution, (b) confirmed-linked grouping, and (c) conservative possible-link sensitivity. Do not silently merge uncertain wallets.

### D4. Wallet-to-strategy experiments
Test incremental contribution, not standalone ranking:
1. market-only baseline;
2. wallet-history-only;
3. market + wallet;
4. known-wallet vs cold-start vs unknown cohorts;
5. individual wallet vs relationship graph;
6. recent vs older performance;
7. wallet features for entry timing vs exit behaviour.

The wallet layer only contributes to entry if it improves out-of-sample conservative net utility and coverage without relying on future information. Current research did not establish this yet.

## 8. Layer E — creator, deployer and supply-overhang intelligence

Creator analysis must not collapse to a boolean creator-sold flag.

### E1. Identity semantics
- Anchor launch creator to the creator field on the earliest create TradeEvent.
- Keep launch creator, current event creator, fee payer, transaction signer, user and deployer as separate fields.
- Build point-in-time creator identity set from launch creator plus creator identities observed no later than the decision event.
- Recompute creator-related and external flow after identity correction. The Session5 audit showed that 121 creator-signed sells could be misclassified as external under a naive current-event-creator comparison.
- Unknown creator identity => creator-related flow coverage incomplete; never silently classify it as external.

### E2. Creator history
Measure prior launches, spacing, completion/migration, abandoned launches, distribution patterns, creator inventory, prior sell timing/size, outcomes with complete paths, funding relationships and behaviour across regimes. Shrink estimates for sparse history and retain false-link uncertainty.

### E3. Inventory and supply overhang
Track creator and associated wallets' known token inventory and net distribution, not only transaction counts:
- creator/linked-wallet token balance before and after each sell;
- cumulative share of known initial allocation distributed;
- sales relative to external buy demand and virtual SOL depth;
- whether creator-associated wallets sell into each new demand burst;
- concentration of remaining known supply;
- early buyers turning into sellers;
- unknown/unattributed supply share.

If inventory cannot be reconstructed, label overhang unknown. A creator sell is not automatically fatal: size, inventory fraction, price response, buyer absorption and whether selling persists all matter.

## 9. Layer F — causal market-state and regime engine

Every eligible mint receives a causal regime label at each decision point:

1. **IMPULSE:** demand and breadth accelerate relative to depth; price responds positively; no dominant distribution evidence.
2. **ABSORPTION:** a sell shock occurs, subsequent external buying covers the supply, and reserve price holds/forms a higher low.
3. **DISTRIBUTION:** creator/early-wallet or broad external supply increases while demand quality weakens.
4. **EXHAUSTION:** buy acceleration fades, participation narrows, sell pressure grows, and price response per unit of demand deteriorates.
5. **UNKNOWN:** sparse, contradictory, stale, non-SOL or structurally incomplete evidence.

Regime probabilities/labels use robust causal normalization (median/MAD or a frozen training-only equivalent), shrinkage and minimum support. No full-session normalization for earlier events. Unknown is a valid first-class regime.

### F1. Demand features
Compute external buy SOL, buy rate and acceleration over 100ms, 250ms, 500ms, 1s, 2s and 5s windows where event ordering supports those windows. Also compute:
- unique external buyer arrival rate;
- repeat-buy persistence and buyer retention;
- buy-size distribution and top-1/top-3/top-5 shares;
- new-vs-returning buyer mix;
- flow per unit of pre-event virtual SOL depth;
- proportion of flow from creator/linked/unknown cohorts.

### F2. Supply features
Compute external sells on matching windows, sell acceleration, sell burst relative to pre-burst virtual SOL reserves, top seller share, early-buyer exits, creator inventory reduction, and sell concentration. Distinguish gross sell volume from net supply pressure.

### F3. Absorption and price response
- Absorption ratio = subsequent external buy SOL / preceding sell-burst SOL, with explicit window boundaries.
- Net flow / pre-event virtual SOL depth.
- Reserve-implied price and size-specific quote marks.
- Price impact per unit of external net buy flow.
- Post-sell low, higher-low formation, reclaim, recovery persistence and time-to-recovery.
- Price response after initiating wallet stops buying.
- Realized volatility, adverse excursion, favourable excursion and reserve-depth changes.

Strong buying with weak price response is a possible absorption/distribution warning, not automatically bullish. A sell burst followed by positive flow is only an absorption candidate if the low holds and the response persists.

### F4. Anti-chase and signal decay
Measure extension from the first trustworthy mark, extension from the latest local base, velocity, acceleration, distance from a causal volatility band, and time since the signal first appeared. Signals decay if not confirmed promptly; do not enter on a stale setup. The 3-second >5% extension finding is a candidate anti-chase feature only; validate it on a fresh holdout before making it a hard threshold.

### F5. Regime transition logic
Transitions require evidence, not a single print:
- IMPULSE -> ABSORPTION when a material sell shock is followed by sufficient external buy absorption and low stability.
- IMPULSE/ABSORPTION -> DISTRIBUTION when creator/early-wallet inventory reduction or broad sells persist while price response weakens.
- Any active regime -> EXHAUSTION when buy rate decelerates, sell pressure rises and demand-to-price efficiency deteriorates.
- Any regime -> UNKNOWN when data continuity or attribution confidence fails.

## 10. Layer G — entry families (separate experts, common hard gates)

There is no single universal entry pattern. Evaluate three distinct long-entry families, then compare their calibrated net utility. Do not pool their outcomes blindly.

### G1. Impulse continuation entry
Eligible only when:
- regime = IMPULSE with adequate causal support;
- external net flow is positive relative to virtual SOL depth and persists across multiple supported windows;
- causal confirmation requires positive net-buy-depth, buy-acceleration and price-impact z evidence, with non-positive sell-depth z; these are frozen research hypotheses, not validated predictors;
- unique-buyer-rate and effective-buyer z-scores, raw buyer breadth and top-holder concentration are recorded as context/diagnostics, not universal positive gates. The paired pressure-candidate cohorts had typically negative breadth/effective-buyer z-scores, so requiring both to be positive would reject the entire inspected candidate set. Missing breadth context does not by itself veto this family; missing required flow/impact confirmation remains UNKNOWN;
- important qualification on the exploratory normalized-flow pressure screen (>0.02): it is not buyer-breadth confirmation. In the paired archives, 97/103 Run13 candidates and 40/41 Session5 candidates had exactly one external buyer at the candidate observation; the pooled median top-buyer share was 1.0. Treat this as a large-initiating-buy/pressure candidate diagnostic only. It cannot independently authorize an impulse entry; require later persistent causal demand, price response, manipulation checks and executable utility evidence;
- only verified common-control or recycled-flow evidence can become a hard manipulation veto;
- price response is positive and not already excessively extended;
- sell pressure and creator/early-wallet distribution do not dominate;
- signal remains fresh at the actual quote/decision timestamp.

A single large buy, first buy, same-slot batch or high raw buyer count never satisfies this family alone.

### G2. Post-sell absorption/recovery entry
Eligible only when:
- a sell burst is measured against pre-burst depth;
- subsequent external buy flow absorbs a material portion of that burst;
- the post-sell low holds or a higher low is confirmed on an exact reserve chain;
- demand persists after the initiating buyers' first burst;
- seller acceleration subsides and price response per net buy improves;
- creator/linked-wallet supply is not overwhelming the recovery.

This is the primary candidate for distinguishing genuine demand from simple volume. Positive net flow without low stability is insufficient.

### G3. Pullback/reclaim entry
Reuse the impulse/pullback/reclaim concept from `entry-and-exit`, but do not reuse its failed numeric thresholds. Require:
- a prior impulse established by causal demand and price response;
- a bounded pullback relative to realized volatility and depth;
- no structural break or persistent distribution during pullback;
- reclaim of a causal local reference with renewed external flow;
- at least one subsequent confirmation observation and a fresh quote.

A price-only reclaim or fixed 20% impulse / 10–40% pullback / 1% reclaim recipe is not approved.

### G4. Shared entry vetoes
Any entry family is vetoed or abstained when:
- security, venue, quote asset, sellability or route is unknown/failed;
- data continuity/order confidence is insufficient;
- expected cost exceeds conservative expected gross edge;
- creator/linked distribution or supply overhang is severe/unknown where mandatory;
- quote is stale or size-specific slippage exceeds the registered bound;
- the candidate has already moved beyond the signal's allowed freshness;
- wallet context required by the selected expert is unavailable;
- portfolio reservation or risk budget is unavailable;
- the candidate's net-utility lower bound is not positive.

### G5. Flow threshold status
The previously frozen candidate `cumulative_external_net_sol / post_virtual_sol_reserves > 0.02` is retained as one **exploratory market-flow expert**, not as a universal rule. It must be evaluated exactly as pre-registered on a new untouched archive, with corrected creator attribution, native-SOL-only events, exact earliest reserve component, all mandatory security/sellability/cost/capacity gates and full unresolved reporting. Do not retune it on its confirmation archive.

## 11. Layer H — deterministic decision and utility gate

Avoid arbitrary weighted sums. A score of 87/100 has no meaning unless calibrated to an outcome distribution.

For each entry expert and regime, estimate a conservative distribution of executable net outcomes from prior independent launches. The decision uses a lower confidence/credible bound on expected net utility, not the sample mean alone.

Conceptually:

```
net_return =
  executable_exit_proceeds
  - executable_entry_cost
  - protocol_fees
  - creator_fees
  - network_fees
  - priority_fees
  - price_impact
  - slippage
  - failed/blocked execution allowance
  - capital/rent cost
```

For each candidate:
1. Verify every hard gate with typed, point-in-time evidence.
2. Identify eligible regime/entry experts.
3. Estimate expert-specific net outcome distribution from training-only data.
4. Include uncertainty from sparse launches, missing wallet coverage, quote delay and unresolved paths.
5. Calculate conservative net-utility lower bound after all costs.
6. Require lower bound > 0 and portfolio utility improvement over abstaining.
7. Require independent execution quote and portfolio reservation evidence.
8. Otherwise WATCH, REJECT or ABSTAIN with machine-readable reason codes.

No model/provider is approved by default. Current gate, gross-edge, execution-cost and position-event provider approval registries remain empty. Therefore this specification is not presently capable of authorizing an actual position.

## 12. Layer I — sizing and portfolio selection

Sizing must be conservative and subordinate to the entry decision. A high score cannot create capacity.

- Risk budget is based on worst credible loss / adverse execution gap, not nominal stop distance.
- Stake must be capped by the minimum of per-position risk budget, aggregate portfolio risk budget, available quote balance, executable depth and a pre-approved maximum stake.
- Size-specific price impact must be recomputed for the proposed stake. A signal valid for a tiny quote may be invalid at a larger stake.
- One mint may have at most one active reservation/open position under the current controller.
- Reserve capacity atomically against a fresh portfolio version; stale version => ABSTAIN.
- Reserve only after all non-capacity evidence and positive conservative net utility pass preflight.
- A reservation is not a fill. Only validated fill evidence commits a position; only validated close evidence releases exposure.
- Current in-process reservation prototype is not durable/distributed and has no approved real event provider. It is research infrastructure, not production portfolio safety.
- Evaluate correlated exposure across launches sharing creator, funding network, wallet cluster, quote asset or market regime. Treat uncertain links as sensitivity bounds, not proven correlation.

## 13. Layer J — dynamic exit policy (no fixed holding time)

The exit engine is event/value-driven. It compares the value of exiting now at a fresh executable quote with the value of continuing, while retaining emergency invalidation rules. Holding time is whatever the market evidence requires; no minimum or maximum timer is imposed.

### J1. Exit evidence prerequisites
For an open position:
- quote must match exact mint, position ID, token amount, quote mint and route;
- quote timestamp must equal decision timestamp; observed slot cannot be in the future;
- quote ID, source-manifest hash, supported quote basis and finite net proceeds are required;
- use fresh size-specific sell quote and explicit fee/impact assumptions;
- if quote is missing/stale/invalid, record EXIT_BLOCKED/ABSTAIN; do not fabricate a fill or free portfolio capacity.

### J2. Structural invalidation
Exit candidate when the exact reserve-price structure breaks below the post-entry swing low and sell pressure remains elevated relative to pre-break depth. Require continuity and a supported successor quote. A single noisy tick is not enough unless a verified security/liquidity emergency applies.

### J3. Flow-thesis invalidation
Research baseline from the frozen protocol: first later exact reserve-chain state with a complete five-external-event window whose external net SOL flow is non-positive. No maximum hold time. The optional requirement for at least two sells is sensitivity only, not baseline.

A paired comparison of the same 103 Run13 and 41 Session5 entries found that the two-sell sensitivity changed the selected exit position on 18/103 and 12/41 candidates. Among changed exits resolved under both variants, it worsened the reserve-quote proxy on 14/17 Run13 cases (mean paired change -432.60 bps) and improved 6/12 Session5 cases (mean +162.52 bps). This direction reversal and small sample do not justify adding a two-sell gate; retain it as a sensitivity diagnostic only. These are reserve-quote proxies, not executable fills.

This is a research baseline, not a proven exit edge. Creator attribution must use launch creator plus point-in-time observed creator identities; a naive current-event creator field can misclassify creator sells as external. The recent-five window's immediate fill-gap association reversed across Session4 and Session5, so it is not a standalone execution-quality predictor.

### J4. Absorption failure
For positions entered under G2, exit candidate when follow-on buying no longer absorbs the prior supply, the post-sell low fails, or renewed sell pressure pushes price below the recovery structure.

### J5. Dynamic trailing protection
Use the best observed **executable fixed-size sell quote**, not an arbitrary reserve mark. Trailing distance may adapt to causal realized volatility, reserve depth, quote impact and signal quality. Tighten only when evidence supports reduced continuation value; do not tighten solely because time passed. No fixed trailing percentage is promoted until independent replay establishes its benefit.

### J6. Continuation value
Exit when conservative expected continuation utility falls below executable net exit-now utility, but only if the continuation estimator is calibrated on enough independent launches and has validated coverage. Current continuation model (41 training launches; wallet augmentation supported only 46/103 Run13 candidates and had worse diagnostics) is not approved. Until a calibrated estimator exists, use it as a diagnostic, not an entry/exit authority.

### J7. Profit realization
Profit locks / partial exits may be evaluated only when:
- partial fill/close accounting is fully supported;
- the partial route has fresh size-specific quotes;
- expected remaining continuation utility is lower than the value of realizing a portion;
- fees and extra transactions are included.

Do not copy the paper-trader's fixed +10/+50/+100/+200% profit-lock ladder as a proven rule. It is a test candidate only.

### J8. Exit precedence
1. Verified token/venue/security emergency or route invalidation.
2. Structural invalidation with persistent supply pressure.
3. Entry-thesis invalidation (absorption failure / flow exhaustion).
4. Calibrated continuation-value comparison.
5. Dynamic trailing/profit realization protection.
6. Otherwise HOLD / continue observing.

An exit trigger is not a fill. Fill occurs only at the next supported executable successor event/quote and must record trigger-to-fill delay, quote deterioration, stop overshoot and unresolved status.

### J9. No forced resolution
If no valid later state/quote exists, position remains unresolved/open in the research ledger. Never force-close at archive end, assume a stop fill, or count unresolved as a win/loss.

## 14. Layer K — new research dimensions not adequately covered by prior projects

These are new hypotheses and instrumentation requirements, not established signals.

1. **Signal freshness / half-life:** estimate how quickly each expert's edge decays after first eligibility; require quote/entry within a learned, frozen freshness window.
2. **Price impact efficiency:** measure price movement per unit of external net buying and its change; declining efficiency can reveal absorption, hidden supply or exhaustion.
3. **Supply-overhang estimate:** combine creator inventory, early-holder balances, top-holder concentration and known linked wallets; report known and unknown supply separately.
4. **Wallet behaviour drift:** detect when a previously strong wallet begins selling earlier, changing size or participating in a new regime.
5. **Cohort persistence after initiator stops:** test whether broad demand remains after the first wallet/cluster stops buying.
6. **Independent-buyer effective breadth:** report raw unique wallets, verified independent wallets and conservative cluster-adjusted breadth; never assume all addresses are independent people.
7. **Liquidity elasticity:** estimate price impact for several fixed stake sizes; determine whether the apparent edge disappears at the intended stake.
8. **Quote-to-fill decay:** measure quote age, chain events between quote and hypothetical submission, and trigger-to-successor deterioration. Model latency as a distribution, not one fixed delay.
9. **Adverse selection:** compare fills after fast price/flow changes with fills during stable conditions; test whether a seemingly attractive quote is systematically stale.
10. **Failed transaction selection bias:** failed buys/sells are not random missing data. Record failure cause, fee paid, retry behaviour and whether failed attempts cluster during congestion or volatility.
11. **Launch-operator infrastructure:** separately map creator, fee payer, funding source, authority and repeated operational fingerprints. Links are probabilistic unless direct evidence exists.
12. **Regime-specific wallet skill:** a wallet may be useful in absorption but poor in impulse chasing; estimate skill by regime with shrinkage.
13. **Migration discontinuity:** detect curve completion, pool creation, reserve/fee transition and quote-route discontinuity; do not join pre/post-migration price series without a verified conversion.
14. **Holder exit capacity:** model how much known supply could reach the pool relative to depth; large holder concentration can be a liquidity-risk variable even if holders have not sold.
15. **Time-of-day / congestion regime:** test network fee, priority fee, slot delay and quote staleness by congestion regime; do not infer local time patterns from incomplete block-time coverage.
16. **Cross-token common shock:** identify when multiple launches share a creator/funding cluster or broader SOL-market shock; avoid overallocating correlated positions.
17. **Outcome coverage as a feature of confidence:** report the probability a candidate can be evaluated through exit, but do not select only candidates with observable survival paths.
18. **Counterfactual selection audit:** for every screen, report passed, rejected, abstained, unresolved and missed-positive/avoided-negative counts where labels exist; inspect whether data availability itself predicts inclusion.
19. **Model/version drift:** preserve immutable feature definitions, source manifests, IDL versions, thresholds, calibration data and code commit for every decision.
20. **Operational kill switch:** pause new paper entries if stream gaps, decoder mismatch, quote staleness, fee schedule change, reserve discontinuity or unexplained event conflicts exceed frozen tolerances.

## 15. Rule output contract

Every decision must emit a structured record with at least:

- decision ID, mint, policy version, code commit, source manifest hash;
- launch timestamp/age, slot and exact event coordinates;
- quote asset, venue, curve/pool identity and migration state;
- market cap/volume values with conversion source/time and completeness;
- security evidence IDs and each authority/extension/liquidity/sellability result;
- data-health and chain-order confidence;
- creator identity set and attribution method;
- wallet profile IDs, history cutoff, coverage and uncertainty;
- regime probabilities/label and expert features;
- each entry expert's pass/fail/unknown reason;
- gross-edge distribution, all cost components and conservative net-utility lower bound;
- proposed stake, size-specific quote, slippage/impact and freshness;
- portfolio version/reservation state and correlated exposure;
- decision: ENTER_READY / WATCH / REJECT / ABSTAIN / EXIT / HOLD / EXIT_BLOCKED;
- reason codes and missing evidence;
- for positions: trigger time, fill time, chain coordinates, quote and fill values, partial quantities, costs, unresolved status and actual holding duration.

Do not store only a final score. Store the evidence that caused it.

## 16. Validation protocol before any strategy promotion

### 16.1 Dataset and split
- Keep each source repository/dataset separate with provenance. Do not concatenate unrelated cohorts without a documented mapping and duplicate audit.
- Use chronological launch-level splits; all events from one mint stay in one split.
- Wallet/creator features must be as-of the decision. Prevent the same launch or later wallet history from leaking across train/holdout.
- Preserve full launch universe including no-trade, failed, dead, untracked, migrated and unresolved tokens.
- Session 6 remains sealed. Run13 and previous archives remain immutable.

### 16.2 Baselines and ablations
Compare:
- abstain / no trade;
- first external buy baseline (negative control);
- broad external flow baseline;
- frozen 2% normalized-flow candidate;
- each entry expert separately;
- combined market-only;
- wallet-only;
- market + wallet;
- market + creator;
- full integrated policy;
- each exit family independently and combined.

A feature is retained only if it adds incremental value beyond simpler baselines on untouched launches. Do not repeat simple threshold sweeps already exhausted.

### 16.3 Required metrics
Always report:
- full funnel counts and coverage by reason;
- trade count and opportunity rate (descriptive, not objective);
- resolved/unresolved/blocked exits;
- mean, median, positive rate, p10, p5, worst loss, CVaR and confidence intervals;
- gross and net expectancy;
- protocol/creator/network/priority fees, rent, impact, slippage and failed-attempt cost;
- entry delay, exit delay, trigger-to-fill gap and stop overshoot;
- max drawdown, exposure time, capital occupancy and concurrent positions;
- per-regime and per-expert performance;
- performance by wallet-history coverage, creator coverage, quote asset and venue;
- robustness under worse fees, delay, impact and quote freshness;
- selection/survivorship and unresolved-outcome sensitivity.

Resolved-only returns must never be reported without unresolved denominator and coverage.

### 16.4 Promotion criteria
No rule or policy is promoted because it has a positive mean on a selected cohort. Promotion requires:
1. pre-registered hypothesis and frozen parameters;
2. correct point-in-time attribution and complete event ordering;
3. independent chronological holdout with adequate independent launch count;
4. positive conservative net-utility lower bound after full costs;
5. acceptable lower-tail loss and portfolio drawdown;
6. incremental value versus simpler baselines;
7. robustness to fee, latency, slippage and quote-delay stress;
8. no material survivorship/coverage bias;
9. repeatability across more than one independent session;
10. reviewed implementation, tests and explicit approval.

If evidence is insufficient, status remains EXPLORATORY or ABSTAIN. If the hypothesis fails, record REJECTED and do not quietly retune on the holdout.

## 17. Implementation order in the current repository

This is the practical build order. Reuse existing modules; do not create duplicate scripts.

**P0 — connect and prove existing evidence**
1. Audit feature schemas and current decision contract against this document.
2. Reuse point-in-time market snapshot, wallet-as-of, creator identity, security evidence, sell simulation, execution-cost, net-utility and portfolio reservation modules.
3. Keep Session6 sealed and current PR unmerged.
4. Run the pending breadth/concentration audit only after fixing its import and dispatching a clean run; prior cancelled run is not a result.
5. Produce one end-to-end decision trace for every current Run13/Session5 candidate, with gate reason and data coverage.

**P1 — canonical feature layer**
1. Build one canonical event/feature interface for market, wallet, creator, reserve, security and execution evidence.
2. Add feature provenance, as-of cutoff, completeness and confidence.
3. Correct creator identity and external flow consistently across all entry and exit windows.
4. Add price-response efficiency, absorption, signal freshness, supply overhang and liquidity elasticity as new feature families.
5. Add tests for same-slot ambiguity, duplicate events, missing windows, non-SOL quotes and reserve gaps.

**P2 — deterministic expert policy**
1. Implement regime classifier with explicit UNKNOWN.
2. Implement impulse, absorption and pullback/reclaim experts behind the same hard gates.
3. Keep the 2% normalized-flow hypothesis as a frozen expert, not a universal gate.
4. Use a calibrated net-utility lower-bound gate; do not use arbitrary hand-weighted points.
5. Require size-specific quote, execution evidence and portfolio reservation.

**P3 — dynamic exit**
1. Retain recent-five external-flow exhaustion as the frozen research baseline.
2. Add structural invalidation and absorption-failure exits.
3. Evaluate volatility/depth adaptive trailing against identical entries and exact successor fills.
4. Keep continuation value diagnostic until enough independent launch support and calibration.
5. Implement no forced time exit; preserve unresolved positions and actual holding time.

**P4 — integrated replay and review**
1. Freeze policy and thresholds before a new confirmation archive.
2. Run launch-level walk-forward and ablations.
3. Report all costs, tails, unresolved coverage and portfolio-level outcomes.
4. Update this document with results and exact commit/run/artifact references.
5. Keep PR #46 draft/unmerged until the user explicitly approves merge.

## 18. Current strategy status

| Component | Current status |
|---|---|
| 5-minute age / $5k–$10k market-cap candidate screen | Implemented as candidate eligibility; volume floor intentionally unconfigured |
| Wallet-as-of evidence | Implemented as typed point-in-time contract; predictive edge not proven |
| Creator identity correction | Research audit exists; apply consistently across all windows |
| Security policy and evidence builder | Offline contract/decoder exists; conservative abstention remains |
| Sellability / size-specific quote evidence | Typed contract exists; no approved provider |
| Regime / expert architecture | Research modules exist; full integrated policy not validated |
| 2% reserve-normalized flow | Exploratory frozen candidate; independent confirmation pending |
| Dynamic flow exit | Research baseline; not promoted |
| Continuation-value exit | Not approved; insufficient independent training support |
| Dynamic trailing / hard-loss | Not promoted; changed-exit results mixed and overall evidence negative |
| Portfolio reservation | Offline in-process contract; no durable production provider |
| Fill/close lifecycle evidence | Contracts/prototypes exist; provider approval registry empty |
| Full integrated strategy | **Not validated; no live authorization** |

## 19. Source and provenance register

Current repository:
- `research/CROSS_PROJECT_EXPERIMENT_EVIDENCE_REGISTER_2026-12-29.md`
- `research/DYNAMIC_BOT_RULES_RESEARCH_SPEC_2026-12-26.md`
- `research/INTEGRATED_DYNAMIC_INTELLIGENCE_PIPELINE_2026-12-28.md`
- `research/FROZEN_SELECTIVE_STRATEGY_CONFIRMATION_PROTOCOL_2026-12-28.md`
- `research/SELECTIVE_MARKET_ENTRY_CHECKPOINT_12_2026-12-29.md`
- `research/POSITION_BOUND_DYNAMIC_EXIT_EVIDENCE_CHECKPOINT_15_2026-12-29.md`
- `research/ADAPTIVE_V5_CHANGED_EXIT_ATTRIBUTION_2026-12-27.md`
- `research/ADAPTIVE_V5_CREATOR_IDENTITY_FLOW_ATTRIBUTION_AUDIT_2026-12-27.md`
- `research/CONTINUATION_VALUE_EXIT_REPLAY_FINDINGS_2026-12-28.md`
- `research/ATOMIC_PORTFOLIO_RESERVATIONS_2026-12-29.md`

Prior repositories:
- https://github.com/teddyjeremy/entry-and-exit
- https://github.com/teddyjeremy/scalping-bot
- https://github.com/teddyjeremy/pumpfun-paper-trader
- https://github.com/teddyjeremy/pumpfun-scalper

**Final rule:** the strategy must earn permission from evidence. A candidate that cannot prove safety, causal context, executable economics and positive conservative net utility is not a trade. It is an abstention.
