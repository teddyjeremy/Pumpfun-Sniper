# Pumpfun-Sniper project status — 2026-12-26

## Executive status

The repository is an on-chain data collection and offline replay research project. It is not a live trading bot: no wallet signing or real-money execution is enabled.

**Current conclusion: no validated profitable strategy has been established.** Five chronological sessions have now been profiled for wallet/creator recurrence. The five-session adaptive walk-forward abstained on every candidate snapshot. A separate full-lifecycle exit replay on sessions 4 and 5 tested fixed, volatility, thesis-invalidation, trailing, flow-exhaustion and combined exits, plus reserve-depth sizing and portfolio exposure diagnostics. None has been promoted.

The most important new participant-intelligence result is a targeted historical wallet-history backfill: it identified direct pretrade SOL transfers, repeated fee-payer/funding participants (Agm and FHpc), and a complex ARu4 funding/transfer network including four pretrade transfers to 8EY. These are observed transaction relationships, not proof of common ownership or profitable edge.

Keep the sixth session untouched for independent confirmation. Do not tune entry/exit thresholds on the five existing sessions and then call the result out-of-sample. Continue research using existing archives and targeted historical backfills; collect additional sessions only where a defined evidence gap requires them.

## Repository and latest verified activity

- Repository: https://github.com/teddyjeremy/Pumpfun-Sniper
- Default branch: `main`
- Latest source commit at the start of this status update: `a068f41` (event-fee test fixture metadata correction).
- Latest successful validation before the current fee-mode work: run [51766578327](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51766578327), validation #447.
- December 25 collection: [run 51750382583](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51750382583), successful; raw artifact `pumpfun-raw-51750382583-1`.
- Existing-dataset replay: [run 51760053555](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51760053555), successful.
- Four-session walk-forward: [run 51756792214](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792214), successful; artifact [17837081691](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792214/artifacts/17837081691).
- No open pull requests or issues were present at inspection. Only `main` was listed as a branch.

The four-session walk-forward and December 25 reserve-gap audit are recorded in `research/THREE_SESSION_DYNAMIC_WALKFORWARD_RESULTS_2026-12-24.md` and `research/RESERVE_GAP_AUDIT_2026-12-25.md`. The former filename is historical; it now contains the four-session addendum.

## What the four-session experiment established

The chronological sessions were December 22 14:35 UTC, 16:19 UTC, 17:19 UTC, and December 25 07:51 UTC. The workflow reused archived GitHub artifacts and made no new Helius requests.

### All-mint strict-chain replay

There were 1,206 diagnostic attempts across the four sessions. Entry selection remained within the first 10 seconds; exits required a later-slot event in the same exact linear reserve chain.

| Adverse slippage per side | Attempts | TP | SL | Unresolved |
|---:|---:|---:|---:|---:|
| 0.5% | 1,206 | 1 | 32 | 1,173 |
| 1.0% | 1,206 | 1 | 34 | 1,171 |
| 2.0% | 1,206 | 0 | 85 | 1,121 |
| 3.0% | 1,206 | 0 | 86 | 1,120 |

The single low-slippage TP is an earlier December 22 observation; it did not recur in the December 25 session and disappears at 2–3% slippage. Resolved-only statistics are highly selected because most attempts remain unresolved. Do not turn unresolved paths into wins, losses, or flat exits.

### Adaptive policy

- 24,002 causal snapshots across four sessions.
- Zero paper candidates at each of 50/100/200/300 bps per-side slippage.
- All 24,002 decisions were abstentions.
- The regime weights remain structural hypotheses, not learned or calibrated probabilities.

The abstention is the correct result for the current evidence. Do not loosen the screen, tune weights on these same sessions, or force trades to increase sample size.

## December 25 data-quality findings

The full-session tape contained 6,220 decoded Pump TradeEvent rows. Of these, 6,169 were valid SOL-reserve transitions; 51 rows across 27 mints were non-SOL quote candidates and must not be treated as malformed SOL events.

At exact zero tolerance:

- 3,023 exact reserve-transition edges.
- 4,146 of 6,169 valid events participated in an edge (67.2%).
- 2,023 valid events remained isolated.
- 2,895 chronological adjacent pairs had reserve discontinuities (48.9%).
- Median absolute implied movement across discontinuities was 172.05 bps; p90 was 979.30 bps.
- 59.69% of discontinuities exceeded 1%; 23.21% exceeded 5%.

These are gaps between observed reserve states, not executable prices. Interpolation or carrying forward stale prices would distort TP/SL labels. Continue to mark paths without a continuous exact chain unresolved.

The audit also found the Parsed Streams instruction allowlist lagged the current Pump IDL. The collector was updated to include `buy_v3`, `buy_exact_quote_in_v3`, `sell_v3`, `multi_hop_curve_swap`, `migrate`, and `migrate_v2`. The compact tape now retains instruction name, quote mint, quote reserves and additional fee fields. This improves future collection; it does not retroactively repair the December 25 tape.

The 51 non-SOL candidate rows include only three raw transactions available for direct inspection; those three use non-SOL quote mints. The other 48 remain candidates rather than confirmed quote-asset classifications. Keep the current strategy replay SOL-quoted only until a separate quote-reserve implementation is validated.

## Current engineering change: fee-model comparison

The latest four-session workflow used the historical fixed 95-bps fee assumption. The replay engine now also has an `event` fee mode that reads protocol and creator fee basis points from the corresponding TradeEvent. That mode is an approximation and does not yet add buyback, cashback, Block0, quote-transfer, priority-fee or variable network-cost accounting.

A follow-up workflow change now compares both `fixed` and `event` fee modes at 50/100/200/300 bps slippage, for both frozen-screen and all-mint diagnostic cohorts, on the same four archived sessions. It does not collect new data or alter the first-10-second entry boundary.

- Walk-forward comparison run: [51933795662](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51933795662) — in progress when this note was written.
- The first CI attempt exposed a test-fixture omission: the reconstructed-chain fixture lacked fee fields even though the raw TradeEvent rows had them. The fixture was corrected in commit `a068f41`; the follow-up validation was queued at inspection. This was a test-data issue, not evidence that the replay algorithm or dataset had failed. Verify the new validation and comparison run before recording results.

## Research decisions to preserve

1. Keep the first-10-second entry horizon frozen.
2. Keep exact reserve-chain exits; never interpolate gaps or invent a time exit.
3. Keep Mayhem and unknown-mode launches excluded under the existing fail-closed policy.
4. Keep frozen-screen results separate from all-mint diagnostic labels.
5. Keep SOL-quoted and non-SOL-quoted mints in separate accounting.
6. Treat wallet clusters, atomic batches, repeated sizing and creator flow as descriptive intelligence unless an independently executable edge is demonstrated.
7. Do not infer common ownership from wallet co-occurrence.
8. Do not enable live signing or real-money execution.

## Next work queue

### 1. Finish the fee-mode comparison

- Confirm validation #450 passes after the fixture correction.
- Confirm walk-forward run #12 completes successfully.
- Compare fixed versus event-fee outcomes by session, slippage and cohort.
- Report missing event-fee schedules explicitly; do not silently drop or impute them.
- Keep network fees and other fee components labelled as assumptions until independently measured.

### 2. Explain reserve-chain fragmentation

Use the existing four-session artifacts; do not immediately spend credits on another long collection.

- Measure continuity and isolation by `TradeEvent.ix_name`, buy/sell direction, quote mint, slot distance and session.
- Inspect whether missing edges cluster around newer instruction variants or quote-asset transitions.
- Separate same-slot ordering ambiguity from missing cross-slot intermediate events.
- Determine whether a second source of transaction ordering or reserve-state evidence is needed.

### 3. Handle non-SOL quote assets separately

- Confirm all 51 candidate rows with a future raw sample.
- Implement and test quote-reserve price reconstruction independently of the SOL path.
- Keep unsupported quote assets excluded from SOL strategy labels and disclose their cohort counts.

### 4. Independent validation before any strategy promotion

Only after data-quality and fee accounting are improved should a genuinely later untouched session be used to test frozen hypotheses. Do not tune on the existing four sessions. A strategy remains unapproved until its executable fixed-dollar entry/exit, fee schedule, latency, sellability and unresolved-tail behaviour are supported by independent evidence.

## Documentation map

- `README.md`: project scope, collector modes, output files and operational limitations.
- `research/FIRST_10S_RESEARCH_LOG.md`: chronological experiment history.
- `research/STRATEGY_MODULE_SCORECARD_FIRST_10S.md`: module-by-module promotion/rejection status.
- `research/THREE_SESSION_DYNAMIC_WALKFORWARD_RESULTS_2026-12-24.md`: three-session and four-session walk-forward results.
- `research/RESERVE_GAP_AUDIT_2026-12-25.md`: December 25 reserve-chain and collector coverage audit.
- This file: current status and ordered next steps as of December 26, 2026.


## Follow-up completed — event-specific fee comparison (2026-12-26)

The earlier run #12 is superseded. Its event-mode output was invalid because the replay tried to read exit fees from reserve-chain records that do not carry fee fields. The engine now joins the chain record's `input_line` to the original TradeEvent row; the regression test covers this exact case. Validation #456 passed.

Corrected run [#13 / 51934093250](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51934093250) completed successfully with artifact [17906449102](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51934093250/artifacts/17906449102). It reused the four existing sessions and made no new Helius requests.

At 1% slippage per side, the 1,206 all-mint diagnostic attempts produced:
- Fixed 95 bps: 1 TP, 34 SL, 1,171 unresolved.
- Event-specific protocol + creator fees: 1 TP, 67 SL, 1,138 unresolved.

The event mode's resolved entries/exits used 125 bps (95 protocol + 30 creator). The extra creator fee moves 33 additional cases across the modeled stop threshold, with no additional TP. At 0.5%, event mode adds one SL; at 2%, counts are unchanged; at 3%, it adds one SL. The frozen-screen cohort still has no TP, and the adaptive policy abstained on all 24,002 snapshots in every configuration.

Do not interpret the less-negative event-mode resolved mean as improved performance: the event-fee run resolves a different and larger near-stop subset. Most attempts remain unresolved. No strategy is approved.

Full results and assumptions: `research/EVENT_FEE_MODE_COMPARISON_2026-12-26.md`.

**Next work:** add explicit counts for later chain events skipped due to missing fee metadata, then audit reserve-chain fragmentation by instruction variant, quote mint and slot distance. Preserve frozen entry rules and no live execution.


## Follow-up completed — archived metadata coverage audit (2026-12-26)

The four original raw collection artifacts were downloaded and audited offline. No new Helius requests were made. Across 13,853 TradeEvent rows:
- Protocol/creator/buyback fee fields and quote_transfer_fee were non-null on all rows.
- transaction_index was null on all rows.
- trade_instruction_name, quote_mint, virtual/real quote reserves, block0_fee, cashback and holder_rewards were absent.
- generic instruction_name was `TradeEvent` on every row.
- 570 quote-only candidates occurred across 246 session-mint appearances; none of those mints had a valid SOL-reserve transition in the same session. Without quote_mint, these remain candidates, not confirmed quote-asset classifications.
- The selected raw transaction subset matched 5,109/13,853 TradeEvent rows (36.9%), so its instruction variant counts are not representative of the full stream.
- 943 events (6.8%) had combined protocol + creator fee schedules above 125 bps.

The current collector already attempts to retain transaction_index when supplied, trade_instruction_name, quote_mint, quote reserves and additional fee fields. These additions cannot repair historical artifacts. A future bounded session is needed to validate actual non-null coverage.

Full report: `research/ARCHIVED_TRADEEVENT_METADATA_COVERAGE_2026-12-26.md`. Reproducible script: `analysis/archived_tradeevent_metadata_audit.py`.

**Next:** plan a bounded parsed-stream metadata-validation collection only when collection budget is acceptable. Do not treat raw subset instruction counts as full-session prevalence; do not infer transaction ordering if transaction_index remains null.


## Follow-up completed — reserve-chain gap breakdown (2026-12-26)

Across the four archived tapes, 13,282 valid SOL-reserve events produced 12,070 chronological adjacent pairs: 6,149 exact and 5,921 mismatched. Of the mismatches, 751 (12.7%) were same-slot and 5,170 (87.3%) were cross-slot. Cross-slot distances: 968 at one slot, 1,803 at 2–5 slots, 1,504 at 6–20 slots and 895 over 20 slots. Median cross-slot receipt-time gap was 1,037ms. Median absolute implied gap movement was 205.3 bps, p90 1,440.2 bps.

This establishes that same-slot ordering uncertainty is not sufficient to explain reserve fragmentation. Missing intermediate reserve changes across different slots are the larger problem. The precise causes remain unknown because old artifacts lack outer instruction variant, quote mint and quote reserves. Keep exact-chain exits and do not interpolate.

Full report: `research/RESERVE_GAP_SLOT_BREAKDOWN_2026-12-26.md`.

**Next:** a bounded future parsed-stream capture should validate the collector's new instruction-variant and quote-asset metadata and test whether exact reserve continuity improves. Do not spend credits on another broad collection without a specific coverage objective.


## Follow-up completed — Parsed Streams event-cap safety (2026-12-26)

A code audit found that the workflow set `MAX_HELIUS_EVENTS=100000`, but Parsed Streams did not read or enforce it. The README's prior hard-cap statement was therefore inaccurate. No Helius collection was started while this was investigated.

The collector now:
- defaults to a 100,000 delivered-event cap and rejects invalid cap values;
- processes the notification that reaches the limit, records a `helius_event_cap_reached` event and stop reason, then shuts down;
- records the configured cap and whether it was reached in `collector_status.json`.

A per-run `max_helius_events` input is now exposed in `.github/workflows/collect-data.yml`, with positive-integer validation. Use 5,000 for the first budgeted metadata-validation run rather than the default 100,000. This is a client-side delivered-event limit, not a guaranteed exact billing ceiling; check the Helius dashboard.

- Collector syntax passed in validation [#473](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939000012).
- The first new test run exposed an over-escaped digit matcher; the new test caught it before any collection. The helper was corrected.
- Corrected helper and full existing test suite passed in [#476](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939063672).
- Workflow input/validation changes passed in [#478](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939123244).

Full audit: `research/HELIUS_EVENT_CAP_AUDIT_2026-12-26.md`.

**Next:** request approval for the bounded 15-minute Parsed Streams metadata-validation run with a 5,000-event cap and full compact TradeEvent capture. No new Helius credits have been consumed in this follow-up. Preserve the first-10-second entry horizon, exact-chain exits and paper-only status.


## Direction correction — resume core data and dynamic strategy research (2026-12-26)

The user explicitly requested removal of the Helius delivered-event cap and a return to the core work: collect data, review participant behaviour, derive dynamic bot rules, replay, and iterate. The cap was not part of the strategy objective and has been removed from the Parsed Streams collector and collection workflow.

The earlier event-cap audit is superseded. No event-count cap is to be added back unless the user specifically requests one. Keep the normal collection duration and session completion behavior. The collector still requires the configured `HELIUS_API_KEY` secret to connect; that is the API credential, not a cap.

The previous existing-data replay run [#61](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939000045) was cancelled during the reconstruction stage, so it produced no new strategy evidence. It must not be counted as a completed experiment.

## Immediate research sequence

1. Run a fresh 15-minute Parsed Streams collection with `trade_event_capture_seconds=0` so compact TradeEvents are retained for the full cohort; no MAX_HELIUS_EVENTS parameter or stop condition.
2. Audit actual notification coverage, all instruction variants, quote mints/reserves, fee fields, buyer/seller wallet identities, creator flows, reconnects and slot/time continuity.
3. Build launch-level outcomes and wallet histories from the collected data. Keep only causally available information at each decision time.
4. Test dynamic policies: early buyer breadth and persistence, net SOL flow, buy/sell acceleration, creator selling, wallet cohort quality, reserve depth/curve state, and adverse price/flow changes.
5. Derive exits from observed reserve/price path and changing sell pressure, not a fixed holding-time exit. Model fees and delayed execution; unresolved reserve paths remain unresolved.
6. Run chronological out-of-sample replay and compare each new policy against frozen baselines. Only promote rules that repeat across sessions.

Do not loosen existing thresholds merely to generate candidates. Report the number of eligible launches, candidates, fills, exits, unresolved outcomes, net returns and drawdowns. Update the research log and status after every completed run.

No live wallet signing or real-money execution.


## Active collection and dynamic-rule specification

The event cap is removed from the active collector and workflow. The temporary push trigger was used to start a single 15-minute Parsed Streams run, then removed so future collection runs are manual again.

- Collection: [run #12](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939600353)
- Triggered from commit: `83ebc9cb355096dc6b75aa319c03a5ca1b20210d`
- Configuration: 15 minutes, Parsed Streams, `trade_event_capture_seconds=0` (retain compact TradeEvents for each launch through session end), no delivered-event cap.
- At last check: collector step running; configuration and collector syntax passed. Validation after the cap removal also passed in [#493](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939600437).
- The workflow is manual-only again; the temporary push trigger has been removed.

The dynamic entry/exit research specification is now in `research/DYNAMIC_BOT_RULES_RESEARCH_SPEC_2026-12-26.md`. It prioritizes buyer breadth/acceleration, sell pressure relative to virtual depth, sell-burst absorption, higher-low confirmation, creator/early-wallet distribution, causal regime normalization, dynamic trailing protection and structural/flow invalidation. These are test hypotheses, not approved thresholds or live bot rules.

**After collection:** download the raw artifact, audit actual field coverage and reserve continuity, then run launch-level dynamic entry/exit replays with event-specific fees, network costs and realistic signal-to-entry delays. Do not count the cancelled replay #61 as evidence.


## Scope correction — deep participant intelligence is a primary objective (2026-12-26)

The project scope is broader than market-flow features and dynamic entries/exits. Wallet intelligence, creator/deployer intelligence, and participant relationship analysis are first-class research tracks. The dynamic strategy is the eventual consumer of this intelligence, not the sole research objective.

The expanded mandate is documented in `research/DYNAMIC_BOT_RULES_RESEARCH_SPEC_2026-12-26.md` and includes:

- Longitudinal wallet profiles: historical launch participation, point-in-time performance, sizing, timing, scaling, exits, execution quality, behavioural fingerprints, cold-start uncertainty, and changing roles.
- Creator/deployer histories: launch frequency and outcomes, funding provenance where observable, associated-wallet behaviour, initial distribution, creator selling, repeated operational patterns, and evidence-weighted risk estimates.
- Time-aware participant graph: direct funding/transfer/deployment evidence separated from behavioural correlations such as repeated co-arrival or coordinated trading. No common-ownership claims from co-occurrence alone.
- Launch/token intelligence: distribution, holder concentration, demand quality, curve/reserve progression, liquidity/migration and lifecycle outcomes.
- Cohort interaction research: who leads, follows, absorbs supply, distributes into demand, or exits together.
- Causal out-of-sample tests of wallet-only, creator-only, graph-only and combined intelligence against a market-flow-only baseline, with cold-start coverage and uncertain-link sensitivity reported.

The active 15-minute Parsed Streams run is only a collector/metadata validation sample. It cannot establish complete wallet or creator histories by itself. After its artifact is available, audit the captured fields first; then identify the minimum targeted public on-chain history needed to build longitudinal profiles. Keep data provenance, time availability, missingness and confidence attached to every feature. No live execution.


## Run #12 completed — participant intelligence coverage audited (2026-12-26)

Collection [run #12](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939600353) completed successfully and uploaded artifact `pumpfun-raw-51939600353-1` (artifact ID 17908963578; 29.0 MB compressed). The offline audit is documented in `research/PARTICIPANT_INTELLIGENCE_COVERAGE_AUDIT_RUN12_2026-12-26.md`.

Key measured coverage:
- 45,564 delivered notifications, zero duplicate notifications, 532 launch records.
- 10,569 compact TradeEvent rows across 135 traded mints and 1,967 participant wallets; 133 distinct creator values in the TradeEvent tape and 155 distinct launch creator values.
- 3,372 detailed raw transactions, matching 3,312 / 10,444 unique TradeEvent signatures (31.7%); raw subset contains 8,808 native-transfer edges and 4,402 token-transfer edges.
- 681 wallets appear across multiple mints in this sample; 59 creator values appear on more than one launch record, with a maximum of 32 launch records for one creator value.

Important blockers discovered:
- `transaction_index` remains null on all 10,569 TradeEvent rows; same-slot ordering is not resolved.
- `block_time` is null and all event timestamps are local confirmed-notification receipt times.
- TradeEvent creator versus launch creator agrees on only 6,345 / 10,569 rows (60.0%). Investigate creator-field semantics/decoder before creator attribution or creator-wallet scoring. Four launch records also have creator/create_user differences.
- Raw transaction detail is selective, not a representative census; do not use missing raw transfer edges as proof of no relationship.
- 359 Mayhem launches were excluded by current collector policy; 97 of 118 launches evaluated by the existing cohort filter were rejected.

**Next work is now participant intelligence, not threshold tuning:** (1) resolve creator identity-field mismatches per mint; (2) build wallet event histories and cross-session recurrence with point-in-time cutoffs; (3) build creator/deployer launch histories; (4) construct a typed time-aware funding/transfer/participation graph using direct evidence; (5) label historical wallet/creator outcomes only where executable paths and fee coverage support them; (6) test incremental out-of-sample value of wallet-only, creator-only, graph-only and combined features against market-flow-only baselines. No strategy or wallet reputation is promoted from this one short session.


## Cross-session wallet and creator recurrence (2026-12-26)

Downloaded and combined the five available session artifacts (Dec 22 three sessions, Dec 25, and Dec 26 run #12) for an offline recurrence audit. Across 24,422 compact TradeEvent rows and 4,365 launch records:
- 6,364 unique trader wallets; 471 appear in at least two sessions, 151 in at least three, and 25 in all five.
- 1,825 wallets appear on at least two distinct mints, 378 on at least five and 140 on at least ten.
- 1,249 unique launch creator values; 124 appear in at least two sessions, 40 in at least three and six in all five.

The latest report is `research/CROSS_SESSION_WALLET_CREATOR_RECURRENCE_2026-12-26.md`. This identifies a real longitudinal research cohort, but frequency and gross SOL flow are not measures of skill, capital or P&L. The five sessions have different capture horizons and selective raw-transaction retention, so all profile outputs must carry coverage flags and be calculated point-in-time to prevent future leakage.

Creator attribution remains a priority blocker: exact TradeEvent creator-to-launch creator equality ranges from 55.5% to 72.2% across the five sessions. Keep these fields separate until IDL semantics are resolved. Next: generate chronological wallet/creator profiles, then reconstruct per-launch executable outcomes where exact reserve paths and fee data support them; compare returning wallets and repeat creators against cold-start baselines.


## Creator identity semantics investigation — 2026-12-26

- Confirmed from Pump.fun's official documentation that create/create_v2 separates the `user` transaction signer/payer from the `creator` instruction argument; these may legitimately differ.
- Confirmed that the creator value on later TradeEvents is time-varying because Pump.fun supports creator-setting / creator migration operations. It must not be treated as the immutable original deployer.
- The previous 55.5%–72.2% cross-session equality rates between launch creator and TradeEvent creator are therefore not a valid parser-integrity metric. Preserve them as evidence that the old overloaded field was semantically ambiguous.
- Collector updated in commit `79f5683c9ea18231e98f8a67bea40bd1b2293913`: explicit `creator_arg`, `creator_arg_field`, `create_payer`, `trade_event_creator`; creator-update instruction names added to the filter; observations written to events.jsonl as `creator_update_instruction_observed`.
- Full explanation: `research/CREATOR_IDENTITY_SEMANTICS_AND_COLLECTOR_CORRECTION_2026-12-26.md`.
- Validation status: code committed; GitHub syntax/test workflow result still needs confirmation. Do not launch a collection until validation passes.
- Next: validate source; then run a short collection to confirm new fields and creator-update observation capture. Afterward build as-of wallet/creator profiles with no future leakage.


## Five-session participant profile experiment — 2026-12-26

- Added reproducible builder `analysis/build-participant-profiles.py`; included it in the CI Python syntax-check command.
- Processed five archived sessions: 24,422 TradeEvents and 4,365 launch records.
- Found 6,364 distinct TradeEvent user wallets; 471 appeared in at least two sessions, 151 in at least three, and 25 in all five.
- 1,825 wallets traded at least two mints; 378 traded at least five; 140 traded at least ten.
- Found 1,249 distinct declared launch creator addresses; 124 appeared in at least two sessions, 40 in at least three, and 6 in all five.
- 32 / 4,365 launches had create payer different from declared creator argument.
- TradeEvent creator differed from launch creator on 9,149 / 24,422 rows. At mint level, 185 observed mints began with a matching creator then later changed; 186 mints had multiple creator values. This supports time-varying creator-state handling, but does not reconstruct the cause for every mismatch.
- Outputs include retrospective wallet/creator tables, per-mint creator observations, and a strictly-prior-receipt-time wallet feature table. The latter is not chain-time ordering; transaction_index is null in archived TradeEvents.
- Full findings: `research/FIVE_SESSION_WALLET_AND_CREATOR_PARTICIPANT_PROFILES_2026-12-26.md`.
- Creator semantics and collector change: `research/CREATOR_IDENTITY_SEMANTICS_AND_COLLECTOR_CORRECTION_2026-12-26.md`.
- Local verification: profile builder passed `py_compile` and internal count assertions. GitHub Actions validation run has not yet been confirmed; do not treat CI as green until a run is visible.

- Follow-up source review caught and fixed an initialization-order issue in the new creator-observation block before collection: it now runs after slot is initialized. Fix commit `d1b22def50eb1c243651c725bcfadd015c8ae3dc`. CI for the final collector commit passed: run 51946093172 (success). The participant profile builder also passed CI in run 51946047728 (success). The later documentation-only commits have their own validation runs queued/in progress.


## Dynamic rules are a core objective — explicit project correction (2026-12-26)

Participant intelligence is one research input family, not the overall objective. The primary objective is a dynamic, adaptive paper-trading bot with evidence-backed entry, exit, risk, execution, regime adaptation and abstention rules.

New full specification: `research/DYNAMIC_RULES_AND_ADAPTIVE_PAPER_BOT_SPEC_2026-12-26.md`.

### Parallel workstreams that must advance together
1. Dynamic market regime detection and causal normalization.
2. Entry/opportunity discovery across market, flow, liquidity and participant features.
3. Dynamic exits: thesis invalidation, flow deterioration, volatility/depth-aware stops, trailing/profit protection.
4. Dynamic sizing and portfolio risk: depth, slippage, volatility, drawdown, correlated exposure and uncertainty.
5. Wallet/creator/relationship intelligence, with point-in-time features and incremental-lift tests.
6. Execution realism: curve quotes, event-specific fees, latency, slippage, failed/partial fills and sellability.
7. Adaptive rule lifecycle: shadow, promote, monitor, decay and retire with versioned configurations.

### Existing evidence that must constrain next experiments
- The earlier dynamic walk-forward abstained on all 24,002 snapshots in run #11. Treat this as a diagnostic: either evidence/coverage and conservative utility justify abstention, or the candidate/label/utility pipeline is too restrictive. Audit which reason dominates before changing thresholds.
- The three-session dynamic walk-forward produced zero paper candidates. It did not establish a positive strategy; reserve-chain fragmentation and unresolved exit paths limited executable labels.
- Prior naive early impulse, wallet-copy, co-arrival, post-sell recovery and broad flow rules failed independent replication or execution-cost tests. Preserve them as negative controls; do not rerun unchanged or retune against the same holdout.
- The existing dynamic regime experts use structural hypothesis weights, not learned coefficients. They must be compared against simple market-only and flow-only baselines, not treated as a validated model.
- Participant recurrence is descriptive until it proves incremental value over market-only rules.

### Immediate next sequence
1. Inspect run #11's zero-candidate reasons by stage: no feature coverage, unknown regime, insufficient calibration, non-positive utility, execution constraints, or missing labels. Quantify counts, not just the final abstention total.
2. Build a broad, reproducible experiment matrix on the same eligible launches: market/curve-only, flow-only, dynamic regime-only, participant-only, creator-only, execution/liquidity-only, and combinations.
3. For each viable entry family, compare dynamic thesis-invalidation, flow/volatility/depth-aware exits, trailing exits, fixed TP/SL and time-exit baselines with realistic costs.
4. Add uncertainty-aware sizing and drawdown controls; compare fixed and adaptive sizing.
5. Test on chronological holdouts and cold-start cohorts. Keep the final holdout untouched.
6. Only collect more data when a measured gap blocks a specific experiment.

No fixed win rate, trade count or holding duration is a target. The aim is robust net expectancy and controlled tail risk, including abstaining when conditions are poor. No live trading.


## Five-session dynamic rule walk-forward — 2026-12-26

- Integrated the latest completed collection run 51939600353 as chronological session five. Workflow run 51948355510 passed; artifact ID 17912755706.
- Five sessions now contain 1,817 launch records; 1,312 launches have first-10-second features, 505 have no feature rows. The evaluator processed 26,212 feature snapshots at each configuration.
- Across fixed/event fee modes and 50/100/200/300 bps adverse slippage per side, the conservative regime policy produced zero paper candidates and abstained on all 26,212 snapshots.
- Five-session feature-bearing replay cohort: 1,308 labels. At 100 bps per side with event-specific protocol + creator fees: 120 resolved (16 TP, 104 SL), 1,188 unresolved; resolved mean -6.17%, median -5.29%. Unresolved paths are 90.8%, so resolved-only statistics are selection-biased.
- At the latest session alone, event-fee 100 bps replay produced 112 attempts, 53 resolved (15 TP / 38 SL), 59 unresolved; resolved mean -2.41%, median -5.27%. This is not a profitable edge.
- Latest-session 2s regime breakdown is exploratory only: organic expansion 6 TP / 24 SL / 16 unresolved; whale impulse 6 TP / 9 SL / 20 unresolved; exhaustion 3 TP / 3 SL on only six attempts.
- Event-fee replay robustness fix: reserve-chain event records now embed protocol/creator fee fields, and replay falls back to these fields when the source-line join is missing. Regression test deliberately breaks the line join. CI passed in run 51948355417.
- Full report: `research/FIVE_SESSION_DYNAMIC_RULE_WALKFORWARD_AND_FEE_SENSITIVITY_2026-12-26.md`.

### Important dynamic-rules gap

The current evaluator is a regime classifier, not yet the complete adaptive trading policy. It still evaluates one entry family (first external buy after the 2-second checkpoint and two-slot wait), fixed +8% TP / -5% SL, and fixed stake. It has not yet tested dynamic thesis-invalidation exits, flow-exhaustion exits, volatility/depth-aware trailing stops, adaptive position sizing, or portfolio exposure controls.

Next core experiment is full-lifecycle causal features on exact linear reserve chains, followed by a matched replay of multiple dynamic exit families and risk-sizing policies with event-specific fees and realistic slippage. Do not loosen the abstention threshold or tune against the five sessions. Use a later sixth session as untouched confirmation.


## Follow-up completed — preliminary dynamic exit replay (2026-12-26)

A matched exploratory replay used the two sessions with longer full-lifecycle tapes (December 25 and December 26). It compared the historical fixed +8% / -5% baseline with a hard-cap prototype, peak trailing protection, flow-exhaustion exit, and a combined dynamic rule. All policies used the same 78 exact-linear-chain entry candidates, event-specific protocol + creator fees, and next-observed-chain-state execution at 50/100/200/300 bps adverse slippage per side.

At 100 bps, fixed baseline resolved 66/78 (mean resolved net -3.43%); combined dynamic resolved 55/78 (mean -8.08%); trailing resolved 26/78 (mean +7.31%); flow exhaustion resolved 27/78 (mean +13.25%). Trailing/flow resolved-only means are selection-biased because 52 and 51 entries respectively remained unresolved. The Dec 25 session had no trailing or flow exits; most positive trailing/flow outcomes came from Dec 26. No policy is promoted.

The -8% hard-cap prototype had a mean resolved outcome of -14.17% at 100 bps because the next executable chain event can gap beyond the trigger. A stop boundary is not a guaranteed fill price.

Full methods, per-session results, slippage sensitivity and limitations: [PRELIMINARY_DYNAMIC_EXIT_REPLAY_2026-12-26.md](PRELIMINARY_DYNAMIC_EXIT_REPLAY_2026-12-26.md).

**Next:** improve matched cohort coverage accounting; implement volatility/depth-aware stops, thesis invalidation, dynamic trailing/flow exits with a hard risk budget; add portfolio drawdown and overlapping-position simulation. Keep the next later full-tape session untouched for confirmation. The first three shorter sessions are not equivalent full-lifecycle exit datasets.


## Reproducible matched dynamic-exit replay implementation — 2026-12-26

- Added `analysis/dynamic-exit-replay.py`, which reuses the frozen entry-screen and exact linear-chain input from `analysis/strict-chain-curve-replay.py` and compares seven exit policies on the same matched entry cohort: fixed +8/-5 baseline, hard loss cap, volatility-tightened stop, flow/thesis invalidation, trailing protection, flow exhaustion, and combined dynamic exits.
- Trigger/fill separation is explicit: an exit trigger is observed on one chain event, while the simulated fill requires a later-slot eligible state. Same-slot fills are not assumed because transaction indexes are unavailable.
- Added coverage counts for screen passes, missing entry-chain paths, missing entry fee schedules, quote failures and matched entries. Every policy reports resolved/unresolved counts, unresolved reasons, lower-tail resolved return, worst resolved return, exit reasons, and trigger-to-fill gap.
- Added unit tests for external-flow attribution, unresolved accounting, and next-later-slot execution. CI validation passed in run [51951650039](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51951650039); Python syntax compilation and the complete test suite succeeded.
- Added the new script to the validation workflow's Python compilation list.
- **Not yet run against the archived session files in this turn:** those local artifacts are not mounted in the current workspace. The earlier 78-entry preliminary results remain exploratory and are not being represented as a rerun of this committed implementation.
- Limitations remain explicit: constant-product quote approximation, fixed network-fee assumption, missing priority/rent and some instruction-specific costs, creator-field mismatch affecting external-flow classification, no portfolio sizing/drawdown simulation, and no calibration/promotion of any policy.

### Immediate next tasks
1. Run this committed evaluator on the two archived full-lifecycle sessions and reconcile its outputs against the earlier 78-entry notebook prototype; investigate any differences before trusting the new results.
2. Add explicit per-mint coverage accounting from launch universe through entry selection and chain reconstruction, including ambiguous/disconnected components.
3. Add position-level depth/impact estimates and test stop boundaries against actual executable sell quotes for the position size.
4. Add portfolio-level overlapping-position, capital, and drawdown replay; only then evaluate adaptive sizing.
5. Resolve creator identity semantics before relying on creator-filtered flow or creator intelligence.


## Reproducible dynamic-exit replay across sessions 4 and 5 — 2026-12-26

- Committed evaluator: `analysis/dynamic-exit-replay.py`; it compares fixed, hard-cap, volatility stop, thesis invalidation, pure trailing, pure flow exhaustion, capped trailing/flow, legacy combined and integrated combined policies on matched entries.
- Replayed both full-lifecycle archives at 50/100/200/300 bps adverse slippage per side with event-specific protocol + creator fees. Session 4 workflow: [51952482486](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482486), artifact `17912679945`. Session 5: [51952482460](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482460), artifact `17913319900`. Latest syntax and unit-test validation: [51952482537](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482537), success.
- Session 4: 73 all-mint entry candidates map to a linear chain, but 46 have no post-entry chain states, 15 have only 1–2 states, and 12 have at least 3. Only 24 have a later-slot successor. The earlier 78-entry notebook cohort's 24 session-4 entries correspond to this later-slot-covered subset.
- Session 5: 54 matched entries; all have at least 3 post-entry chain states (median 52.5; max 1,035), and all have a later-slot successor.
- At 100 bps, fixed baseline was negative in both sessions: session 4 resolved 15/73 (mean -5.56%); session 5 resolved 52/54 (mean -2.65%). Pure trailing and flow exhaustion each resolved 0/73 in session 4. In session 5 they resolved 27/54 each, with positive resolved-only means (+7.06% and +14.01%) but 50% unresolved coverage; do not treat these as expectancy.
- At 100 bps, integrated combined (hard cap + volatility + trailing + flow + thesis) resolved 7/73 in session 4 (mean -6.75%) and 50/54 in session 5 (mean -4.33%). It did not establish a stable edge or beat the fixed baseline consistently. The nominal -8% hard cap reached a worst resolved net loss of -52.58% in session 5 because execution can gap through the trigger.
- Across all four slippage settings, pure trailing/flow still had no session-4 triggers; session-5 resolved-only means stayed positive but unresolved exposure remained about half. The integrated combined policy remained negative in both sessions. No policy is promoted.
- Full methodology, entry coverage, all policy results, sensitivity tables and limitations: `research/REPRODUCIBLE_DYNAMIC_EXIT_REPLAY_SESSIONS_4_5_2026-12-26.md`. Original notebook results are preserved separately in `research/PRELIMINARY_DYNAMIC_EXIT_REPLAY_2026-12-26.md`.

### Next
1. Reconcile remaining differences between the original notebook prototype and committed evaluator at the per-mint level; retain the reproducible evaluator as the source of truth after reconciliation.
2. Add executable sell-depth/position-impact measures and portfolio capital, overlapping-position and drawdown replay before dynamic sizing.
3. Continue creator/payer/trade-event identity timeline work; do not use mutable TradeEvent creator as an immutable launch creator. Prove wallet/creator features add incremental value over market/flow baselines.
4. Freeze a candidate rule family before using the sixth session as untouched confirmation. Do not tune on that holdout.


## Dynamic sizing and creator-identity collector correction — 2026-12-26

### Position-size experiments

- Extended \`analysis/dynamic-exit-replay.py\` with fixed-stake sensitivity ($0.25/$0.50/$1/$2/$5) and \`--sizing-mode depth_cap\`, which selects the largest stake under a specified immediate curve-liquidation-impact cap.
- Replayed depth caps of 5/10/20/50 bps at 100 bps adverse slippage per side on sessions 4 and 5. The depth cap changes actual stake by entry reserve depth, but the integrated combined exit remains negative in both sessions (about -6.4% to -6.7% session 4; about -4.0% to -4.2% session 5 at the tested caps). It is not an approved sizing rule.
- Fixed stake has no monotonic relationship with resolved mean. $1 was least negative for the fixed baseline in session 5; session 4 preferred neither the smallest nor largest size. No optimal stake is inferred.
- Full tables and caveats: \`research/REPRODUCIBLE_DYNAMIC_EXIT_REPLAY_SESSIONS_4_5_2026-12-26.md\`.
- Depth-cap tests and syntax validation passed in [run 51953049447](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953049447). Session 4/5 sensitivity workflows succeeded in [51953064349](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953064349) and [51953059346](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953059346).

### Creator identity / instruction semantics

- Audited Pump creator instructions and events against the public creator-fee documentation and a published IDL snapshot. Key distinction: \`set_creator\` has a creator argument; \`set_metaplex_creator\` and \`migrate_bonding_curve_creator\` do not. \`SetCreatorEvent\` and \`SetMetaplexCreatorEvent\` carry creator values, but the archived Parsed Streams payload does not contain separate decoded event/log data.
- Fixed collector observation parsing: mint is now extracted from the named decoded account role (not only args); explicit creator args are distinguished from instructions requiring follow-up TradeEvent/state confirmation; transaction status is recorded; unsupported \`admin_cto\` / \`admin_cto_pool\` names were removed; legacy \`admin_set_creator\` is retained as legacy only.
- Added \`collector/creator-updates.mjs\` and \`analysis/test-creator-update-parser.mjs\`; CI validates the parser and the collector helper. Relevant successful validation runs: [51952881675](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952881675), [51952931536](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952931536).
- Full IDL audit and limitation notes: \`research/CREATOR_IDENTITY_SEMANTICS_AND_COLLECTOR_CORRECTION_2026-12-26.md\`.
- Fresh collection is still required to validate actual live payload fields. The sixth session remains reserved as untouched confirmation; no new collection was started in this pass.

### Immediate next tasks

1. Extend portfolio replay: simultaneous positions, same-slot entry/exit ambiguity, available capital, peak-to-trough drawdown and terminal mark-to-market for unresolved positions. Keep missing data distinct from a valid hold.
2. Make sell-impact estimates path-dependent and position-size-specific; the current depth cap only checks entry-state immediate liquidation impact.
3. Build creator-state timelines from create arguments, creator-update observations and subsequent TradeEvent creator values, with point-in-time validity intervals and explicit unknown states.
4. Compare wallet/creator/relationship features against market-only and flow-only baselines; preserve identity ambiguity and prove incremental lift.
5. Freeze the candidate rules before the sixth untouched session. Do not tune on it.


## Concurrent-position exposure audit — 2026-12-26

- Added portfolio exposure accounting to the dynamic-exit evaluator: peak concurrent positions and committed stake, unresolved capital at tape end, unpriced unresolved exposure, last-mark PnL estimates and realized-only PnL drawdown.
- Same-slot convention is conservative: entries are committed before exits; realized PnL is aggregated by slot to avoid arbitrary ordering.
- At 100 bps on session 5, pure trailing and flow-exhaustion each leave 27 of 54 positions open (peak $27 committed stake). Their resolved exits realize +$1.91 and +$3.78, but unresolved last-mark PnL estimates are -$8.00 and -$7.92 respectively. The terminal mark estimates are therefore about -$6.09 and -$4.14, before any further costs; not actual exits, but a strong warning against resolved-only interpretation.
- On session 4, pure trailing and flow leave all 73 entries unresolved, with $73 committed and $46 of that unpriced due to missing post-entry states. The integrated combined policy leaves 66 unresolved, also including the same $46 unpriced. Full terminal PnL is not identifiable from this session.
- Fixed baseline session 5 has a much smaller peak of 4 concurrent positions / $4 committed and 2 unresolved; its realized PnL is -$1.38 and the unresolved last-mark estimate is -$0.10.
- Full tables and limitations: \`research/REPRODUCIBLE_DYNAMIC_EXIT_REPLAY_SESSIONS_4_5_2026-12-26.md\`.
- This is an exposure diagnostic, not a full portfolio equity curve. Realized-only drawdown excludes open-position mark-to-market; full drawdown still needs reliable global event ordering and path marks for all open positions.
- Portfolio accounting tests and Python/Node validation passed in [run 51953303876](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953303876). Replays with exposure output: session 4 [51953293161](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953293161), session 5 [51953293205](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953293205).

### Next portfolio tasks

1. Build a global slot-bucket mark-to-market curve for all open positions, keeping same-slot entry/exit order ambiguous and stress-testing both orderings.
2. Add capital budget, max concurrent positions, correlated exposure and portfolio stop rules; do not confuse a per-position loss trigger with a portfolio loss guarantee.
3. Carry unresolved positions to the end of each tape with explicit last-mark age and unpriced-state accounting.
4. Use the sixth session only after freezing the full candidate policy; no tuning against it.


## Global slot-bucket mark-to-market extension — 2026-12-26

- The evaluator now stores entry liquidation marks and subsequent per-position reserve marks internally, aggregates them by global slot, then processes exits. Same-slot convention is entries first, marks second, exits last; cross-mint ordering inside a slot is not invented.
- Session end for mark-age calculations is now the maximum slot across all linear reserve chains, not just chains containing selected entries.
- At 100 bps, session-5 pure trailing realizes +$1.91 but its 27 unresolved positions carry -$8.00 in last-mark PnL, giving an estimated realized-plus-open-mark result of -$6.09. Pure flow realizes +$3.78 but unresolved marks are -$7.92, giving -$4.14. Both policies have median unresolved mark age of 701 slots and maximum 2,906.
- Integrated combined session-5 result is -$2.21 including unresolved marks; fixed baseline is -$1.48. Integrated combined still does not beat the fixed baseline.
- Session 4 remains unidentifiable at portfolio level: 46 positions have no post-entry marks and $46 of unpriced post-entry stake. Their entry marks are carried only as stale placeholders; median age for unresolved marks is roughly 4,916–5,094 slots and maximum 8,325.
- Full results: \`research/REPRODUCIBLE_DYNAMIC_EXIT_REPLAY_SESSIONS_4_5_2026-12-26.md\`; replay artifacts from [session 4 run 51953785134](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953785134) and [session 5 run 51953785148](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953785148).
- Test suite and syntax validation passed in [run 51953823194](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51953823194).
- The mark-to-market curve remains a diagnostic, not executable account equity: it carries last observed quotes, can be stale, and has no guaranteed fill. Same-slot ordering across different mints remains ambiguous.

### Next
1. Add path-dependent executable sell-impact and stale-mark decay/stress tests.
2. Add portfolio capital budgets, maximum concurrent positions, correlated exposure and drawdown stop controls.
3. Continue creator-state timeline construction from create args, creator-update instruction observations and subsequent TradeEvent creator values.
4. Preserve session six as untouched confirmation after the complete candidate policy is frozen.


## Creator-state timeline built from archived session 5 — 2026-12-26

- Added \`analysis/build-creator-state-timeline.py\` and tests. The replay-existing workflow now produces creator observations, slot-bucket intervals and strict-prior receipt-time features from launches, TradeEvents and creator-update instruction observations.
- Replayed the existing session-5 archive without Helius calls: [workflow 51954491227](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51954491227), artifact \`17914642404\`.
- 532 launch records and 10,569 TradeEvents. 135 launch mints have TradeEvent rows carrying creator values; 397 launch mints have no TradeEvent rows in this archive.
- On the 135 mints with TradeEvent rows, the first observed TradeEvent creator matched the declared create creator on 119 and differed on 16. This is ordered by slot then receipt time, not proven within-slot execution order.
- 26 mints have multiple TradeEvent creator values; 23 have multiple distinct known creator-state intervals; four same-slot intervals remain ambiguous. Do not collapse these into one immutable creator label.
- 10,569 strict-prior receipt-time as-of rows were generated; 10,367 have a prior creator state, two are same-receipt-time ambiguous, and the remainder have no prior state. Receipt time is not block time.
- The archive has zero creator-update instruction observations because it predates the new parser. The new collector parser is implemented and CI-tested, but needs a future collection to validate actual live decoded payloads.
- Full results: \`research/CREATOR_STATE_TIMELINE_RUN12_2026-12-26.md\`.
- Keep the sixth session as untouched strategy confirmation. Do not collect/use it for threshold tuning; the next collection after candidate freeze should validate the creator-update parser as well.

### Next creator-intelligence tasks

1. Merge future successful creator-update instruction observations with subsequent TradeEvent creator values; keep explicit candidates unconfirmed until state evidence arrives.
2. Build wallet-to-creator and payer-to-creator point-in-time relationship features without assuming common ownership.
3. Test creator-state and wallet features against market-only and flow-only baselines for incremental lift.
4. Preserve same-slot unknown states and no-TradeEvent mints as missing evidence, not negative evidence.


## Wallet relationship graph and token handoff research — 2026-12-26

- Added \`analysis/build-wallet-relationship-graph.py\` and integrated it into archived dataset replay. It emits wallet trade profiles, native/token transfer edges, fee-payer relationships and verified same-transaction buy-then-token-handoff candidates.
- Offline replay of run12 archive: [workflow 51955532722](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51955532722), artifact \`17915017452\`. Validation: [run 51955546475](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51955546475), successful.
- Raw coverage remains 3,312 / 10,444 TradeEvent signatures (31.71%); 3,372 raw transaction details, 928 fee payers, 8,808 native transfers and 4,402 token transfers.
- No strictly pre-first-trade native transfer was found in the raw subset; 93 same-slot native transfers remain ambiguous, 632 were post-first-trade. No pretrade creator-to-trader native transfer was found. This is a coverage limitation, not proof that funding relationships do not exist.
- Fee-payer mismatches: 364 events, 178 payer/trader/mint groups, 81 unique payer/trader pairs, 29 fee payers and 79 trader wallets. 42 pairs repeat across at least two signatures; nine repeat across at least five. Several payers serve many trader wallets, making fee-payer identity a strong execution-infrastructure feature candidate, not proof of common ownership.
- Token transfer edges involving known traders: 4,113; only 24 have both endpoints known traders, nine are non-self transfers. One clear pre-first-trade handoff pattern was found: wallet 7JCe…TBgd8k transferred 535,726.755799 tokens to 8zk…Ui4wF in three transactions after its own buys; the recipient's first observed action was a sell 199 slots after the last transfer. Raw instruction order confirms buy_v3 before the matching transfer_checked in all three transactions.
- This is one candidate distribution/delegated-wallet pattern, not proof of common ownership or a validated trading edge. Replication is required.
- Full report: \`research/WALLET_RELATIONSHIP_GRAPH_RUN12_2026-12-26.md\`.
- Next data requirement: targeted wallet-history backfill for selected repeated fee-payer/trader pairs and the handoff wallets, including transaction ordering, native/token transfers, fee payer and instruction/account roles. Keep this separate from the sixth untouched strategy holdout. No new collection was started in this pass.

### Next wallet-intelligence tasks

1. Track the repeated fee-payer pairs across a second independent session; compare instruction mix, entry timing and subsequent outcomes.
2. Replicate buy-then-transfer-to-seller patterns; quantify transfer-to-first-sell lag and whether recipient sells are profitable after costs.
3. Collect targeted wallet histories to test pretrade native funding; current raw subset cannot answer it.
4. Add wallet/creator/fee-payer features to matched ablations against market-only and flow-only baselines.


## Targeted wallet funding-network backfill — 2026-12-26

The earlier statement that no pre-first-trade native funding was visible applied only to the partial raw-transaction subset attached to TradeEvent signatures. A separate targeted Helius address-history backfill has now found direct pretrade SOL transfers.

- Backfill and decoder workflows:
  - Run12 pretrade cohort: [51956407275](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51956407275).
  - First transfer analysis: [51957055688](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51957055688).
  - Counterparty follow-up: [51957288145](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51957288145); analysis [51957415130](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51957415130).
  - Funding-source/recipient follow-up: [51957751573](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51957751573); analysis [51958007588](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51958007588).
- Five direct pretrade SOL transfers to traders were found in the first cohort: four sender/recipient pairs, 0.050328394 SOL total. Agm→Ded (0.02 SOL) and FHpc→FPr (0.046703075 SOL across three transfers) are especially notable; the table in the full report records all five events.
- The follow-up established ARu4 received 0.935281886 SOL in 72 transfers from 54 source addresses before its first observed trade. It also revealed large two-way flows with EjaQw8, a transfer chain from Dii6 through E25R3 to ARu4, and four ARu4→8EY transfers totalling 1.482952583 SOL before 8EY's first observed buy.
- Agm and FHpc appear as non-trader fee-payer/funding participants. ARu4 is a trader and a high-connectivity transfer hub. These patterns do not prove common ownership or intent.
- The same-transaction ordering check prevented a false pass-through inference: a 6o29→AaVk transfer occurred earlier in the transaction than ARu4→6o29, despite the equal amounts.
- Full findings and caveats: \`research/TARGETED_WALLET_FUNDING_NETWORK_RUN12_2026-12-26.md\`.

### Next

1. Replicate the Agm/FHpc/ARu4 relationships in an independent session, using only pre-entry information.
2. Add point-in-time pretrade funding, funder diversity, fee-payer reuse, transfer-to-first-buy lag and token-handoff features.
3. Test incremental lift against market-only and flow-only baselines. Do not promote from one session.
4. Keep the sixth session untouched for final confirmation. These are historical backfills, not a sixth-session collection.


## Prior-session wallet sell-behaviour experiment — 2026-12-26

A chronological participant-behaviour test is now reproducible:

- Prior wallet profiles: Dec 25 session 4 first-10-second behaviour.
- Current launch features: Dec 26 session 5 first-10-second activity.
- Workflow [51962057363](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51962057363) completed successfully; artifact [17917351638](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51962057363/artifacts/17917351638).
- 187 prior-session wallets received a sell-behaviour profile; 86 current mints had a later mark; 46 mints included at least one historically profiled wallet.
- The SOL-volume-weighted historical sell fraction of early current wallets had Spearman correlation -0.468 with the later receipt-time reserve-mark return (46 mints). Controlling for current first-10-second net SOL flow, the partial Spearman correlation was -0.336.
- Fifteen mints had at least one early participant whose prior sell fraction was >=50%; their later mark-return median was -38.80%, versus -6.35% for the other 71 mints.

This is an adverse association worth testing, not a proven edge. The future mark is a receipt-time virtual-reserve mark, not an exact continuous-chain quote or executable exit. The sample has only two sessions, 46 known-wallet mints, overlapping wallet observations and no significance test. Do not promote the 50% threshold or use this as a live veto.

Full method and caveats: \`research/PRIOR_SESSION_WALLET_SELL_BEHAVIOUR_2026-12-26.md\`.

### Next research

1. Expand prior-wallet profiles to all four pre-holdout sessions, with strict chronological/as-of updates; never use later session activity to score an earlier signal.
2. Add time-to-first-sell, partial/near-full token distribution, re-buy after sell, and repeated cross-mint behaviour as separate features.
3. Re-test on the same exact-chain executable cohort as the market/flow baseline; report coverage, unresolved exits and downside-tail changes.
4. Add creator-history and creator-state features separately; do not merge declared creator, create payer and TradeEvent creator into one identity.
5. Freeze the candidate feature definitions before the sixth untouched confirmation session.


## Expanded wallet intelligence — four prior sessions (2026-12-26)

The missing raw archives for the December 22 16:19 and 17:19 sessions were recovered, and the December 22 14:35 archive was re-used. A chronological historical profile was built from the first 10 seconds of sessions 1–4, then evaluated against first-10-second features and later receipt-time marks in session 5. No new Helius collection calls were made.

- Prior first-10-second TradeEvent rows: 9,048 (2,757 + 1,981 + 2,895 + 1,415).
- Historical wallets with usable profiles: 1,387.
- Session 5 mints with a later mark: 86; those with at least one prior-profiled wallet: 52.
- Spearman association with later receipt-time reserve-mark return: current early net SOL -0.773; prior wallet sell fraction -0.404; prior first-sell latency -0.247; prior re-buy-after-sell share -0.234; high-prior-seller SOL-volume share -0.190.
- Fourteen mints had a prior high-sell-fraction participant (>=50%); median later mark return -39.78%, versus -7.19% for the other 72.

The adverse wallet-history association persists but is weaker than the early net-flow association. The data does not yet establish incremental lift, executable PnL, causality or statistical significance. The 50% grouping is descriptive only, not an approved veto. Session 5 is not the untouched sixth-session confirmation.

Reproducible script: `analysis/four-session-wallet-intelligence.py`. Full method and limitations: `research/FOUR_SESSION_WALLET_INTELLIGENCE_2026-12-26.md`.

### Next
1. Run a matched exact-reserve-chain executable-outcome comparison for market/flow-only, wallet-only and combined features, retaining unresolved outcomes.
2. Keep unknown-wallet coverage explicit; do not treat unknown wallets as low risk.
3. Continue creator-history and creator-state research separately from wallet scoring.
4. Freeze definitions before the sixth untouched session; do not tune on session 5 and call it holdout validation.


## Selective entry and abstention audit — 2026-12-26

The user's requirement is explicit: the bot does not need to buy every launch, and passing a screen does not guarantee success. Abstention is a valid action. The objective is robust net expectancy and risk control, not 100% accuracy or maximum trade count.

The existing five first-two-second binary checks were evaluated unchanged against the exact-linear-chain fixed +8%/-5% baseline on sessions 4 and 5 (event-specific protocol + creator fee; 100 bps adverse slippage per side; $1 nominal stake):

- No filter: 127 matched entries, 67 resolved, 60 unresolved, 16 positive / 51 negative resolved, realized paper PnL -$2.21.
- All 5 checks: 4 matched entries, 2 resolved, 2 unresolved, 1 positive / 1 negative resolved, realized paper PnL +$0.03. Too few resolved observations to infer an edge.
- At least 4 of 5: 35 matched entries, 25 resolved, 10 unresolved, 6 positive / 19 negative, realized paper PnL -$1.02.
- At least 3 of 5: 100 matched entries, 56 resolved, 44 unresolved, 13 positive / 43 negative, realized paper PnL -$1.94.

The existing screen can reduce activity but has not demonstrated a robust edge. Do not turn it into a mandatory all-five gate or treat a pass as an automatic buy. The next bot design must separate hard safety vetoes, continuous setup assessment, entry confirmation, adaptive sizing, dynamic position management and abstention. Report accepted opportunities and good opportunities missed, alongside rejected bad outcomes, unresolved exposure, costs and session/regime variation.

Reproducible audit: `analysis/selection-abstention-audit.py`; report: `research/SELECTIVE_ENTRY_AND_ABSTENTION_AUDIT_2026-12-26.md`; tests: `tests/test_selection_abstention_audit.py`.

### Next strategy work
1. Build a continuous evidence score rather than treating the five checks as five mandatory gates; keep hard execution/data safety conditions separate.
2. Compare flow-only, market-only, participant-only, creator-only and combined evidence on identical exact-chain entry cohorts.
3. Include abstention opportunity cost and report coverage/quality curves without selecting thresholds on the sixth untouched session.
4. Keep dynamic sizing and TP/SL conditional on changing liquidity, flow, volatility, participant distribution and executable liquidation depth.


## Session-5 creator-flow incremental-value audit — 2026-12-26

A new matched 86-mint analysis joined the session-5 10,000 ms dynamic-feature snapshot to the existing later receipt-time reserve-mark outcome cohort.

- Creator net sell (positive means creator sells exceed buys) vs later mark return: Spearman **+0.444**, n=86.
- Early external net SOL vs later mark return: Spearman **-0.818**, n=86.
- Creator net sell controlling for ranked early external net SOL: partial rank correlation **+0.078**, n=86.
- Prior-session wallet sell fraction vs later mark return: Spearman **-0.399**, n=52.
- Creator-flow groups are small/unbalanced: 10 net-selling mints (median return -0.97%), 65 net-buying mints (median -17.17%), 11 with no net flow (median -8.47%).

**Conclusion:** the raw creator-flow relationship is largely redundant with early external flow in this one-session cohort. It is not evidence that creator selling is bullish, and it is not an approved entry/exit signal or hard veto. Creator identity is still provisional because TradeEvent creator semantics are not fully reconciled. This is a reserve-mark association, not executable PnL; no independent holdout was used.

Reproduction: `analysis/creator_flow_incremental_audit.py`; report: `research/SESSION5_CREATOR_FLOW_INCREMENTAL_AUDIT_2026-12-26.md`; tests: `tests/test_creator_flow_incremental_audit.py`.

### Updated next strategy work
1. Extend the matched market/flow vs wallet vs creator comparison to exact-chain executable outcomes, retaining every unresolved entry.
2. Test creator history, funding/fee-payer relationships and observed creator state separately; do not collapse them into one identity score.
3. Preserve the sixth session as untouched confirmation. The current creator-flow analysis is exploratory and must not be used to tune a sixth-session threshold.
4. Continue dynamic TP/SL and sizing only against executable successor states, with hard loss budgets and explicit unresolved exposure.


## Matched intelligence-layer executable-outcome audit — 2026-12-26

The five-session archive was re-joined by mint/session using the **2,000 ms pre-entry feature snapshot** and the existing event-fee, 100 bps-per-side strict exact-linear-reserve-chain replay. Later snapshots were excluded to avoid post-entry leakage.

- Matched: **1,308**; no-entry abstentions: **879**; actual entry attempts: **429**; resolved: **120**; unresolved after entry: **309**.
- Resolved-only pooled Spearman: creator net sell **-0.267**, wallet recurrence **+0.210**, unique buyer rate **+0.206**, same-slot buyer breadth **+0.193**, effective buyers **+0.188**, net buy depth **-0.065**, price impact **+0.008**.
- Partial rank correlation controlling for net buy depth + unique buyer rate: creator net sell **-0.128**, wallet recurrence **+0.049**, price impact **-0.075**, price reclaim **-0.045**, sell depth **-0.209**, top-buyer share **+0.136**.
- Creator and flow correlations change direction by session; session sample sizes are small. These are resolved-only associations, not whole-cohort expectancy or causal effects.

**Decision:** no market, flow, wallet or creator feature is promoted to a buy rule, veto or fixed score. The 309 unresolved entered paths prevent a robust whole-entry-cohort edge claim: 283 have zero later continuous reserve states and 26 have observed later states without a TP/SL trigger. The other 879 records are no-entry abstentions, not unresolved positions. The matched comparison is useful as a diagnostic, not a production decision policy.

Reproduction: `analysis/matched_intelligence_executable_audit.py --archive five-session-walkforward-data.zip --output matched-intelligence-audit.json`; tests: `tests/test_matched_intelligence_executable_audit.py`.

Next: improve exact-chain exit coverage and classify unresolved reasons; then compare dynamic exit and sizing methods on identical entry cohorts with unresolved exposure retained. Keep the sixth session untouched for independent confirmation.


## Adaptive trailing stop-loss experiment — 2026-12-26

Added and replayed two adaptive trailing stop-loss variants on the same session-4/5 entry cohorts, at 50/100/200/300 bps adverse slippage per side. The stop is monotonic and can only tighten; it uses peak executable net liquidation, recent mark volatility, estimated position-specific sell impact deterioration and negative external sell flow, with an -8% nominal hard floor.

At 100 bps:
- Fixed +8/-5: 67 resolved / 60 unresolved, resolved mean -3.30%, worst -25.85%.
- Legacy pure trailing: 27 resolved / 100 unresolved, resolved mean +7.06%; session 4 had zero exits, and session-5 unresolved positions had median last mark -30.27%.
- Adaptive v1: 55 resolved / 72 unresolved, pooled resolved mean approximately -7.32%, worst -52.58%.
- Adaptive v2 (activation delayed to +4%): 55 resolved / 72 unresolved, pooled resolved mean -7.32%, worst -52.58%.

**Decision:** neither adaptive variant is an edge; later activation did not improve the main 100 bps result. The legacy trailing positive mean is selection-biased by the large unresolved cohort. A stop trigger cannot guarantee a fill inside its boundary: the next eligible reserve-chain state can gap materially. Do not promote or enable these rules.

Research report: `research/ADAPTIVE_TRAILING_STOP_LOSS_EXPERIMENT_2026-12-26.md`; code: `analysis/dynamic-exit-replay.py`; tests: `tests/test_adaptive_trailing_stop.py`.

Next: measure trigger-to-successor loss-gap distributions and test depth-constrained position sizes under explicit portfolio risk budgets. Do not tune the trailing percentages further on sessions 4/5. Keep session 6 untouched for confirmation.


## Exit-gap and position-risk audit — 2026-12-26

Audited trigger-to-successor gaps and position sizing from the session-4/5 adaptive trailing v2 artifacts at 100 bps per side.

- Session-5 adaptive v2: 50 resolved, 4 unresolved; median trigger-to-fill gap -1.15 percentage points, P10 -5.61 pp, worst -10.19 pp.
- One worst resolved trade was already at -52.56% net when the hard-cap trigger became observable; successor fill was -52.58%. This is a pre-trigger state jump, not a large successor-fill gap.
- At $0.25 / $0.50 / $1 / $2 / $5 fixed stake, worst session-5 adaptive-v2 resolved dollar loss was approximately -$0.137 / -$0.267 / -$0.526 / -$1.045 / -$2.605. Smaller sizing scales dollar loss but does not prevent percentage collapse.
- Entry depth caps of 5–50 bps did not prevent later reserve collapse. Entry-time depth is not future exit liquidity.
- Legacy pure trailing retained 27 unresolved session-5 positions with median last mark near -30.27%; its positive resolved-only average is selection-biased.

**Decision:** stop formulas alone cannot guarantee a hard maximum loss across discontinuous reserve moves. Keep adaptive trailing research-only. Next build a conservative loss-at-next-state sizing model, portfolio-wide concurrent exposure cap, and abstention/kill conditions for unreliable reserve continuity or sell quotes. Do not retune trailing thresholds on sessions 4/5.

Report: `research/EXIT_GAP_AND_POSITION_RISK_AUDIT_2026-12-26.md`; reproducible code: `analysis/exit_gap_risk_audit.py`; tests: `tests/test_exit_gap_risk_audit.py`.


### Portfolio risk budget and abstention experiment

- [Portfolio risk-budget and abstention results](research/PORTFOLIO_RISK_BUDGET_AND_ABSTENTION_EXPERIMENT_2026-12-26.md) replaces the flawed per-position-only prototype with an account-level stress budget divided across a maximum of three concurrent positions.
- Unresolved positions retain their risk slots; same-slot candidates are admitted or abstained atomically; no capacity means abstain.
- Session 4: 3 opened/unresolved, 70 abstained, 0 resolved exits because post-entry coverage was inadequate. This is not a zero-loss result.
- Session 5 at a 100% stake-loss stress assumption: 43–44 resolved, 3 unresolved, 7–8 abstained, maximum concurrent positions 3. At illustrative $1,000 equity, 0.10% / 0.25% / 0.50% portfolio budgets capped peak committed stake at $1 / $2.50 / $5.
- 25% and 50% stress assumptions breached their planned allocations in session 5; 100% had no observed breach. This is a sample result, not a guaranteed loss bound.
- Session-5 adaptive trailing returns remained negative. Risk sizing limits exposure; it does not create an edge. No live trading.


### Session-4 reserve-path gap correction

- [Session-4 post-entry reserve continuity audit](research/SESSION4_POST_ENTRY_RESERVE_CONTINUITY_GAP_AUDIT_2026-12-26.md) corrects the earlier assumption that 46 unresolved entry paths simply had no later trades.
- All 46 had later raw TradeEvent rows for the same mint (median 13.5, maximum 819), but none had an exact direct successor reserve state from the entry's post-state. This is disconnected reserve-path evidence, not proof of no later trading.
- Session 5 had zero candidate entries with an empty continuous post-entry chain.
- Session 4's six reconnects explain only one of the 46 affected intervals; the cause of the remaining fragmentation is not yet established.
- Next recovery task: targeted historical signature / transaction backfill by bonding-curve account and slot, then exact event decoding. Never bridge gaps using receipt-time sorting or approximate reserve matching.


### Session-4 targeted historical TradeEvent recovery

- [Targeted backfill results](research/SESSION4_TARGETED_HISTORICAL_TRADEEVENT_BACKFILL_2026-12-26.md) records the first recovery of an actually opened unresolved portfolio position.
- The earliest open position (`D6f...`, slot 485720427) was expanded from 2 to 32 continuous post-entry reserve states using 17 new unique historical TradeEvents; 16 duplicates were enriched.
- The replay then resolved it via the hard-loss path at about -69.44% net on the risk-budget stake (approximately -$0.231 on a $0.333 stake). The -8% nominal stop was already deeply breached when observable.
- The portfolio cap released the slot only after this successor-state exit, then admitted one new candidate; 3 positions remain unresolved and 69 candidates abstained.
- A separate broad-gap technical pilot recovered 728 new events for a mint outside the three admitted portfolio positions; it is not a strategy result.
- The first broad pilot exceeded its 120-credit soft cap (129 charged); the credit guard was fixed to reserve up to 20 credits before each request. The targeted portfolio pilot used 14 credits under the hard cap.
- A second bounded workflow is recovering the next unresolved portfolio position. No rule promotion and no live trading.


### Three session-4 portfolio positions recovered — 2026-12-26

- [Three-position recovery and dynamic-stop findings](research/SESSION4_THREE_POSITION_RECOVERY_AND_DYNAMIC_STOP_FINDINGS_2026-12-26.md) documents 113 newly recovered TradeEvents across the three positions actually opened by the portfolio replay, using 102 Helius credits across three bounded runs.
- D6f recovered 17 events and exited at -69.44% net; the previous observed mark was -7.83%, then the next observed state was -69.91% (a -62.08 pp jump).
- Dkfz recovered 67 events and exited at -10.48% after a +413.83% peak. Its trailing boundary was +351.75%, but the next observed mark was already -10.25% (a -370.86 pp jump from the prior mark).
- SqBri recovered 29 events; adaptive trailing triggered at +1.19% after a +4.12% peak, but next-state execution was -4.28% (a -5.47 pp trigger-to-fill gap).
- Portfolio replay now has 3 resolved, 3 unresolved/open and 67 abstentions; maximum concurrent positions remained 3. Resolved mean was -28.07%.
- The risk percentage is a maximum concurrent open stress budget, not a cumulative daily loss limit. A separate cumulative session drawdown circuit breaker remains required.
- Next historical backfill targets the earliest unresolved position. No live trading or strategy promotion.


### Fourth session-4 portfolio position recovered

- A fourth bounded historical scan recovered 407 new unique TradeEvents for `9sCDPFhE...` (112 Helius credits; pagination remains incomplete, but the position's exit path was fully covered).
- The position expanded to 549 continuous post-entry states and resolved via adaptive trailing v2: peak +19.96%, trigger +11.62%, next eligible exit +10.06% net. The trigger-to-fill gap was -1.56 percentage points.
- The portfolio now has 4 resolved, 3 unresolved/open and 66 abstentions. Resolved mean is -18.53%; the three remaining positions still reserve all concurrent slots.
- Next backfill targets the earliest unresolved position, `E5vU1XBZ...`. The concurrent risk budget is not a cumulative daily loss cap; a separate session drawdown breaker remains necessary.


### Fifth session-4 portfolio position recovered

- The fifth bounded backfill targeted `E5vU1XBZ...`, recovered 16 new unique TradeEvents (15 Helius credits), and expanded the path to 40 continuous post-entry states.
- It resolved via the hard-loss path: previous observed mark -4.85%, trigger -22.82% (a -17.97 pp gap), next eligible exit -33.84% (another -11.02 pp trigger-to-fill deterioration).
- Portfolio status after this recovery: 5 resolved, 3 unresolved/open, 65 abstained. Mean resolved return -21.60%; worst -69.44%.
- The remaining unresolved candidates are `3mQ4gdbN...`, `5suWwwJp...`, and `HSvYMW6S...`. The next workflow reuses the prior broad-gap backfill for 5suW and targets the earliest unresolved position, without repeating that scan.


### Sixth session-4 backfill pass

- Backfill targeted `3mQ4gdbN...`, recovered 42 new unique TradeEvents for 21 Helius credits, and completed the requested slot window.
- The recovered position exited via hard-loss cap at -11.04% net.
- The earlier broad-gap technical backfill for `5suWwwJp...` was merged into the same tape; its portfolio-sized replay resolved near breakeven at -0.06% (the separate $1 fixed-stake technical pilot had a different +53.70% result due to stake-dependent fees/impact and must not be conflated).
- Session-4 portfolio now has 7 resolved, 3 unresolved/open, and 63 abstentions. Resolved mean is -17.01%; five hard-loss exits and two adaptive-trailing exits.
- Remaining open positions: `8MVJ7JMV...` (trigger observed but no successor fill), `3hoWyNoP...` (no post-entry state), and `HSvYMW6S...` (no exit trigger observed). The next bounded recovery targets 8MVJ.
- A scan charged 21 credits at the 10,000-transaction budget despite the previous 20-credit request reserve. The per-request reserve is now 25 credits; total run caps remain 120.


### Seventh session-4 portfolio position recovered

- Backfill targeted `8MVJ7JMV...`, recovered 384 new unique TradeEvents (106 Helius credits; pagination incomplete but the exit path was covered).
- The path expanded from 3 to 678 post-entry states; the previously unresolved hard-stop trigger now has a successor fill at -6.57% net after a -8.70% trigger mark.
- Session-4 portfolio now has 8 resolved, 3 unresolved/open and 62 abstentions. Resolved mean -15.71%; 6 hard-loss exits and 2 adaptive-trailing exits.
- Remaining unresolved positions: `3hoWyNoP...`, `A1sZgMdN...`, and `HSvYMW6S...`. The next bounded backfill targets 3hoWy.


### Eighth session-4 portfolio position recovered

- Backfill targeted `3hoWyNoP...`, recovered 14 new unique TradeEvents (16 Helius credits; complete slot window), and expanded the path from zero to 42 continuous post-entry states.
- It resolved via hard-loss cap at -62.89% net after a +10.17% peak; the trigger mark was -62.93%.
- Session-4 portfolio now has 9 resolved, 3 unresolved/open and 61 abstentions. Resolved mean -20.95%; 7 hard-loss exits and 2 adaptive-trailing exits.
- Remaining open positions: `A1sZgMdN...`, `HSvYMW6S...`, and `61CF7MHU...`. The next bounded backfill targets A1sZg.


### Ninth session-4 portfolio position recovered

- Backfill targeted `A1sZgMdN...`, recovered 28 new unique TradeEvents (17 Helius credits; complete slot window), and expanded the path from zero to 35 post-entry states.
- It resolved via hard-loss cap at -13.06% net after a -11.73% trigger mark.
- Session-4 portfolio now has 10 resolved, 3 unresolved/open and 60 abstentions. Resolved mean -20.16%; 8 hard-loss exits and 2 adaptive-trailing exits.
- Remaining open positions: `Gu9SE4RV...` (trigger but no successor), `HSvYMW6S...` (no exit trigger), and `61CF7MHU...` (no post-entry state). The next bounded backfill targets Gu9SE4RV.


### Tenth session-4 portfolio position recovered

- Backfill targeted `Gu9SE4RV...`, recovered 276 new unique TradeEvents (108 Helius credits; complete slot window), and expanded its path to 331 states.
- It resolved via hard-loss cap at -12.83% net after a -15.19% trigger mark.
- Session-4 portfolio now has 11 resolved, 3 unresolved/open and 59 abstentions. Resolved mean -19.49%; 9 hard-loss exits and 2 adaptive-trailing exits.
- The three unresolved positions are now `ADdFeM7m...`, `HSvYMW6S...`, and `61CF7MHU...`.
- The tenth workflow selected three targets while only one could fit inside the 120-credit cap; the first used 108 credits and the other two were not scanned. The zero-page status is now explicitly reported as credit-guard stopped, and future runs are limited to one target per cap.
- The next bounded backfill targets ADdFeM7m.


### Eleventh session-4 portfolio position recovered

- Backfill targeted `ADdFeM7m...`, recovered 5 new unique TradeEvents (13 Helius credits; complete slot window), and expanded the path from zero to 6 states.
- It resolved via hard-loss cap at -12.86% net after a -8.56% trigger mark.
- Session-4 portfolio now has 12 resolved, 3 unresolved/open and 58 abstentions. Resolved mean -18.94%; 10 hard-loss exits and 2 adaptive-trailing exits.
- Remaining unresolved positions: `HSvYMW6S...`, `7y4wYK3n...`, and `61CF7MHU...`. The next bounded backfill targets HSvY.


### Twelfth session-4 portfolio position recovered

- Backfill targeted `HSvYMW6S...`, recovered 24 new unique TradeEvents (14 Helius credits; complete slot window), and expanded the path from 2 to 55 post-entry states.
- It resolved via hard-loss cap at -60.04% net after a -60.12% trigger mark.
- Session-4 portfolio now has 13 resolved, 3 unresolved/open and 57 abstentions. Resolved mean -22.10%; 11 hard-loss exits and 2 adaptive-trailing exits.
- Remaining open positions: `7y4wYK3n...`, `61CF7MHU...`, and `HavEyyvK...`. All three currently have no executable post-entry reserve path. The next bounded backfill targets 7y4w.


### Twelfth session-4 recovery update

- `HSvYMW6S...` was backfilled with 24 new unique TradeEvents (14 Helius credits), expanding the path from 2 to 55 continuous post-entry states. It resolved at -60.04% net after a -60.12% hard-loss trigger.
- Concurrent-risk replay: 13 resolved, 3 unresolved/open, 57 abstentions; mean resolved return -22.10%; 11 hard-loss exits and 2 adaptive-trailing exits.
- Cumulative session-risk replay: 13 resolved, 3 unresolved/open, 57 abstentions; mean resolved return -14.23%; all exits hard-loss; realized net PnL about -$0.41; about $0.46 unresolved stake remains unpriced.
- The three unresolved positions continue to reserve all three slots. Next recovery must target only an actually opened unresolved position, not an abstained candidate. [Recovery run 51979244024](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979244024). No live trading.


### Thirteenth session-4 portfolio position recovered

- Backfill targeted `7y4wYK3n...`, recovered 32 new unique TradeEvents (33 Helius credits; complete slot window), expanding the path from zero to 37 continuous post-entry states.
- Concurrent-risk replay: adaptive trailing v2 captured +9.34% net after a +17.95% peak, +12.41% trigger and +13.49% boundary; trigger-to-fill deterioration was 3.07 pp.
- Concurrent-risk portfolio now has 14 resolved, 3 unresolved/open and 56 abstentions; mean resolved -19.86%, with 11 hard-loss and 3 adaptive-trailing exits (two positive, one negative).
- Cumulative session-risk portfolio has 14 resolved, 3 unresolved/open and 56 abstentions; mean resolved -13.80%, all hard-loss exits, realized net PnL about -$0.42 and about $0.45 unresolved stake unpriced.
- Remaining concurrent-risk unresolved positions: `61CF7MHU...`, `HavEyyvK...`, `AU35oSA...`. Next backfill targets `61CF7MHU...`. [Run 51979634081](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979634081). No live trading.


### Dynamic-stop execution-latency experiment

- [Latency sensitivity report](research/DYNAMIC_STOP_EXECUTION_LATENCY_SENSITIVITY_2026-12-26.md) compares 0–3 additional eligible reserve-chain successor states after a stop trigger on recovered session 4 and archived session 5.
- Session 4 paired resolved trades improved on average with later fills (+0.71 to +4.20 pp); session 5 paired trades worsened (-2.39 to -4.67 pp). No universal wait rule is supported.
- Longer delays can keep slots occupied and increase abstentions. Lower aggregate dollar loss at higher delays is not evidence of improved expectancy because fewer entries were taken.
- Keep next eligible successor as the baseline until actual submission/confirmation latency is measured. Successor counts are stress tests, not wall-clock estimates. No live trading; sixth session untouched.


### Fourteenth session-4 portfolio position recovered

- Backfill targeted `61CF7MHU...`, recovered 4 new unique TradeEvents (17 Helius credits; complete slot window), expanding its path from zero to 6 continuous post-entry states.
- It resolved via hard-loss cap: -9.84% net under concurrent-risk sizing and -18.44% under cumulative session-risk sizing (stake-dependent fees/impact).
- Concurrent-risk replay now has 15 resolved, 3 unresolved/open and 55 abstentions; mean resolved -19.19%; 12 hard-loss exits and 3 adaptive-trailing exits.
- Cumulative session-risk replay has 15 resolved, 3 unresolved/open and 55 abstentions; mean resolved -14.11%; all 15 exits hard-loss; realized net PnL about -$0.44 and about $0.44 unresolved stake unpriced.
- Remaining concurrent-risk unresolved positions: `HavEyyvK...`, `AU35oSA...`, `3fnzcEs3...`. Next backfill targets `HavEyyvK...`. [Run 51980329089](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980329089). No live trading.


### Fifteenth session-4 portfolio position recovered

- Backfill targeted `HavEyyvK...`, recovered 52 new unique TradeEvents (15 Helius credits; complete slot window), extending its path from zero to 54 continuous post-entry states.
- It resolved via hard-loss cap at -15.71% net under concurrent-risk sizing and -20.75% under cumulative session-risk sizing.
- Concurrent-risk replay now has 16 resolved, 3 unresolved/open and 54 abstentions; mean resolved -18.97%; 13 hard-loss exits and 3 adaptive-trailing exits.
- Cumulative session-risk replay has 16 resolved, 3 unresolved/open and 54 abstentions; mean resolved -14.52%; all 16 exits hard-loss; realized net PnL about -$0.45 and about $0.44 unresolved stake unpriced.
- Remaining concurrent-risk unresolved positions: `AU35oSA...`, `3fnzcEs3...`, `EdgeViyr...`. Next backfill targets `AU35oSA...`. [Run 51980810253](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980810253). No live trading.


### Sixteenth session-4 portfolio position recovered

- Backfill targeted `AU35oSA...`, recovered 49 new unique TradeEvents (14 Helius credits; complete slot window), extending its path from zero to 86 continuous post-entry states.
- It resolved via hard-loss cap at -13.88% net under concurrent-risk sizing and -17.87% under cumulative session-risk sizing.
- Concurrent-risk replay now has 17 resolved, 3 unresolved/open and 53 abstentions; mean resolved -18.67%; 14 hard-loss exits and 3 adaptive-trailing exits.
- Cumulative session-risk replay has 17 resolved, 3 unresolved/open and 53 abstentions; mean resolved -14.72%; all 17 exits hard-loss; realized net PnL about -$0.46 and about $0.44 unresolved stake unpriced.
- Remaining concurrent-risk unresolved positions: `3fnzcEs3...`, `EdgeViyr...`, `6jp9eHta...`. Next backfill targets `3fnzcEs3...`. [Run 51981123648](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981123648). No live trading.


### Seventeenth session-4 portfolio position recovered

- Backfill targeted `3fnzcEs3...`, recovered 39 new unique TradeEvents (40 Helius credits; complete slot window), expanding its path from zero to 54 continuous post-entry states.
- It resolved via hard-loss cap at -15.99% net under concurrent-risk sizing and -28.06% under cumulative session-risk sizing.
- Concurrent-risk replay now has 18 resolved, 3 unresolved/open and 52 abstentions; mean resolved -18.52%; 15 hard-loss exits and 3 adaptive-trailing exits.
- Cumulative session-risk replay has 18 resolved, 3 unresolved/open and 52 abstentions; mean resolved -15.46%; all 18 exits hard-loss; realized net PnL about -$0.47 and about $0.43 unresolved stake unpriced.
- Remaining concurrent-risk unresolved positions: `EdgeViyr...`, `6jp9eHta...`, `8vp9eH...`. Next backfill targets `EdgeViyr...`. [Run 51981447285](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981447285). No live trading.


### Eighteenth session-4 portfolio position recovered

- Backfill targeted `EdgeViyr...`, recovered 4 new unique TradeEvents (13 Helius credits; complete slot window), extending its path from zero to 8 continuous post-entry states.
- It resolved via hard-loss cap at -8.56% net under concurrent-risk sizing and -22.11% under cumulative session-risk sizing.
- Concurrent-risk replay now has 19 resolved, 3 unresolved/open and 51 abstentions; mean resolved -18.00%; 16 hard-loss exits and 3 adaptive-trailing exits.
- Cumulative session-risk replay has 19 resolved, 3 unresolved/open and 51 abstentions; mean resolved -15.81%; all 19 exits hard-loss; realized net PnL about -$0.48 and about $0.43 unresolved stake unpriced.
- Remaining concurrent-risk unresolved positions: `6jp9eHta...`, `8vp6XgR...`, `6Fd5qru...`. Next backfill targets `6jp9eHta...`. [Run 51981802192](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981802192). No live trading.


### Adaptive combined dynamic stop v3

- New candidate `adaptive_combined_v3` adds a monotonic initial protective stop from entry, tightened by observed volatility, exit-impact deterioration and external sell pressure; after +4% net peak it uses the adaptive trailing boundary. The -8% hard-loss floor remains a backstop, not a guaranteed fill.
- Matched replay report: [Combined dynamic stop vs adaptive trailing v2](research/COMBINED_DYNAMIC_STOP_VS_ADAPTIVE_TRAILING_2026-12-26.md).
- On session 4/5, v3 reduced mean losses and worst resolved losses versus trailing-only v2, but still had negative mean expectancy. Incremental improvement over the existing combined rule was small (+0.12 to +0.38 pp paired mean; only 1–2 trades changed positively), so freeze v3 rather than tune it on the same sessions.
- Validation [run 51982140011](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51982140011) passed. No live trading; session 6 remains untouched.


### Merged recovery and v3 portfolio replay (twenty-first pass)

- Merged the independent adaptive-combined-v3 backfill, the three-position v2 backfill batch, and the additional D6f pilot into one deterministic tape. Original 6,220 rows were preserved; 2,572 unique historical events were added after deduplication (2,431 duplicate rows merged). The combined tape now contains 8,792 rows before the next recovery batch.
- The twenty-first pass recovered `8J3CMZS...` (30 unique events, 71 continuous post-entry states) and `p2kjBb7...` (20 unique events, 48 states). Under adaptive combined v3, the first exited via hard loss (-9.86% concurrent-risk; -10.76% session-risk) and the second via flow-thesis invalidation (-6.25%; -7.15%).
- Current v3 concurrent-risk replay: 28 resolved, 3 unresolved, 42 abstentions; mean -9.04%, median -8.56%, worst -54.07%; realized net PnL about -$0.84; 7 protective-stop, 3 trailing, 5 flow-invalidation and 13 hard-loss exits.
- Current v3 cumulative session-risk replay: 29 resolved, 3 unresolved, 41 abstentions; mean -8.30%, median -8.96%, worst -17.53%; realized net PnL about -$0.51; 6 protective-stop, 2 trailing, 1 flow-invalidation and 20 hard-loss exits. Unresolved positions still consume capacity; no positive expectancy is established.
- Remaining concurrent-risk unresolved positions: `DZwJpvj...` (2 continuous states, no trigger), `AvxNBD...` (1 state, no trigger), and `BWMcP6...` (no executable successor). Next backfill addresses these actually opened positions, not abstentions.
- Merge/recovery [run 51983880962](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51983880962), artifact 17926231856. No live trading.


## Portfolio risk and exit-latency follow-up — 2026-12-26

- Latest matched audit uses adaptive combined v3, event fees, 100 bps per-side slippage, $1,000 illustrative equity, three concurrent slots and a 100% stake-loss stress assumption.
- At a $1 cumulative session-risk budget, recovered session 4: 37 resolved, 3 unresolved, 33 abstained; mean resolved -8.94%; realized PnL -$0.607; realized loss plus terminal open reserve $0.901. Session 5: 53 resolved, 1 unresolved, no abstentions; mean resolved -10.46%; realized PnL -$0.499; realized loss plus terminal reserve $0.920. Both stay within the modeled budget, but both remain negative expectancy.
- Concurrent-only sizing on the same recovered session-4 input had 35 resolved, 3 unresolved, 35 abstentions and $2.278 realized loss plus terminal reserve against a $1 budget (2.28x). It is not a cumulative session-loss cap.
- A session-4-only exit-delay sensitivity was surprising: adding 2/3 eligible chain states after observing an exit trigger changed mean resolved return to +4.00%/+3.43% and realized net PnL to +$0.877/+$0.867, versus -8.94% and -$0.607 with no extra delay. This is not evidence that delaying exits is better: it changes resolution, abstention and position occupancy. Replicate on session 5 before any decision.
- Session-5 declared-creator concentration audit (immutable create creator argument) showed high creator net-buy concentration cohort mean -8.44% (18/20 resolved) versus -1.44% in lower concentration cohort (32/34 resolved), under default sizing. One session only; SOL flow is not token ownership; no creator veto approved.
- Full report: `research/PORTFOLIO_RISK_AND_EXIT_LATENCY_FOLLOWUP_2026-12-26.md`. Successful jobs: [risk audit 51985567609](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51985567609), [exit-delay replay 51985562824](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51985562824), [creator audit 51985665872](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51985665872).
- Next: replicate the exact 0–3-state exit-delay sensitivity on session 5, then freeze definitions before any later independent confirmation. Keep session 6 untouched; no live trading.


## Matched session-5 adaptive-v3 exit-latency replication — 2026-12-26

The session-5 replication completed successfully with the exact `adaptive_combined_v3` policy definition used by the recovered session-4 cumulative session-risk experiment. This replaces the earlier attempted comparison against a legacy session-5 artifact, which did not contain v3.

- Workflow [51989819147](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819147) succeeded; artifact [17928481460](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819147/artifacts/17928481460). Validation [51989819106](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819106) passed.
- Session 5 reused the immutable archive from run 51939600353; no new Helius collection was performed.
- Coverage: 112 screen passes, 58 no-entry candidates, 54 matched entries. All 54 had at least three post-entry exact-chain states; none lacked a later-slot state or fee state.
- Matched v3, event fees, 100 bps per-side slippage, $1,000 equity, $1 cumulative session-risk budget, 100% stake-loss stress and three concurrent slots:
  - Session 5 delay 0/1/2/3: mean resolved net -10.46%/-10.87%/-6.82%/-8.96%; realized PnL -$0.499/-$0.483/-$0.396/-$0.330. Delay 2/3 had 14/18 capacity abstentions and 3 unresolved entries.
  - Session 4 delay 2/3 means were +4.00%/+3.43%, but medians remained -9.56%/-11.08%. The arithmetic means were dominated by two extreme winners (+406.87% and +36.81% at delay 2); this did not replicate in session 5.
  - Session 5 fixed +8/-5 baseline outperformed v3 on mean resolved return and realized paper PnL at all four delays. No tested v3 delay beat the fixed baseline in session 5.
- Decision: no v3 promotion and no fixed 2/3-state delay rule. Longer delay changes portfolio occupancy and the admitted trade set; lower aggregate loss is not evidence of better expectancy. Keep session 6 untouched for independent confirmation.
- Full method, tables, limitations and next experiments: `research/SESSION5_ADAPTIVE_V3_EXIT_LATENCY_REPLICATION_2026-12-26.md`.
- No live trading or wallet signing.

### Next queue

1. Freeze sessions 4–5 results; do not tune v3 thresholds or successor delay against them.
2. Audit the specific entries whose v3 exit triggers differ from fixed +8/-5; test trigger value separately from fill delay.
3. Report robust distribution diagnostics and inspect extreme winners so arithmetic means cannot conceal a predominantly losing cohort.
4. Keep the sixth session untouched until hypotheses, metrics and comparison rules are frozen.


## Matched-entry v3 versus fixed exit difference audit — 2026-12-26

A follow-up paired audit compared `adaptive_combined_v3` with fixed +8%/-5% on identical entries and the same delay-0 next-successor execution rule. This isolates exit-policy differences from entry selection and delay-induced capacity changes.

- Session 4: 37 paired resolved entries; v3 better on 24, worse on 12, equal on 1; mean paired difference +0.14 pp, median +0.03 pp.
- Session 5: 53 paired resolved entries; v3 better on 8, worse on 45; mean paired difference -5.44 pp, median -4.38 pp.
- In session 5, v3 hard-loss-cap exits (35 trades) averaged -5.97 pp versus fixed, with 33/35 worse; adaptive protective-stop exits (5) averaged -8.44 pp versus fixed, with 4/5 worse; trailing exits (9) averaged -3.10 pp, with 6/9 worse.
- Session 4's small positive paired mean was driven mainly by two trailing-stop improvements; hard-cap and protective-stop groups did not show a consistent advantage.
- Decision: v3 remains unapproved. Do not simply tighten thresholds on sessions 4–5. Next audit should inspect each protective boundary's previous mark, boundary value, trigger mark, next executable fill and gap, then keep session 6 untouched for independent confirmation.
- Full report: `research/MATCHED_V3_VS_FIXED_EXIT_DIFFERENCE_AUDIT_2026-12-26.md`. No live trading.


## Session-5 v3 protective-stop failure-mode audit — 2026-12-26

The session-5 delay-0 artifact shows why v3 failed to beat the fixed baseline:

- Of 35 resolved `hard_loss_cap` exits, 32 still had the protective boundary at -8%; only three had tightened above -8%.
- Those three tightened-boundary cases nevertheless crossed the hard cap between observed reserve states (trigger marks -18.08%, -10.52%, -9.10%; previous-to-trigger gaps -11.77, -3.12, -2.64 pp).
- Five explicit protective-stop exits triggered between -6.29% and -7.97%; median trigger-to-fill deterioration was -3.45 pp and worst was -16.73 pp. Four of five were worse than fixed exits.
- Likely contributors include volatility history not becoming informative until multiple marks exist, integer impact-ratio quantization, and a flow condition that may arrive after deterioration. The saved output has trigger-time diagnostics, not full per-state boundary history; these mechanisms are hypotheses, not individually proven causes.
- Decision: no threshold tuning on sessions 4–5. Next engineering step is per-state diagnostic logging (volatility, impact ratio, flow, protective/trailing boundaries, previous/current marks) and explicit classification of gradual versus single-jump boundary breaches. Keep session 6 untouched.
- Full report: `research/SESSION5_ADAPTIVE_V3_PROTECTIVE_STOP_FAILURE_MODE_AUDIT_2026-12-26.md`. No live trading.


## Cross-session adaptive-v3 per-state diagnostics — 2026-12-26

Per-state diagnostic history is now emitted for every observed v3 post-entry reserve state. Validation passed (run 51992761558; 125 tests). Replays passed for session 4 (run 51992750620) and session 5 (run 51992750545); session-4 merged twenty-first recovery also completed (run 51992750654).

Important: session-4 metrics below use the latest **final merged recovery** artifact, which supersedes the earlier session-4 summary for this diagnostic:
- Session 4: 73 attempts, 29 resolved, 3 entered unresolved, 41 capacity abstentions; mean resolved -8.30%, median -8.96%, worst -17.53%.
- Session 5: 54 attempts, 53 resolved, 1 entered unresolved, no capacity abstentions; mean resolved -10.46%, median -10.94%, worst -34.74%.

Across both sessions' 55 hard-cap exits:
- 48 still had protective boundary at -8%.
- 50 had zero volatility estimate at trigger.
- 50 had only one or two post-entry observations before the trigger.
- 7 had the boundary tighten past the previous observed mark; 9 had a price cross the protective boundary between observations.
This indicates early volatility is unavailable in most hard-cap paths; increasing the volatility multiplier alone cannot fix zero information.

Across 11 explicit protective-stop exits, mean trigger-to-fill change was -3.35 pp, median -0.85 pp, worst -16.73 pp. Session-5 protective-stop fills were particularly poor. A stop threshold is not a guaranteed fill.

Across 298 adaptive-v3 diagnostic states, 292 impact ratios were 1.0 and six were 2.0. Integer-rounded impact estimation masks small depth changes; this is a diagnostic-resolution issue, not proof of stable depth. Last-five external sell count reached two in only 48 states.

Full report: `research/CROSS_SESSION_ADAPTIVE_V3_STOP_DIAGNOSTICS_2026-12-26.md`.

### Next queue

1. Add higher-precision reserve-derived exit-impact diagnostics without changing v3 behavior.
2. Test point-in-time entry-time volatility/context from pre-entry observations for early-loss paths; explicitly count false alarms and missed winners.
3. Compare added early context against market/flow baseline on identical entries.
4. Do not retune v3 thresholds on sessions 4–5; keep session 6 untouched.
5. No live trading or wallet signing.


## Precise reserve-impact correction and adaptive v4 — 2026-12-26

Found and corrected a v3 measurement defect without altering v3:
- In six of 190 session-5 diagnostic states, integer-rounded reserve impact reported a 2.0x current/entry ratio, which triggered two percentage points of depth-based stop tightening.
- The precise unrounded ratios in those same states were 0.703–0.719: impact had improved to roughly 70–72% of entry, not deteriorated.
- Added `estimate_exit_impact_bps_precise()` and research policy `adaptive_combined_v4_precise_depth`; v3 remains unchanged. V4 uses precise impact ratios for both protective and trailing calculations.
- Session-5 matched comparison: v3 and v4 both had 54 attempts, 53 resolved, one unresolved, mean -10.46%, median -10.94%, P10 -23.94%, worst -34.74%; all realized exit PnL was identical. One mint's stop boundaries changed but its trigger/fill outcome did not. This fixes the measurement direction but provides no performance improvement.
- Validation [run 51993554448](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993554448) passed. Session-5 v3/v4 replay [run 51993533726](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993533726) succeeded.
- Original archived session-4 replay [run 51993533824](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993533824) is not suitable for performance comparison: its first three entries remained unresolved and 70 subsequent candidates were capacity-abstained. Test the final merged session-4 recovered paths separately.
- Full report: `research/PRECISE_DEPTH_IMPACT_V4_COMPARISON_2026-12-26.md`.

### Next queue

1. Run v3 and v4 on the final merged session-4 reserve paths with identical entry and portfolio assumptions.
2. Compare changed boundaries, trigger/fill slots, exits and tail outcomes—not just mean PnL.
3. Test pre-entry volatility/context as an early risk input; current rolling volatility is unavailable in most first/second-state losses.
4. Do not tune thresholds on sessions 4–5. Keep session 6 untouched. No live trading.


## Final recovered session-4 v3/v4 comparison — 2026-12-26

The final twenty-second recovery was replayed directly from immutable artifact 17929202744; no new collection was performed in this matched replay. Workflow [51993901922](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901922) succeeded, artifact [17928559529](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901922/artifacts/17928559529). Validation [51993901925](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901925) passed.

Latest final session-4 v3 and v4 outcomes (supersede earlier twenty-first recovery counts):
- 73 attempts, 32 resolved, 3 entered unresolved, 38 capacity abstentions.
- Mean resolved -8.56%, median -9.11%, P10 -14.69%, worst -17.53%.
- 23 hard-cap, 6 protective-stop, 2 trailing-stop and 1 thesis-invalidation exits.
- v3 and v4 outcomes were identical across all 73 records. Across 111 diagnostic states, integer impact ratios were all 1.0 and precise ratios ranged 0.272–1.077; no 1.5x deterioration case existed.
- Fixed +8/-5 on the same cohort: 32 resolved, 3 unresolved, 38 abstentions; mean -8.81%, median -8.59%, P10 -13.44%, worst -17.55%.
- Paired v3 versus fixed: v3 better on 20, worse on 11, equal on one; mean paired difference +0.26 pp, median +0.03 pp. Small and skew-sensitive; P10 was worse than fixed. No edge claim.
- Session 4 confirms v4's correction did not change outcomes there. Session 5 also showed identical aggregate realized outcomes; only one same-slot mint's boundary changed, without changing its fill result.
- Full report: `research/PRECISE_DEPTH_IMPACT_V4_COMPARISON_2026-12-26.md`.

### Updated next queue

1. Freeze v3 and v4; do not tune thresholds from sessions 4–5.
2. Investigate early entry-time risk context: rolling post-entry volatility is zero/unavailable in many first/second-state hard-cap losses. Build point-in-time pre-entry volatility/flow/depth context and count false alarms and missed winners.
3. Test this context against a simple market/flow baseline on identical entries.
4. Preserve session 6 untouched for independent confirmation.
5. No live signing or trading.


## Point-in-time pre-entry volatility and flow context audit — 2026-12-26

Reproducible audit completed on the final recovered session-4 and archived session-5 cohorts:
- Workflow [51994464745](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51994464745) succeeded; artifact [17930225762](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51994464745/artifacts/17930225762). Validation [51994464844](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51994464844) passed.
- 127 entry attempts total; 126 had complete first-2s feature snapshots. 85 resolved, 4 entered unresolved, 38 capacity abstentions. Correlation sample: 84 resolved with features.
- First-2s reserve-derived volatility was not useful in this sample: pooled Spearman rho -0.064, session4 -0.0048, session5 +0.056. Median 0.00217; 29/84 values were zero. Do not use it to tighten initial stops.
- Early external net-buy-depth showed a modest adverse association: pooled rho -0.228; session4 -0.209; session5 -0.125. Within each session, the high tertile had a worse median resolved return than the low tertile (session4 -12.50% vs -9.10%; session5 -12.44% vs -10.66%).
- An ex-post half-sizing sensitivity on the high tertile reduced summed losses in the 84 resolved-only sample, but uses full-session tertiles and excludes unresolved/capacity records. It is not an online rule or validated PnL.
- Decision: early volatility is not promoted. Net-buy-depth remains a candidate continuous caution/risk modifier, not a hard veto. Test only with a strictly prior-only expanding percentile/robust normalizer and report false alarms, missed winners, unresolved exposure and capacity.
- Full report: `research/PRE_ENTRY_VOLATILITY_AND_FLOW_CONTEXT_AUDIT_2026-12-26.md`.
- Reproduction: `analysis/pre_entry_context_volatility_audit.py`, tests `tests/test_pre_entry_context_volatility_audit.py`.


### Prior-only net-buy-depth threshold sensitivity — 2026-12-26

Extended the reproducible pre-entry audit to calculate thresholds from the full session-4 launch feature distribution and apply them unchanged to session-5 entries (no session-5 outcome tuning):
- Session-4 67th/80th/90th percentile thresholds: 0.00689 / 0.03176 / 0.10329.
- At the 67th percentile, session 5 flagged 48/53 entries with features (47 resolved: 4 wins, 43 losses; mean -11.27%, median -11.38%). Five classified entries passed (3 wins, 2 losses; mean +1.73%, median +3.35%); one feature-missing resolved hard-loss is unknown and must be abstained, not passed. One flagged entry remained unresolved.
- 80th and 90th percentile thresholds did not produce positive unflagged resolved groups (means -7.43% and -9.05%).
- The session-4 67th percentile flags 91% of session-5 entry attempts because the session-5 launch distribution shifted upward. The cutoff retains only 3/7 winners and 2/46 losses in the five classified pass entries; promising selectivity but tiny sample and no independent holdout.
- Applying the same threshold to session 4 is in-sample: 17 resolved flagged trades were all losses; unflagged had 2 wins / 13 losses, with substantial capacity abstentions.
- Decision: preserve the 67th-percentile cutoff as a candidate hypothesis only; do not tune on sessions 4–5. Missing feature must abstain. Test a pre-specified online expanding variant only after its exact update rule and minimum-history requirement are frozen, then use untouched session 6 for confirmation.
- Full updated report: `research/PRE_ENTRY_VOLATILITY_AND_FLOW_CONTEXT_AUDIT_2026-12-26.md`.


## Portfolio-level prior-only net-buy-depth gate replay — 2026-12-26

The expanding 67th-percentile / 30-prior-launch gate was applied **before entry construction and portfolio-capacity scheduling**, so filtered launches do not consume slots and later passing candidates can be admitted.

- Workflow [51995660818](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51995660818) succeeded; artifact [17929079997](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51995660818/artifacts/17929079997).
- Session 4: 246 screen passes →148 gate passes (68 high net-buy,30 unknown abstained); 28 entry attempts; 14 resolved,3 unresolved,11 capacity abstentions. V3 mean -11.00%, median -9.14%, worst -54.54%; fixed baseline mean -8.01%, worst -11.81%. V3 was worse than fixed on 10/14 paired resolved trades.
- Session 5: 112 screen passes →42 gate passes (67 high,3 unknown); 6 entry attempts; v3 resolved 4 (3 wins/1 loss), 2 unresolved, no capacity abstentions. V3 mean resolved +6.86%, but $0.543 illustrative stress remained reserved on unresolved positions. Fixed baseline resolved all six, mean +1.06%.
- V3 and v4 outcomes were identical on both gated cohorts.
- Decision: selective gate is not approved. Session-5 resolved-only result is promising but tiny and incomplete; session 4 failed to replicate and included a -54.54% tail loss. Freeze rule; no threshold tuning on sessions 4–5.
- Full report: `research/PRIOR_ONLY_NET_BUY_DEPTH_GATE_PORTFOLIO_REPLAY_2026-12-26.md`.

### Next queue

1. Freeze the gate rule and evaluation metrics. Do not alter the 67th percentile or 30-launch minimum.
2. Preserve session 6 untouched for independent confirmation. Include full capacity reallocation, unresolved exposure, missed winners, avoided losses, PnL and tail-risk accounting.
3. Keep early volatility unpromoted; it did not show a useful association.
4. Continue wallet/creator intelligence only where point-in-time incremental value can be demonstrated beyond market/flow baseline.
5. No live signing or real-money trading.


## Creator inventory and sell-pressure audit — gated sessions 4–5

- Workflow [51996822538](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51996822538) succeeded; artifact [17931031920](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51996822538/artifacts/17931031920). Validation [51996822580](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51996822580) passed.
- Confirmed creator identity only where launch `creator` and `create_user` match: 978/992 session-4 launches and 528/532 session-5 launches.
- Among gated resolved entries, seven had a creator sell after entry and at/before the adaptive-v3 trigger. In all seven, the trigger event itself was a confirmed creator sell. Six lost and one session-5 case won. Creator accounted for 57%–100% of trigger-slot sell SOL in these cases.
- Session 4: 5/14 resolved entries had creator sell at/through trigger; all five lost, mean -19.31%, median -10.84%, worst -54.54%. Session 5: 2/4, one win/one loss.
- Detailed case: creator of mint `6Fd5qru6UkchBHQggaabYDWBy46FNDNz97EtgTBhpump` bought 310.23M tokens for 12.2015 SOL at launch, then sold the same amount for 12.6678 SOL gross. That sale was 99.4% of trigger-slot sell flow and moved reserve price down ~50.11%. Fixed +8/-5 exited earlier around -6.85%; v3 held through the creator sale and exited -54.54%.
- Creator inventory size alone did not distinguish the seven sell-trigger cases from other entries; the actual creator sell event and its share of contemporaneous sell flow were more directly associated. Keep creator flow separate from external-wallet flow.
- Full report: `research/CREATOR_INVENTORY_AND_SELL_PRESSURE_AUDIT_2026-12-26.md`; script `analysis/creator_inventory_sell_pressure_audit.py`; tests `tests/test_creator_inventory_sell_pressure_audit.py`.
- Decision: creator inventory and sell pressure are high-priority research features, not approved hard vetoes. Test creator sell-aware exit and prior-launch creator behaviour with point-in-time features. Session 6 remains untouched.


## Point-in-time creator prior-sell history — sessions 4–5

- Workflow [51997767838](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51997767838) succeeded; artifact [17930773973](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51997767838/artifacts/17930773973). Validation [51997767840](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51997767840) passed.
- Creator identity requires launch `creator == create_user`; prior history uses strict earlier slots. Session-5 current launch history includes all session-4 launches plus only earlier session-5 launches.
- Session 4: among launches by creators with prior launch history, prior sellers sold current launch in 22/49 (44.9%) versus 2/704 (0.28%) for repeat creators with no prior sells. First-time creators sold 56/225 (24.9%).
- Session 5 cross-session test: prior sellers sold current launch in 26/33 (78.8%) across 17 creators; repeat never-sellers sold in 2/356 (0.56%) across 47 creators; first-time creators sold in 62/139 (44.6%).
- Prior sell-rate >=75% group: current sell rate 72.7% in session4 and 92.3% in session5. Small but consistent creator-behaviour phenotype.
- In the gated session5 entry cohort, the only creator with prior history had sold 1/3 prior launches; on the current launch it sold 4.374 SOL before entry (first sell at1.737s; bot entry at4.298s), then another1.149 SOL through trigger; the trade lost -7.03%. The other five were first-time creators; three resolved profitably, one unresolved after a large creator pre-entry sell, and one unresolved with no creator sell.
- Decision: creator prior-sell history is a promising continuous risk prior, not a hard veto or direct PnL signal. First-time creators remain a separate high-uncertainty cohort. Combine prior history with current creator sell flow and remaining inventory.
- Full report: `research/CREATOR_PRIOR_SELL_HISTORY_AUDIT_2026-12-26.md`; script `analysis/creator_prior_sell_history_audit.py`; tests `tests/test_creator_prior_sell_history_audit.py`.
- Keep session 6 untouched for independent confirmation.


Creator-level recurrence check:
- Session 4: 9/15 creators with prior sell history sold a current launch (60.0%), versus 2/72 repeat creators with no prior sells (2.8%).
- Session 5: 16/17 prior-seller creators sold a current launch (94.1%), versus 2/47 repeat never-sellers (4.3%).
- This supports a persistent creator-behaviour phenotype across addresses, but the prior-seller creator cohorts are only 15 and 17 unique creators. It remains a sell-propensity feature, not a PnL predictor or hard veto.


### Prior creator-seller history on ungated entry cohorts

- Ungated history workflow [51998047473](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998047473), artifact [17931775348](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998047473/artifacts/17931775348); ungated sell-pressure workflow [51998169098](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998169098), artifact [17931218034](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998169098/artifacts/17931218034).
- Session-5 ungated entry cohort: 12 prior-seller creators, all 12 sold current launch; v3 1 win/11 losses, mean -12.42%, median -13.19%; fixed 2 wins/10 losses, mean -6.90%, median -10.38%.
- First-time creators: 42 entries; v3 6 wins/35 losses and one unresolved, mean -9.89%; fixed 11 wins/31 losses, mean -4.13%.
- Of 12 prior-seller entries, 5 had creator selling before entry (1 win/4 losses, mean -4.78%); 7 had no pre-entry creator sale (0 wins/7 losses, mean -17.87%). This suggests remaining inventory / timing matters, but sample is tiny.
- Session-4 prior-seller entry group had 8 attempts but only one resolved; seven capacity-abstained.
- Decision: prior creator sell history is a promising risk prior and performs worse on session-5 entry cohorts under both exits, but both cohorts remain negative. Current creator selling alone is not a veto. Combine prior history, pre-entry sells and remaining inventory; no hard rule approved.


Important qualification: session-5 entry-return distributions for prior-seller versus first-time creators did not show a statistically clear separation in this small cohort (one-sided Mann–Whitney p=0.232 for v3 and p=0.147 for fixed). The strong result is creator sell propensity, not proven PnL edge. Test whether the creator sale occurs early enough and with enough remaining inventory to be adverse before exit.


## Creator risk-score and pre-entry selling audit — 2026-12-26

The existing ungated creator-history output (artifact 17931775348, run 51998047473) was joined by mint/session to the creator inventory and sell-pressure output (artifact 17931218034, run 51998169098). No new chain data was collected; session 6 was not accessed.

- Coverage: session 4 had 73 entry attempts (32 resolved, 3 unresolved, 38 capacity abstentions); session 5 had 54 (53 resolved, 1 unresolved).
- Tested an unweighted diagnostic composite of Beta(1,1)-smoothed prior creator sell propensity, current pre-entry creator sell-SOL share, and a clipped observed remaining-token-inventory proxy. Missing components were omitted, not zero-filled. The inventory feature is not a wallet balance.
- Composite Spearman rho against resolved adaptive-v3 returns: session 4 -0.035 (n=32, p=0.850); session 5 +0.137 (n=53, p=0.327). No stable association.
- Current pre-entry creator sell-share rho reversed from -0.271 (session 4, n=30) to +0.138 (session 5, n=53). Remaining-inventory proxy rho reversed from +0.233 (session 4, n=27) to -0.126 (session 5, n=52).
- Pre-entry creator-sell groups: session 4 1W/5L across 6 resolved, mean -8.95%; no pre-entry sell 1W/25L across 26 resolved, mean -8.47%. Session 5 pre-entry sell 4W/13L, mean -6.98%; no pre-entry sell 3W/33L, mean -12.11%. Neither session establishes a stable veto; both groups remain negative.
- Decision: no composite score, hard veto or creator-driven sizing adjustment is promoted. Prior creator sell history remains a sell-propensity prior, not a PnL probability.
- Next experiment is post-entry creator-sell-aware executable exit on identical exact-chain entries, comparing later-slot net proceeds with fixed and adaptive-v3 exits and accounting for trigger-to-fill gaps, winners sacrificed, losses avoided, unresolved positions and portfolio capacity.
- Full report: `research/CREATOR_RISK_SCORE_AND_PRE_ENTRY_SELLING_AUDIT_2026-12-26.md`.

Session 6 remains untouched. No live signing or real-money execution.


## Creator-sell-aware executable exit replay — sessions 4–5 (2026-12-26)

A matched position-level counterfactual was run on the final session-4 v3/v4 replay and session-5 adaptive-v3 delay-0 replay, using exact reserve chains and confirmed launch creator identity (`creator == create_user`). It triggers on the first creator sell after entry and fills at the first fee-complete strictly later-slot state. If v3 exited first, v3 is retained. Capacity-abstained launches are not treated as positions.

- Inputs: session-4 final replay run 51993901922 / artifact 17928559529 plus final recovered chain artifact 17929202744; session-5 v3 delay-0 replay and chain artifact 17929278445; launch metadata from raw artifacts 17836143698 and 17908963578.
- Assumptions: 100 bps slippage each side, event-specific protocol + creator fees, 65,000 lamports network fee each side, constant-product reserve quote. This is position-level only; no portfolio capacity reallocation.
- First confirmed creator sell preceded v3 exit for 5/35 entered session-4 positions and 12/54 session-5 positions. The other positions retained v3 or had no observed creator sell.
- Session 4 creator-aware hybrid: 32 resolved, 3 unresolved, 38 capacity abstentions; 2 wins/30 losses; mean -8.27%, versus v3 -8.56%. Session 5: 53 resolved, 1 unresolved; 7 wins/46 losses; mean -10.42%, versus v3 -10.46%.
- The hybrid did not change resolved/unresolved/abstention counts, win counts or worst loss in either session. Mean improvement was only +0.29 pp and +0.05 pp. Per-position PnL difference at the replayed risk-budget stakes was approximately +$0.01794 total.
- On the 17 creator-triggered paired resolved positions, mean difference was +0.68 pp but median difference was 0; 4 trades improved, 3 worsened and 10 were identical. This is too small and inconsistent to promote.
- Creator sells often dominated same-slot sell flow (median share 100%); median creator-event reserve-price change was -3.17% in session4 and -3.94% in session5. The next later-slot fill was 1–8 slots later in session4 and 1–14 in session5.
- Decision: preserve creator sell as a separate risk-state event, but no automatic exit, veto or sizing change is approved. Next experiment must replay full portfolio scheduling with capacity reallocation and compare depth-normalized sell size, sell acceleration and confirmation variants.
- Full report: `research/CREATOR_SELL_AWARE_EXECUTABLE_EXIT_AUDIT_2026-12-26.md`.

Session 6 remains untouched. No live signing or real-money execution.


## Creator-sell size-threshold audit — superseded on 2026-12-27

The original exploratory position-level comparison is retained for audit history, but its reported +1.92 pp pooled improvement and threshold sensitivities are invalid. It used entry pre-state reserves for the hypothetical buy, inconsistent with the actual replay's post-entry execution state.

The corrected full chronological portfolio replay found no improvement: 0.5%/1% thresholds reduced combined realized PnL by about $0.00149; 2% was neutral. No losses were avoided, one small part of a winner was sacrificed, and no additional entries were admitted through capacity reallocation. Do not promote any creator-sell threshold or automatic creator exit.

- Superseded source: `research/CREATOR_SELL_SIZE_THRESHOLD_AUDIT_2026-12-26.md`.
- Corrected result: `research/CORRECTED_CREATOR_SELL_PORTFOLIO_REPLAY_2026-12-27.md`.
- Implementation: `analysis/corrected_creator_sell_portfolio_audit.py`; tests: `tests/test_corrected_creator_sell_portfolio_audit.py`.

Session 6 remains untouched. No live signing or real-money execution.


## 2026-12-27 correction: creator-sell exit threshold

The prior creator-sell threshold report is superseded. It used entry pre-state reserves for the hypothetical buy, inconsistent with the dynamic replay's post-entry execution state. Corrected replay on sessions 4–5 found no improvement: 0.5%/1% thresholds reduced combined realized PnL by about $0.00149; 2% was neutral. No losses were avoided, one small part of a profitable trade was sacrificed, and no additional entries were admitted through capacity reallocation. Do not promote creator-sell thresholds. See `research/CORRECTED_CREATOR_SELL_PORTFOLIO_REPLAY_2026-12-27.md`. Session 6 remains untouched.



## 2026-12-27 entry-time market / participant context alignment

- Added a strict pre-entry join of 17 receipt-time causal dynamic features to the actual session-4 and session-5 adaptive-v3 entry attempts. Each entry uses only the latest 500-ms feature snapshot with timestamp strictly earlier than entry_ms.
- Coverage: 125/127 entries had a prior feature snapshot; 83 resolved, 4 unresolved and 38 capacity-abstained. Two entries had no eligible feature snapshot. Among the 83 resolved joined entries, only 8 were wins and weighted mean v3 return was -9.70%.
- Effective buyer count, unique buyer rate and same-slot buyer breadth showed weak positive session-stratified rank associations (+0.240, +0.208, +0.207). Net buy depth was effectively zero (-0.016); wallet recurrence was weak (+0.087). No association survived correction across 17 feature tests (smallest adjusted q about 0.223).
- Single-session relationships were unstable: top-buyer share and sell acceleration looked adverse in session 4 but not session 5; buy-flow decay was most adverse in session 5. Do not promote thresholds, vetoes, or a composite score.
- Creator prior-seller cohort in session 5 was 1W/11L (mean -12.42%); first-time creator cohort among feature-joined resolved entries was 6W/34L (mean -9.30%), with one additional unresolved first-time entry. Session 4 had only one resolved prior-seller entry. No stable creator-history PnL edge.
- Report: research/ENTRY_TIME_CONTEXT_ALIGNMENT_AUDIT_2026-12-27.md. Reproducible script: analysis/entry_context_incremental_audit.py. Three unit tests added. Validation workflow updated to compile the script and run the tests.
- Decision: retain broader buyer participation as a candidate continuous context feature only; no change to entry rules, sizing, dynamic TP/SL, or trailing logic. Next, test one frozen feature family at a time against the same exact-chain portfolio baseline with abstentions and unresolved paths retained. Session 6 remains untouched.


## 2026-12-27 prior-wallet behaviour at actual entry vs exact-chain outcomes

- Re-tested the prior-session wallet sell-behaviour hypothesis against session-5 adaptive-combined-v3 entries, not later spot marks. Session-4 wallet profiles were built from first-10-second SOL-quoted TradeEvents; current-session features use only receipt-time events strictly earlier than each actual v3 entry.
- Coverage: 187 prior-profiled wallets (72 with observed sell fraction >=50%); 54 actual v3 entries, 53 resolved and 1 unresolved. Only 26/53 resolved entries had a buy from a prior-profiled wallet before entry.
- Historical sell fraction weighted by pre-entry buy SOL had effectively no relationship with exact-chain v3 net return (Spearman -0.016, n=26; partial -0.059 controlling pre-entry net buy SOL and unique buyer count). The earlier negative association against later spot reserve marks did not replicate on this more execution-relevant cohort/outcome.
- Share of pre-entry buy SOL from any prior-profiled wallet showed a weak positive association (rho +0.244, n=53; partial +0.253), but it is a one-session selected-cohort result and may reflect participant coverage rather than wallet skill. No rule is promoted.
- The 50% prior-seller split was descriptive only: 10 trades with such participation averaged -5.70% vs -11.57% for 43 without; not randomized, not a cutoff, and not proof of beneficial effect.
- Report: research/PRIOR_WALLET_EXACT_ENTRY_OUTCOME_AUDIT_2026-12-27.md. Script: analysis/prior_wallet_exact_entry_audit.py. Four unit tests added; validation workflow updated.
- Decision: do not use prior sell fraction as an entry veto; unknown wallets remain unknown. Require another independent chronological session before testing known-wallet participation as a continuous risk-context feature. Session 6 remains untouched.

## 2026-12-27 five-session pre-entry context audit

- Extended point-in-time feature/outcome alignment from the session-4/5 adaptive-v3 entry cohort to the all-event strict-chain replay across sessions 1–5. Each resolved replay entry uses the latest receipt-time-causal feature snapshot strictly before entry_ms; the entry-time and future snapshots are excluded.
- Coverage: 1,318 replay candidate rows: 888 had no external buy after the two-slot wait, 309 had an entry attempt but no continuous later-slot TP/SL state, and 121 resolved. Of the resolved entries, 120 had a strictly prior feature snapshot (16 wins / 104 losses); one resolved session-5 entry had no prior snapshot. Joined resolved mean net return was -6.17%; median -5.29%.
- Buy acceleration had pooled within-session rho +0.534 (3,000-stratified-permutation p=0.016), but session correlations reversed from -0.697/-0.656 in sessions 1/2 to +0.130/+0.345/+0.285 in sessions 3/4/5. BH q=0.272 across 17 feature tests. No feature survived correction.
- Net buy depth, buyer breadth, creator net selling and wallet recurrence also showed unstable session-specific associations. No entry threshold, veto, score, sizing, dynamic TP/SL or trailing rule is promoted.
- Report: research/FIVE_SESSION_PRE_ENTRY_CONTEXT_STRICT_CHAIN_AUDIT_2026-12-27.md. Script: analysis/five_session_entry_context_audit.py. Three unit tests added.
- Decision: keep the feature family descriptive only. The 1,197 unresolved candidate rows are the main coverage limitation; next prioritize later-slot chain-state continuity and sellability evidence before more threshold fitting. Session 6 remains sealed for independent confirmation.

## 2026-12-27 session-4 chain continuity closure and fixed-fee sizing audit

- Bounded historical TradeEvent backfills through the thirty-fourth recovery yielded 5,552 unique recovered TradeEvents. Final archive: artifact session4-thirty-fourth-recovery-52019208374, run 52019208374. Historical block time/transaction indices were retained only when returned; no receipt times were invented; exact virtual-reserve transition matching remained mandatory.
- The post-entry chain-gap audit now covers all 73 matched session-4 entries with zero zero-chain entries, zero no-later-slot entries, and zero no-fee-state entries. Minimum post-entry chain states 2, median 45, maximum 899. The data continuity blocker for this 73-entry cohort is closed; this does not claim complete market history outside the recovered cohort.
- Cumulative session-risk adaptive-v3 replay: 73 resolved, 0 unresolved, 3 wins / 70 losses, mean -32.45%, median -12.58%, worst -873.94%, realized net PnL -$0.946922, realized loss $1.004970, estimated peak drawdown $0.961815. Exit reasons: 63 hard loss cap, 6 adaptive protective, 3 adaptive trailing, 1 entry-flow invalidation.
- The concurrent-risk replay is a distinct portfolio policy: 47 resolved, 23 capacity abstentions, 3 unresolved (all no-exit-trigger rather than missing chain data), mean resolved -9.06%, median -7.98%, 4W/43L.
- The worst cumulative-risk percentage loss was a 14,929-lamport stake against 130,000 lamports of round-trip fixed network fees (870.8% of stake). Baseline stake median 1,942,094 lamports; median round-trip fixed-fee share 6.69%. This revealed that cumulative risk sizing can shrink into economically nonviable dust positions.
- Added optional --max-fixed-fee-share-pct, computed dynamically from the two-sided network fee. Default is off. Sensitivity on recovered session 4: 10% floor gives 49 resolved / 24 fee-floor abstentions, mean -9.10%, PnL -$0.718982; 5% gives 29 resolved / 44 abstentions, mean -8.30%, PnL -$0.505491; 2% rejects all 73 as the required 6.5m-lamport minimum exceeds initial per-slot stake. All remaining trades still lose money. No setting is approved as a trading rule.
- The same frozen fee-floor settings were applied to archived session 5 without retuning: baseline 53 resolved / 1 unresolved, mean -10.46%, PnL -$0.4986; 10% floor 37 resolved / 1 unresolved / 16 abstained, mean -6.82%, PnL -$0.3641; 5% floor 25 resolved / 1 unresolved / 28 abstained, mean -3.57%, PnL -$0.2050; 2% floor rejected all 54 before entry. Session 5 has prior research exposure and is not a pristine holdout. No fee-floor setting is promoted.
- Report: research/SESSION4_CHAIN_RECOVERY_AND_FIXED_FEE_FLOOR_AUDIT_2026-12-27.md. Script change: analysis/dynamic-exit-replay.py. Tests: tests/test_fixed_fee_floor.py.
- Validation run 52020006872 succeeded; 159 tests passed. Sensitivity run 52020006861 succeeded. Session 6 remains sealed; live signing remains disabled.
- Next: test the frozen fixed-fee floor on a separate session before any adoption, then examine the remaining three no-exit-trigger positions under the concurrent-risk policy. Do not interpret missing chain data as the remaining blocker; that gap is closed for these 73 entries.


## 2026-12-27 addendum — exit trigger and fee attribution

The session-4 adaptive-combined-v3 replay was decomposed into fixed network-fee share, net return, return with only the fixed network fee added back, and trigger-to-fill gap. The 63 hard-loss-cap labels had -37.20% mean net exit return but -5.20% mean after adding back only the fixed network fee. Across all 73 trades, the mean fixed-fee share was 28.03% of stake (median 6.69%, p90 36.36%, max 870.79%); mean trigger-to-fill gap was +0.087 pp (median +0.049 pp, p90 +3.82 pp). The fixed-fee share/net-return Pearson correlation was -0.999, a mechanical effect of subtracting a constant fee from variable stake sizes. This is a cost-accounting diagnosis, not a trading edge. Keep fee feasibility separate from stop logic; no stop, trailing, or entry rule is promoted. Full report: [SESSION4_DYNAMIC_EXIT_FEE_ATTRIBUTION_AUDIT_2026-12-27.md](SESSION4_DYNAMIC_EXIT_FEE_ATTRIBUTION_AUDIT_2026-12-27.md). Reproducible script and tests: `analysis/fixed_network_fee_attribution_audit.py`, `tests/test_fixed_network_fee_attribution_audit.py`.


### Session-5 fixed-network-fee attribution cross-check — 2026-12-27

The same attribution was applied to the archived session-5 adaptive-v3 replay: 54 entries, 53 resolved, 1 unresolved; 35 hard-loss-cap exits among resolved trades. Mean net return was -10.46%, and mean after adding back only fixed network fees was -2.32% (median -4.07%); curve/protocol fees and modeled slippage remain included. Fixed network-fee share averaged 8.07% (median 6.15%, p90 16.48%, max 30.54%). Mean trigger-to-fill gap was -1.41 pp, median -0.85 pp, p90 +3.08 pp. Fee-share/net-return correlation across the 53 resolved pairs was -0.628, compared with -0.999 in session 4; do not generalize the session-4 extreme. Session 5 is not a pristine holdout. The unresolved trade is excluded from return and correlation statistics. No rule is promoted. See [session-4/5 attribution audit](SESSION4_DYNAMIC_EXIT_FEE_ATTRIBUTION_AUDIT_2026-12-27.md).


### Trigger-state context check — 2026-12-27

The new fee-attribution script also records last-five-external-event flow and precise position-specific exit-impact ratio at each adaptive trigger. In session 4, only 2/63 hard-loss-cap exits had at least two external sells in that window, versus 6/6 adaptive protective exits; median precise exit-impact ratio vs entry was 0.28 for hard-cap exits and 0.88 for protective exits. Session 5 showed the same broad split: 2/35 hard-cap exits had at least two sells (median impact ratio 0.23), while 4/4 flow-thesis exits had negative flow and at least two sells. This suggests hard price-loss exits are not generally coincident with the measured sell-wave condition or worsening immediate position-specific impact; it does not validate the flow condition as a profitable exit predictor. Creator identity mismatch and constant-product quote limitations remain. Details are in the fee attribution report.

### Fee-independent hard-loss trigger-basis audit — 2026-12-27

The hard-loss cap is currently evaluated on net return after the fixed 130,000-lamport round-trip network fee. A shadow recalculation added back only each trade's fixed network-fee share at every recorded pre-trigger state (curve/protocol fees and modeled slippage remain). Among hard-loss-cap exits, session 4 had 63 trades: median trigger return before fixed network fee -4.40%, mean -5.31%; only 7 had crossed -8% by the original trigger, while 56 had not. Session 5 had 35 such exits: median -4.12%, mean -4.47%; only 4 had crossed -8%, while 31 had not. Seven session-5 hard-cap triggers were at or above zero after adding back only the fixed network fee. This indicates that the nominal hard-loss label is stake/fee-denominator-sensitive. It is a shadow diagnostic only: history ends at the original trigger and does not simulate alternate fills or later price paths. No new stop threshold is approved.

The adaptive-combined-v4-precise-depth policy was also compared directly with v3 in both archived datasets. Trade status, trigger timing, exit slot, and numeric outcomes were identical; only reason labels changed. Therefore v4 showed no measurable improvement in these samples. The next implementation research should separate fee-independent market/strategy risk state from full economic net PnL, then replay a frozen shadow rule with successor fills before considering promotion. Session 6 remains sealed.



## 2026-12-27 — adaptive v5 fee-independent risk replay

Implemented and replayed `adaptive_combined_v5_fee_independent`. Its adaptive risk mark is economic net return plus only the fixed round-trip network-fee share; the economic exit/PnL calculation still includes all costs. V5 uses precise reserve-impact ratios. V3/v4 remain separate controls.

- Report: [ADAPTIVE_V5_FEE_INDEPENDENT_EXIT_REPLAY_2026-12-27.md](ADAPTIVE_V5_FEE_INDEPENDENT_EXIT_REPLAY_2026-12-27.md).
- Session 4: 73 matched entries. Baseline v5 resolved 35, had 3 unresolved, and capacity-abstained on 35; realized PnL -$0.5595, estimated max drawdown $0.7581. V3 resolved 73 with PnL -$0.9469 and estimated drawdown $0.9618. V5's apparent aggregate reduction is confounded by 35 fewer positions being opened/resolved and worse worst-trade tail (-58.31% vs -873.94% under v3). At 10%/5% fee floors v5 also had much lower activity and a materially worse worst trade.
- Session 5: 54 matched entries. Baseline v5 resolved 44, had 3 unresolved and 7 capacity abstentions; mean resolved net return -11.13%, realized PnL -$0.4784, estimated max drawdown $0.5996. V3 resolved 53, had 1 unresolved, mean -10.46%, PnL -$0.4986, drawdown $0.6000. V5's worst resolved return was -65.16% vs -34.74%. At 10% and 5% fee floors v5 aggregate PnL/drawdown were worse than v3.
- The 10% and 5% fee-floor sensitivity confirms no robust v5 edge. Lower aggregate losses in some rows are explained by fewer positions, not proven better selection or positive expectancy. No stop, trailing, flow, sizing, or fee-floor rule is approved.
- Validation run [52068674031](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674031): 167 tests passed. Session-4 replay [52068674050](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674050); session-5 replay [52068674026](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674026).
- Session 6 remains sealed; live signing/trading remain disabled.

### Next experiment

Investigate v5's longer position occupancy and tail fills without retuning on these same samples: build a matched per-entry trigger-to-successor audit with trigger risk mark, full net mark, depth/flow state, successor fill, and portfolio-slot occupancy timeline. Then freeze the hypothesis and evaluate on a genuinely separate session. Keep unresolved positions unresolved.


## 2026-12-27 — adaptive v5 matched trigger/fill/occupancy audit

Completed the follow-up audit on the archived session-4 and session-5 baseline replay outputs. The script matches the same candidate entries by mint/source-line, reopens exact linear reserve components, independently recomputes trigger and next fee-complete successor quotes, and reproduces the three-position same-slot occupancy convention.

- Full report: [ADAPTIVE_V5_MATCHED_TRIGGER_FILL_OCCUPANCY_AUDIT_2026-12-27.md](ADAPTIVE_V5_MATCHED_TRIGGER_FILL_OCCUPANCY_AUDIT_2026-12-27.md).
- Session 4: v3 73 resolved; v5 35 resolved, 3 unresolved, 35 capacity-blocked. Median resolved entry-to-exit duration 5 slots v3 vs 14 v5. Among 35 matched triggered positions, v5 triggered later in 17 and at the same slot in 18; none earlier.
- Session 5: v3 53 resolved/1 unresolved; v5 44 resolved/3 unresolved/7 capacity-blocked. Median resolved duration 3 slots v3 vs 5 v5. Among 45 positions triggered by both, v5 triggered later in 22, same in 20, earlier in 3. Among 44 resolved by both, v5 exited later in 20, same in 23, earlier in 1.
- Trigger-to-fill slot distance median remained one for both versions, but successor execution remains a tail risk. Session 5 v5 median trigger-to-fill gap was -1.261 pp, with worst -48.40 pp. The three unresolved v5 positions were not marked flat or assigned a final return.
- Reconstructed trigger and successor quotes matched original replay values within floating-point rounding (maximum absolute error <1.5e-13 pp). This validates chain/quote reconstruction, not predictive edge.
- Conclusion: v5's main operational weakness is extended occupancy blocking subsequent candidates, plus severe next-successor execution tails in session 5. Do not promote v5, increase capacity, or tighten stops based on these same samples.
- Session 4 audit [52069541373](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541373); session 5 audit [52069541352](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541352); validation [52069541338](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541338), 171 tests passed.
- Session 6 remains sealed; live signing/trading remain disabled.

### Next experiment

Separate per-entry exit quality from portfolio capacity. Run a shadow per-entry v3/v5 replay on all 73/54 candidates without slot blocking, retaining actual policy-specific stake and full execution costs; compare outcomes and unresolved coverage. Keep the real three-slot portfolio replay alongside it as the deployability constraint. Do not tune thresholds on these sessions; freeze any candidate before testing on a genuinely separate session.


## 2026-12-27 — independent per-entry shadow and changed-exit attribution

Completed a per-entry shadow replay that removes portfolio slot blocking and cumulative session-loss recycling. All candidates were replayed under both v3 and v5 using the same 5,747,126-lamport initial per-position risk slice (2.262% round-trip fixed-fee share), exact reserve paths, event fees and modeled slippage.

- Independent shadow report: [ADAPTIVE_V5_INDEPENDENT_PER_ENTRY_SHADOW_2026-12-27.md](ADAPTIVE_V5_INDEPENDENT_PER_ENTRY_SHADOW_2026-12-27.md).
- Changed-exit report: [ADAPTIVE_V5_CHANGED_EXIT_ATTRIBUTION_2026-12-27.md](ADAPTIVE_V5_CHANGED_EXIT_ATTRIBUTION_2026-12-27.md).
- Session 4 (73 candidates): v3 66 resolved/7 unresolved; v5 64/9. Mean -9.18% vs -8.44%, but v5 median and p10 were worse. Of 64 jointly resolved pairs, 52 identical, 5 v5 better, 7 worse.
- Session 5 (54 candidates): both 50 resolved/4 unresolved. Mean -5.28% v3 vs -5.53% v5; v5 median slightly worse, p10/worst identical. Of 50 jointly resolved pairs, 32 identical, 7 better, 11 worse.
- Changed-exit attribution covers 14 session-4 candidates (including 2 v5 no-trigger unresolved cases) and 18 session-5 candidates. The fee add-back changes absolute thresholds: at this stake, economic hard-loss threshold becomes -10.262% and economic trailing activation becomes +1.738% peak. This explains some timing changes, but not an edge.
- No v5 rule promoted. Validation [52070313036](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070313036) passed 174 tests. Audits [session 4](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070312978) and [session 5](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070312947).
- Session 6 remains sealed; live signing/trading remain disabled.

### Next experiment

Freeze v3 as the baseline and v5 as a non-promoted comparison. Do not parameter-sweep sessions 4/5. The next research should use a genuinely separate session and test whether the fee-independent basis generalizes. If no independent session is available, continue only with explanatory microstructure attribution—e.g. how the rolling external-flow window changes between v3 and v5 trigger states—and do not claim strategy improvement.


## 2026-12-27 — flow-window attribution and v5 diagnostics verification

Extended the changed-exit audit to quantify rolling external-flow transitions and trigger-to-successor fill gaps. Also corrected v5 diagnostic output so protective/trailing boundaries and breach flags are present in trade records and use the same fee-independent risk mark as the actual policy decisions.

- Changed-exit report updated: [ADAPTIVE_V5_CHANGED_EXIT_ATTRIBUTION_2026-12-27.md](ADAPTIVE_V5_CHANGED_EXIT_ATTRIBUTION_2026-12-27.md).
- Among changed jointly resolved pairs, the last-five-event flow condition (non-positive net external flow plus at least two external sells) became active at the v5 trigger in 9/12 session-4 pairs and 12/18 session-5 pairs. Sell counts increased in 9/12 and 16/18 respectively. This reflects later trigger-time sampling and is not causal evidence.
- Immediate successor-fill association was inconsistent across sessions: in session 4, flow-active groups had more adverse median fill gaps; in session 5, flow-inactive groups had worse median gaps. Do not use this flag as a standalone execution predictor.
- V5 diagnostics now expose protective/trailing boundaries, diagnostics and correct risk-basis breach flags. The policy decision and PnL formulas are unchanged. Added regression assertions.
- Validation [52070902591](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070902591) passed 174 tests. Session-4 replay audit [52070902533](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070902533) and session-5 audit [52070902500](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070902500) succeeded.

### Next step

Do not retune v3/v5 on sessions 4/5. The only valid performance decision requires a genuinely separate, unlocked session; session 6 remains sealed. Continue research on the participant side without promoting the rolling flow flag: inspect creator-versus-external sell attribution and wallet-history quality at changed trigger states, and label ambiguous identities rather than treating all sells as independent external participants. Keep live signing/trading disabled.


## 2026-12-27 — creator identity and external-flow attribution

Completed the point-in-time creator identity audit on session 4 and session 5, plus a complete session-5 signer verification and a first creator-migration instruction trace.

- Report: [ADAPTIVE_V5_CREATOR_IDENTITY_FLOW_ATTRIBUTION_AUDIT_2026-12-27.md](ADAPTIVE_V5_CREATOR_IDENTITY_FLOW_ATTRIBUTION_AUDIT_2026-12-27.md).
- Launch creator is taken from the creator field on the earliest create TradeEvent. Creator wallets considered at each trigger are limited to the launch creator and creator-field values observed in the reserve-chain prefix through that trigger. Future component events are excluded.
- Session 4 row-level / launch-plus-prefix-filter / launch-creator-only flow flags: v3 38 / 37 / 33; v5 45 / 44 / 40. Session 5: v3 17 / 14 / 14; v5 28 / 21 / 21. No missing raw rows or ambiguous-creator events in measured trigger windows.
- Session 5: 26 mints had exactly one creator-field transition; in all 26 the initial creator field matched the create-event launch creator. The launch creator appeared as user on 127 events despite a different current creator field, including 121 sells across 24 mints and 19 wallets, totaling 147.5261 SOL.
- **121/121 mismatch sells are signer-confirmed:** all identify the launch creator as both fee payer and explicit signer. The original archive held 20; targeted RPC recovered the other 101.
- One mint has a directly observed MigrateBondingCurveCreator instruction between the old and new creator-field events. The decoded event shows old_creator is the launch creator and, in this sample, new_creator equals the sharing_config account and the subsequent TradeEvent creator field. The launch creator signed the transaction. This confirms one migration mechanism and shows the post-migration creator field can be a fee-sharing config address, not the original creator wallet; it does not establish that all 26 transitions use it.
- First transition-history scan: 52 address queries, 50 at the 1,000-signature limit, one rate-limited query, 11 transaction lookup errors, and one migration instruction found. A paginated retry is underway; missing instructions in other intervals are not conclusive.
- Conclusion: row-level user-differs-from-current-creator can incorrectly label launch-creator sells as external after creator-field changes. Preserve raw row-level, launch-creator-only, and launch-plus-prefix creator-filtered flow separately. This is a data-quality correction, not a proven strategy edge.
- Validation [52077571627](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52077571627) passed 188 Python tests plus Node parser tests. Session 4/5 signer audits [52073383714](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52073383714) and [52075095294](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52075095294).

### Next research

Complete the paginated signature scan and inspect last-old-creator boundary transactions for all 26 mints. Verify whether MigrateBondingCurveCreator or another creator-migration instruction explains the remaining creator-field transitions. Keep signer identity, creator identity, funding provenance, and beneficial-control inference separate. Session 6 remains sealed; live signing/trading remain disabled.
