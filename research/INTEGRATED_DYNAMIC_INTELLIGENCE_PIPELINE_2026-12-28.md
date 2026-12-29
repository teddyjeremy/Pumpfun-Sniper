# Integrated dynamic intelligence and execution research pipeline

Date: 2026-12-28
Status: architecture and research plan; not an approved trading strategy
Branch: research/integrated-dynamic-intelligence-pipeline

## Mission

Build one causal, deterministic, evidence-led pipeline that decides whether to reject, monitor, enter, size, manage, or exit a Pump.fun launch. Dynamic means the decision is recomputed as new eligible on-chain evidence arrives. It does not mean a fixed timer, a fixed launch-age entry point, or an AI model making opaque live decisions.

The optimization target is robust positive net expectancy after protocol/creator fees, network and priority fees, price impact, slippage, execution delay and failed/blocked exits. Trade frequency is not an objective. Abstention is a valid output.

No live signing, wallet custody changes, real-money trading, new RPC collection, historical backfill, or Session 6 access is authorized by this document.

## Repository baseline verified on 2026-12-28

Main branch: `2ce506d9b7277f72cb99eda302723156628500a9` (PR #45). The latest push validation for this commit completed successfully: Validate collector.

Existing building blocks include:

- Dynamic event-driven exit replay: `analysis/dynamic-exit-replay.py`.
- Causal robust normalization: `analysis/dynamic-regime-adaptation.py`.
- Regime experts and an explicit unknown state: `analysis/dynamic_regime_experts.py`.
- Dynamic walk-forward evaluator: `analysis/dynamic_walkforward.py`.
- Entry feature pipeline and regime experts: `analysis/dynamic_first10_features.py`, `analysis/dynamic_regime_experts.py`.
- Wallet relationship graph: `analysis/build-wallet-relationship-graph.py`.
- Wallet history index and targeted history: `analysis/build-wallet-history-index.py`, `analysis/targeted-wallet-history-backfill.py`, `analysis/analyze-targeted-wallet-history.py`.
- Creator state, concentration, prior sell and inventory audits.
- Risk sizing, portfolio risk, abstention and execution-gap audits.
- Extensive research reports listed in `research/`, including the dynamic bot specification, wallet intelligence studies, Run13 dynamic exit comparison, and short-hold coverage audit.

The repository already has many components. The next step is integration and coverage correction, not creating duplicate feature scripts or repeating completed threshold grids.

## Critical evidence and limitations

### Dynamic exit is already event-driven, but not yet a validated minimum-duration policy

The current replay defaults to `exit_horizon_ms=0`, which means no timer-based exit horizon. It processes later executable states on the exact reserve chain, detects a policy trigger, then fills at the next eligible successor state. It records trigger and fill elapsed milliseconds.

This is the right foundation for a minimum-necessary-hold design. The final policy must not set a fixed holding duration or force a time exit. The elapsed holding time is an observed outcome, calculated as actual exit-fill time minus actual entry-fill time.

However, the current replay still contains research policies with fixed percentage hard-loss caps and formula-based trailing/protective boundaries. Event-driven is not automatically the same as optimal or sufficiently fast. These policies remain unvalidated and must not be treated as final risk rules.

Run13 dynamic exit comparison (90 matched entries):
- Adaptive combined v6 resolved 81/90 at 100 bps each side; resolved-only mean +0.10%, median -5.75%.
- At 200 bps each side, v6 mean -1.76%, median -7.68%.
- Pure trailing and flow-exhaustion policies left 53/90 and 50/90 unresolved at 100 bps. Their resolved-only averages are selection-biased.
- 29/29 hard-loss triggers were single sell events. Mean deterioration from previous observed mark to trigger was -8.80 percentage points; 14/29 occurred within 250ms.
- No exit policy is promoted. No timer is to be added to make unresolved paths look resolved.

### Wallet intelligence is broad but not yet predictive enough for live decisions

The existing wallet first-10-second historical performance test did not show a reliable standalone wallet-ranking edge after a simplified fee haircut. The matched five-session intelligence audit found wallet recurrence's pooled rank association weakened from +0.210 to +0.049 after controlling for basic external flow. Only 120/429 entry attempts resolved in that matched audit; 309 remained unresolved, so resolved-only associations cannot represent the whole cohort.

The relationship graph shows useful evidence types, but raw transaction coverage was partial. The Run12 graph's targeted-history addendum found direct pretrade SOL transfers and wallet-to-wallet flows; these are observed relationships, not proof of common ownership or intent. Funding and transfer edges must retain provenance and order confidence.

Wallet intelligence remains a first-class research track, but no wallet score, cluster or creator score is an approved buy/veto rule.

## Unified pipeline

### 1. Ingestion and evidence integrity

Normalize every event into a canonical schema:
- mint, creator/deployer, trader, fee payer, signature, slot, transaction and instruction order when available;
- event type, quote mint, token/SOL amounts, fee fields and pre/post reserve state;
- provider receipt time, chain time, source, collection session and parser version;
- identity provenance, relationship provenance and uncertainty;
- chain-continuity component and whether the event is an executable final transaction state.

Never stitch disconnected reserve components. Preserve duplicate, missing, ambiguous and failed-event states. Missing evidence is not evidence of safety or inactivity.

### 2. Token and launch integrity

Create a launch-level eligibility record covering:
- mint and freeze authority state where verifiable;
- bonding-curve account/state and program/instruction identity;
- migration and liquidity state;
- creator/deployer identity and allocation where observable;
- quote-asset support and reserve completeness;
- executable buy and sell quote coverage;
- metadata and transaction integrity.

Each check has one of: pass, fail, unknown, stale. Hard failures can reject. Unknown critical safety or sellability fields cause abstention, not a positive score.

### 3. Wallet, creator and network intelligence

Build point-in-time, time-decayed profiles. Every feature must have an as-of timestamp and must exclude current-launch future events.

Wallet profile dimensions:
- prior launches and trade participation;
- realized executable P&L only where reconstructable, plus separate proxy outcomes;
- hold-time and sell-timing distributions;
- tendency to add, distribute, exit early or re-enter;
- average and tail price impact relative to depth;
- observed transaction ordering and execution quality;
- sample size, uncertainty, recency and cold-start state.

Creator/deployer profile dimensions:
- prior launch outcomes and lifecycle;
- prior creator/associated-wallet selling and allocation changes;
- launch cadence and repeated operational fingerprints;
- directly observed funding, fee-payer and transfer relationships;
- confidence and evidence provenance for each link.

Network graph:
- direct SOL/token transfers;
- fee-payer-to-trader execution relationships;
- deployer/creator/authority relationships;
- repeated co-participation and timing similarities as weaker behavioural edges;
- token handoffs and buy-then-transfer-then-sell sequences.

Do not infer common ownership from co-arrival, shared fee payer, or correlated behaviour alone. Use edge types, confidence, timestamp, source signature and direction. Separate direct on-chain evidence from statistical association. Decay stale reputation and allow behaviour to change.

### 4. Dynamic market-state engine

Recompute causal features after each eligible event:
- buy/sell flow and acceleration over multiple rolling event/time windows;
- distinct buyer arrival, persistence and concentration;
- seller concentration and creator/early-wallet distribution;
- sell pressure relative to pre-event reserve depth;
- absorption, post-sell low and higher-low persistence;
- reserve-derived price, fixed-stake executable buy/sell quote and price impact;
- realized volatility, drawdown, range and momentum deterioration;
- curve progress, remaining depth and expected liquidation impact;
- data continuity, event-order confidence, notification gaps and fee availability.

Normalize against causal prior observations with robust statistics and shrinkage. Never use full-session future statistics. An unknown or low-coverage state must remain unknown.

### 5. Dynamic screening and rejection

At every new event, update the launch state:
- reject on verified integrity/sellability failures;
- abstain on critical unknowns or broken reserve continuity;
- downgrade when creator/participant distribution, liquidity deterioration, concentration or execution risk rises;
- continue monitoring when evidence is mixed;
- permit entry evaluation only when risk and opportunity estimates are sufficiently supported.

A coin may move between monitoring and eligible states as evidence changes. A rejected coin is not permanently rejected if the underlying fact was temporary and later evidence can validly resolve it; hard integrity failures remain terminal. Preserve all rejected launches as controls for false-rejection analysis.

### 6. Dynamic entry and opportunity selection

Do not use a fixed entry timestamp as the strategy. Evaluate at each eligible event using only the state known then.

Estimate:
- probability and severity of downside before a favourable exit;
- probability of a favourable executable exit;
- expected net return distribution;
- time-to-thesis-failure and time-to-opportunity-decay;
- execution delay, price impact and sellability uncertainty.

Compare regimes such as impulse, absorption, distribution, exhaustion and unknown, but do not hard-code regime labels into buy rules without out-of-sample evidence.

Entry requires conservative expected net utility to exceed zero plus a pre-registered uncertainty/risk margin. If no calibrated evidence supports that estimate, abstain. No signal may be promoted from a descriptive association alone.

### 7. Dynamic sizing and portfolio constraints

Size from account risk budget, executable depth, expected exit impact, volatility, downside tail, model uncertainty, fee floor and correlated exposure. Include concurrent positions, shared wallet/creator/network exposures, session drawdown and liquidity capacity.

A strong signal cannot override an insufficient fee floor, poor exit depth, unknown sellability or portfolio risk cap. Record proposed size, actual simulated size, binding constraint and abstention reason.

### 8. Dynamic minimum-necessary-hold exit engine

There is no fixed hold time, no minimum wait timer, no fixed take-profit timer and no automatic time exit. The engine reassesses on every new valid executable state and seeks the earliest defensible exit.

At each state, compare:
- expected value of exiting now at the executable sell quote;
- expected continuation value after fees, impact and execution delay;
- probability and severity of adverse repricing before the next executable opportunity;
- current entry-thesis validity;
- dynamic liquidity, volatility and reserve depth;
- creator/large-wallet selling, buyer exhaustion and flow reversal;
- trailing protection from the best executable net liquidation value;
- uncertainty and gaps in the observed event path.

Exit when the conservative continuation utility falls below the executable value of exiting now, or when an emergency risk/integrity condition invalidates holding. If the thesis remains supported, continue; do not sell merely because a number of milliseconds elapsed.

Every replay must record:
- entry fill slot/time and exit trigger slot/time;
- exit fill slot/time;
- actual elapsed holding time = exit-fill time minus entry-fill time;
- trigger-to-fill delay in states and milliseconds where timestamps permit;
- net return at trigger and actual next executable fill;
- counterfactual net value of exiting at each earlier valid state;
- adverse/favourable excursion and largest one-event gap;
- unresolved reason if no valid exit fill exists.

The dashboard may show a live estimate of the next reassessment as event-driven (next valid market event), but must not display a promised exit time. After closure, display actual holding time. A predicted time-to-exit may be shown only as an uncertainty interval with calibration and coverage, never as a timer or forced deadline.

### 9. Execution simulator

Use exact final-transaction reserve states on one continuous chain. Separate trigger price from fill price. Model:
- event-specific protocol and creator fees;
- observed or strictly prior-slot estimated network fee and priority fee;
- proposed stake impact on entry and exit;
- transaction landing delay and multiple successor-state delay;
- failed, dropped, blocked or unsellable transactions where data exists;
- account setup/rent and other required transaction costs when relevant;
- quote-asset and migration paths.

Constant-product reserve estimates are proxies until validated against official Pump SDK quotes and real transaction semantics. Report proxy versus exact quote coverage.

### 10. Portfolio and session controller

Manage capital across simultaneous launches:
- maximum concurrent risk based on available capital and depth;
- aggregate creator, wallet-cluster and market-regime exposure;
- session loss budget and drawdown state;
- emergency pause on data corruption, provider gaps or execution degradation;
- unresolved positions retain risk capacity until safely resolved.

### 11. Research ledger and explainability

For every launch and every decision event, persist:
- timestamp and evidence snapshot;
- feature values, coverage and provenance;
- wallet/creator/graph profile versions and sample sizes;
- regime probabilities and uncertainty;
- decision state and reason codes;
- counterfactual alternatives (reject, wait, enter, exit);
- simulated quote, costs, fill assumptions and outcome;
- rule/model version and dataset/session lineage.

This allows reconstruction of exactly what the system knew at each decision.

## Edge-discovery and validation protocol

1. Inventory existing hypotheses and mark each as untested, descriptive, rejected, inconclusive, or replicated. Link every feature to prior reports to prevent duplicate studies.
2. Audit raw-field coverage and point-in-time availability for all intelligence fields. Explicitly separate what the stream provides from what targeted address-history data provides.
3. Build a launch-level cohort including all candidates, abstentions, rejected coins, entries, unresolved outcomes and missing data.
4. Define labels for early damaging loss, profitable executable exit, net expectancy and time-to-event. Do not label price-path highs as realized profits.
5. Run feature-family baselines: market/curve only, wallet only, creator only, graph only, execution only, then combinations.
6. Measure incremental lift with chronological validation, per-session stability, confidence intervals, calibration, precision/recall for loss detection, false-rejection cost and net portfolio utility.
7. Control multiple testing and avoid selecting thresholds on the holdout. Use cold-start cohorts and uncertain-link sensitivity tests.
8. Replay all candidate policies on identical entries and exact same event chains. Compare dynamic exits with earlier-exit counterfactuals, not different entry cohorts.
9. Stress costs and delay. A rule that is profitable only at zero delay or one fee assumption is rejected.
10. Freeze the complete protocol before any independent holdout is opened. Session 6 remains sealed.

## Priority implementation sequence

### P0 — Audit and consolidate (next)
- Produce a canonical inventory of scripts, reports, workflows, datasets, inputs, outputs and duplicate/overlapping feature definitions.
- Produce a field-coverage matrix: available in TradeEvents, raw transaction subset, targeted address history, reconstructable, unavailable.
- Verify creator identity, transaction ordering, reserve-chain continuity, event fee and network-fee coverage.
- Identify which workflow artifacts are already archived and reusable; do not rerun collection or backfill.

### P1 — Canonical data and feature contracts
- Define versioned schemas for event, launch, wallet, creator, graph edge, market state, decision, quote, fill and outcome.
- Add point-in-time guards and provenance requirements.
- Add common coverage and unresolved reason codes.

### P2 — Dynamic exit research (minimum necessary hold)
- Keep entries fixed within each paired comparison.
- Compare exit-now utility versus continuation utility at every valid executable event.
- Calculate actual holding-time distribution as an outcome, not a target.
- Analyze earliest-exit counterfactuals, adverse gap exposure and trigger-to-fill delay.
- Do not add a fixed maximum hold or time-based forced exit.

### P3 — Intelligence integration and incremental value
- Join wallet/creator/network features to the same point-in-time launch decisions.
- Compare against market-only baselines and test cold-start coverage.
- Targeted wallet history may be used only from already archived results unless separately authorized.

### P4 — Unified dynamic policy replay
- Integrate screening, entry, sizing, exit and portfolio controller using frozen component versions.
- Run on development sessions only; keep Session 6 sealed.
- Publish per-launch decision traces and full cohort outcomes.

### P5 — Independent confirmation
- Freeze rules, thresholds, features, costs, and metrics.
- Only then request authorization to open the independent holdout or collect new data.
- No live execution until repeatable positive net expectancy and operational safety are demonstrated.

## Acceptance criteria

The system is not ready for live use until:
- every decision is causal and reproducible;
- all critical unknowns fail closed;
- wallet/creator/network features demonstrate incremental out-of-sample value;
- dynamic entry and exit beat credible baselines after realistic costs and delay;
- actual holding-time distributions show the policy exits as early as justified without sacrificing expectancy;
- unresolved coverage is low enough to support conclusions, or unresolved risk is conservatively bounded;
- results replicate across independent sessions and market regimes;
- portfolio-level net expectancy, tail loss, drawdown and execution reliability are acceptable;
- all workflows are paper-only and live signing remains disabled during research.

## Immediate next action

Complete P0 inventory and field-coverage audit from existing repository files and archived artifacts. Do not start a new wallet backfill, collector run, or Session 6 replay. Use the inventory to choose the single highest-value untested edge question. The dynamic exit minimum-hold study should then be run on the existing archive with fixed matched entries and no timer-based exit.


## Dynamic strategy research started

Strategy development is now a parallel workstream with security evidence engineering. The new [Dynamic Strategy Research Charter](DYNAMIC_STRATEGY_RESEARCH_CHARTER_2026-12-28.md) records the existing evidence baseline, the deterministic state-machine design, candidate hypotheses, experiment contract and implementation order. It does not promote an entry/exit rule or authorize Session 6 access. The immediate work is the P0 inventory/coverage audit followed by canonical decision contracts and a development-only paired experiment.


## Security policy v1 implementation update

The first offline deterministic security policy is now implemented in `analysis/security_policy_v1.py`, with unit tests in `tests/test_security_policy_v1.py` and rationale in `research/SECURITY_POLICY_V1_2026-12-28.md`. It maps decoded mint, Token-2022 extension, metadata, curve, migration, liquidity and sell-simulation facts into the existing evidence statuses. It is intentionally fail-closed: verified mint/freeze authority or mutable metadata rejects; missing/unsupported facts abstain. Token-2022 currently allowlists only fully decoded MetadataPointer + TokenMetadata, and the legacy SPL path requires verified Metaplex program/PDA/mint binding plus immutable metadata. Sellability needs a successful size-specific simulation with route and slot. This policy is offline only and is not wired to a live bot or candidate collector.

The bounded PumpSwap LP example remains ineligible: although the migration LP mint/burn transaction was verified, the current LP supply and recorded pool supply have an unexplained residual. This is an abstention, not a pass. Current-state Run13 snapshots also cannot establish launch-time authority or metadata state. No additional RPC requests were made for this policy work; PR-triggered capture workflows were verified to skip their capture steps.



## Metaplex metadata PDA decoder implemented
- Added pure-Python canonical Metaplex Metadata PDA derivation (metadata seeds, descending bump search, Ed25519 off-curve check) and MetadataV1 prefix decoding through the `is_mutable` flag.
- Decoder verifies Metaplex program ownership, exact derived account address, and embedded mint; malformed or mismatched evidence abstains. Raw account hash/base64 are retained.
- Snapshot decoder accepts the explicit `metaplex_metadata` role. Added unit tests, including comparison with the independent solders PDA implementation as a CI-only test oracle. Production decoder has no solders runtime dependency.
- Still not connected to RPC acquisition or historical launch snapshots. The existing Run13 fixtures did not include Metaplex metadata accounts, so no old snapshot is being retroactively called verified.



## Real Metaplex metadata fixture verified
- Bounded current-state security snapshot run 52281661712 succeeded with exactly one Helius `getMultipleAccounts` request for 8 mints and 17 accounts (8 mints, 8 curves, one legacy Metaplex metadata PDA). Artifact: `pumpfun-security-fixtures-52281661712-1` / 18044821311.
- The legacy SPL mint `26YvJoh7AJwub2RC68fw5fd6epmfvfBwRaZ3aqDvGsZf` had no mint or freeze authority at snapshot slot 486973221. Its metadata account `FeP1Hgg3pLfrDPmAQqHM4jxEELzKEvb6xAe77vAzA7eU` was owned by the canonical Metaplex program; derived PDA and embedded mint matched; `is_mutable=false`; update authority remained populated. The stable prefix decoded through the mutability flag; 245 trailing bytes remain uninterpreted.
- This is current state, not launch-time state. The mint launch slot was 486696060. It does not establish historical entry security or overall candidate eligibility; curve PDA verification, migration/liquidity and sell simulation remain open.
- The capture script's first attempt failed at import setup before RPC. The import path was fixed; the successful run consumed exactly one request. The latest decoder tests preserve Token-2022 Borsh strings verbatim while trimming null padding only from Metaplex MetadataV1 fields.
- PR-only re-decode workflow now targets this exact artifact and reports Metaplex PDA verification, with zero RPC calls.



## Pump bonding-curve PDA verification and evidence builder
- Added canonical Pump bonding-curve PDA derivation from `["bonding-curve", mint]`, using the Pump program ID and the pure-Python Ed25519 off-curve check. Decoder output records expected address, bump and exact account-address match. Dedicated security CI cross-checks Pump and Metaplex PDA results against solders.
- `decode_snapshot` now verifies curve PDA when mint and curve addresses are present in the snapshot.
- Added `analysis/security_evidence_builder.py` to map decoded mint, curve and metadata facts into source-attributed records conforming to `pumpfun-security-evidence-v1`. It preserves provider/method/account/program, timestamp/slot, decoder version, launch signature and capture kind.
- Builder tests prove that verified mint/freeze, metadata and curve checks can pass while migration, liquidity and sellability remain unknown. The aggregate record therefore abstains; missing data never becomes a pass.
- Dedicated security CI includes the evidence-builder tests. The builder makes no RPC calls and is not connected to live trading.



## Actual fixture passed through the evidence builder
- PR-only re-decode run 52282744576 consumed the existing raw artifact and made zero RPC calls. It emitted 8 contract-valid `pumpfun-security-evidence-v1` records in artifact 18044137729.
- All 8 records correctly abstained: mint authority 8/8 pass, freeze authority 8/8 pass, token program 8/8 pass, extension policy 8/8 pass, metadata authority 8/8 pass, curve check 7 pass/1 unknown, migration 8 unknown, liquidity 8 unknown, sellability 8 unknown.
- The one curve abstention is not a PDA/layout failure: its PDA matches and its 206-byte account decodes, but its quote mint is a non-SOL token. The policy deliberately refuses to treat that reserve as native SOL.
- This confirms the evidence builder is connected end-to-end to real decoded fixture bytes and preserves fail-closed decisions. Contract-valid means well-formed and source-attributed, not security-cleared. Current snapshot remains non-historical.
