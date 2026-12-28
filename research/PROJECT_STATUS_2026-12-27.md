# Pumpfun-Sniper current status — 2026-12-27

## Scope and safety

The repository remains an offline Solana/Pump.fun collection and replay research project. No wallet signing or real-money execution is enabled. Session 6 remains untouched as a future independent confirmation set.

## Earlier baseline correction — PR #8

PR [#8](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/8) merged as `122a9ee42e1855a7e752db4ffb7209236777595b`.

It separates:
- declared launch creator (`creator_arg`);
- create instruction payer (`create_payer` / `create_user`);
- creator value observed on each TradeEvent.

Feature schema v2 now reports launch-creator flow, per-TradeEvent creator-role flow and creator identity coverage separately. External-flow features exclude both known creator roles. The old `creator_net_sell` field remains a backward-compatible alias for the mutable per-TradeEvent creator role.

Validation [52108940095](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108940095) passed 193 tests.

## Five-session rebuild

Dynamic walk-forward [run 52108988435](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988435) completed successfully. Artifact [17975379096](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988435/artifacts/17975379096).

- Rebuilt all five archived sessions, 1,312 feature-bearing mints and 26,212 causal snapshots.
- Declared launch-creator coverage was 100% on all 1,312 feature-bearing mints.
- The old feature builder had misclassified 274 launch-creator buys and 660 launch-creator sells as external across 368 mints after creator-field transitions.
- Exact strict-chain replay summaries remained identical to the previous artifact. The correction changed attribution features, not reserve chains or execution labels.
- All eight fee/slippage walk-forward configurations still generated zero paper candidates.
- At event fees / 100 bps per side, abstentions were: 9,992 low-confidence unknown regimes, 148 high-entropy unknown regimes, and 16,072 known regimes with non-positive lower-confidence utility. No candidate was emitted.

This correction fixes a material identity attribution error. It does not create a profitable signal or justify weakening the abstention gates.

## Next work

1. Keep feature schema v2 and creator roles separate.
2. Continue the actual entry-family comparison on identical exact-chain candidate universes; measure market/curve, external-flow, participant, creator and execution/liquidity families separately before combinations.
3. For every family, preserve no-entry abstentions, entered-unresolved positions, fee coverage, exact successor fills, capacity effects and tail losses.
4. Do not add expert weights or creator thresholds based on this five-session result. No threshold tuning on these sessions.
5. Use Session 6 only after feature definitions and evaluation protocol are frozen.

No Helius collection was performed for this correction/replay. Live signing and real-money execution remain disabled.


## Latest feature-family experiment — 2026-12-27

The prior-only five-session feature-family ablation completed in [run 52110787399](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52110787399), artifact [17975634809](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52110787399/artifacts/17975634809).

- 1,318 replay candidate rows: 888 no-entry abstentions, 430 entry attempts, 121 resolved and 309 entered-unresolved.
- Session 1 was the normalization warm-up. Sessions 2–5 contributed 110 resolved scored entries (15 positive, 95 non-positive).
- Declared launch-creator selling was the only family with a statistically significant association with continuous resolved net return after the five-family correction: within-session weighted Spearman +0.270, permutation p=0.0035, BH q=0.0175.
- This is not a winner signal: within-session AUC was 0.522 in the only session with both outcome classes (52 entries). Treat it as a possible loss-severity/context feature requiring independent confirmation, not an entry rule.
- Market/curve, external flow and participant families were not significant. Chain observability was not significant.
- The test used the existing first-external-buy entry family. The separate matched entry-timing experiment is now complete; see below.

Full result and limits: [ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md](ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md).

### Latest matched entry-timing replay — 2026-12-27

The matched five-session replay completed successfully in [run 52112480420](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52112480420), artifact [17977114643](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52112480420/artifacts/17977114643).

- Compared first, second and third eligible external buys after a two-slot wait, plus first eligible buys after four- and six-slot waits.
- All five variants used the same 1,318 candidate rows, $1 stake, event-specific protocol/creator fees, 100 bps adverse slippage per side, 65,000 lamports network fee per side and fixed +8%/-5% net exits.
- Baseline: 430 entry attempts, 121 resolved (16 TP / 105 SL), 309 entered-unresolved and 888 no-entry abstentions.
- Second-buy: 97 resolved (11 TP / 86 SL); third-buy: 88 resolved (7 TP / 81 SL). Wait-4: 121 resolved (14 TP / 107 SL); wait-6: 115 resolved (11 TP / 104 SL).
- All 25 session/variant resolved-only means were negative. Alternatives did not show a stable improvement. Wait-4 and wait-6 selected the exact same trigger event as baseline for 85.5% and 75.7% of common entries, respectively.
- Resolved-only results are not whole-cohort expectancy; 309 baseline entries remained unresolved. This replay is per-mint and did not apply portfolio capacity.
- Reserve transitions map to linear exact-reserve components, but entry trigger selection still uses local receipt elapsed time and slot eligibility. It does not establish exact intra-slot execution order.

Full report: [MATCHED_ENTRY_TIMING_RESULTS_2026-12-27.md](MATCHED_ENTRY_TIMING_RESULTS_2026-12-27.md). Protocol: [MATCHED_EXACT_CHAIN_ENTRY_TIMING_PROTOCOL_2026-12-27.md](MATCHED_EXACT_CHAIN_ENTRY_TIMING_PROTOCOL_2026-12-27.md).

### Parsed-stream timing and metadata coverage audit — 2026-12-27

The original five raw session artifacts were inspected directly (no RPC calls) and coverage is documented in [PARSED_STREAM_TIMING_AND_METADATA_COVERAGE_2026-12-27.md](PARSED_STREAM_TIMING_AND_METADATA_COVERAGE_2026-12-27.md).

- 24,422 TradeEvent rows across 23,282 unique signatures. Every TradeEvent has slot, outer instruction index, inner instruction index, protocol fee bps and creator fee bps; transaction_index is null on all rows.
- All 13,438 retained raw transaction records have transaction-level fee_lamports and fee_payer, but their block_time, transaction_index, compute_units_consumed and pre/post balance arrays are absent.
- Joining raw records to TradeEvent signatures covers only 7,761 / 23,282 signatures (33.33%). The 65,000-lamport fee used in the matched replay is a proxy, not actual historical per-trade fee coverage.
- Zero-tolerance reserve reconstruction finds 16,534 exact reserve edges, including 7,926 same-slot cross-signature edges. There are zero receipt-time inversions on linked edges and no branch/cycle nodes in the summaries. This allows ordering within a connected linear reserve component, but not across disconnected or isolated events.
- The detailed raw transaction retention filter is selective; the compact TradeEvent tape is broader. Raw fee rows alone must not be treated as complete fee coverage for the trade cohort.

The archived workflow now runs [parsed_stream_metadata_coverage_audit.py](../analysis/parsed_stream_metadata_coverage_audit.py) for each of the five sessions and uploads the results.

PR [#16](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/16) also updates future Parsed Streams TradeEvents to carry transaction-level fee lamports and fee payer, plus optional compute units, block time and transaction index when the stream supplies them. These values are repeated on each TradeEvent from the same signature and must be deduplicated by signature when accounting for transaction costs. Historical archives are unchanged; transaction_index and blockTime remain null where the source did not provide them.
PR [#19](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/19) now runs the metadata coverage audit automatically after each new Parsed Streams collection and stores the JSON report in the same artifact. This is local processing only and adds no Helius/RPC requests. No new collection has been started.

PR [#18](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/18) adds the reserve-chain-ordered replay. Its five-session run [52124509443](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52124509443), artifact [17981852394](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52124509443/artifacts/17981852394), completed successfully.

- Baseline chain-ordered trigger: 379 entry attempts, 117 resolved (16 TP / 101 SL), 262 entered-unresolved, 51 unorderable abstentions and 939 no-entry abstentions.
- Second-buy: 92 resolved (10 TP / 82 SL); third-buy: 84 resolved (7 TP / 77 SL); wait-4: 115 resolved (14 TP / 101 SL); wait-6: 108 resolved (11 TP / 97 SL).
- All 25 session/variant resolved-only means were negative. Reserve-chain ordering agreed with the prior receipt-time trigger signature for nearly all orderable mints; it mainly abstained on candidates outside linear components and grouped same-signature events as one transaction.
- It did not create a profitable or stable entry signal. Receipt-time 2s/10s eligibility remains provisional; network fee remains a fixed proxy; no portfolio-capacity simulation was applied.

Full results: [CHAIN_ORDERED_ENTRY_TIMING_RESULTS_2026-12-27.md](CHAIN_ORDERED_ENTRY_TIMING_RESULTS_2026-12-27.md).

### Next step

Do not tune entry rules on sessions 1–5. The next meaningful research improvement is a fee-aware portfolio-capacity replay using complete per-signature transaction metadata from a future collection. The collector now retains transaction fee and fee-payer fields on every compact TradeEvent when supplied by Parsed Streams; aggregate these once per signature. Keep Session 6 sealed until the fee-aware portfolio protocol is frozen. Do not perform a historical RPC backfill without a resumable cache, rate limit and explicit credit budget. Live signing/trading remain disabled.


## Transaction-fee-aware dynamic replay — 2026-12-27

PR [#20](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/20) introduced the causal, signature-deduplicated fee estimator. PR [#21](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/21) added explicit entry/exit transaction-fee accounting. PR [#22](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/22) integrated it into `analysis/dynamic-exit-replay.py`.

- `--network-fee-mode fixed` remains the default and preserves the prior fixed 65,000-lamport-per-side comparison.
- `--network-fee-mode transaction` prices entry with its exact signature fee or a strictly prior-slot p90 estimate; it also requires a prior-slot p90 expected exit fee at entry.
- Each later mark and exit fill uses its exact transaction fee or the causal prior-slot p90 fallback. Net return subtracts entry and exit transaction fees separately.
- The existing three-position cap, risk-budget and session-loss controls remain in the engine. Pump protocol/creator fee bps remain a separate setting.
- Validation run [52137718001](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52137718001) passed, including Python compilation and the full unit-test suite.

Historical S1–S5 compact TradeEvents do not contain transaction fee fields; raw transaction joins cover only 33.33% of unique TradeEvent signatures. Therefore no valid fee-aware historical performance claim can be made. Transaction mode must abstain when fee evidence is insufficient. Future Parsed Streams collection must first pass the automatic metadata coverage audit before this mode is interpreted. No collection/RPC was started, no live signing/trading is enabled, and Session 6 remains sealed.

Protocol: [TRANSACTION_FEE_AWARE_DYNAMIC_REPLAY_PROTOCOL_2026-12-27.md](TRANSACTION_FEE_AWARE_DYNAMIC_REPLAY_PROTOCOL_2026-12-27.md).

## Next action

The code path is now integrated, but it has not yet been evaluated on a future dataset with complete transaction-level metadata. The next valid experiment is a new Parsed Streams collection with the automatic per-collection metadata audit, followed by a fee-aware replay only if signature-level coverage is adequate. Do not backfill historical archives or open Session 6 as a workaround.


## Transaction-final reserve-state correction — 2026-12-27

PR [#23](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/23) corrects executable-state handling in `analysis/dynamic-exit-replay.py`.

A Solana transaction may emit multiple TradeEvent rows for the same mint. Treating each notification as an independent executable reserve state can create intermediate marks, triggers, and hypothetical fills that cannot be executed between instructions inside the same transaction. The replay now:
- Selects the final same-signature same-mint reserve state for a hypothetical entry quote.
- Evaluates post-entry marks and exit successor fills only on the final event for each signature.
- Retains the original candidate source line separately from the final-state entry source line.
- Keeps rows without signatures as individual states.

Tests cover repeated signatures, missing signatures, and non-consecutive repeated signatures. Validation run [52140598323](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52140598323) passed. This fix applies to both fixed and transaction-fee modes; it does not establish a profitable strategy or change the historical S1–S5 data. No collection/RPC was started, live signing/trading remains disabled, and Session 6 remains sealed.


## Transaction-fee replay integration regression test — 2026-12-27

PR [#24](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/24) adds an end-to-end unit test for the transaction-fee-aware dynamic exit path.

- Confirms the entry transaction fee and the selected exit transaction fee are charged separately.
- Confirms that when one Solana transaction emits multiple same-mint TradeEvents, only its final reserve state can trigger the exit; the replay cannot manufacture a trigger/fill between instructions in the same transaction.
- The test-only PR passed the full repository validation workflow [52142658341](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52142658341) and was squash-merged as `86c6658523cf4d6a56a495482902d5bda941ef3c`.

This adds regression coverage; it does not change production replay logic or establish profitability. No historical data was changed, no Helius/RPC collection was started, live signing/trading remains disabled, and Session 6 remains sealed.


## Signature-level transaction metadata audit — 2026-12-27

PR [#25](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/25) extends the Parsed Streams metadata coverage report beyond row-level percentages.

Transaction-scoped values (especially network fees) are repeated across compact TradeEvent rows and must be assessed by unique signature. The report now includes, for each metadata field:
- unique signatures with a non-null value on at least one TradeEvent row;
- unique signatures with a non-null value on every row for that signature;
- unique signatures with conflicting distinct non-null values across their rows.

Existing row-level coverage and raw-transaction-to-TradeEvent signature join metrics remain intact. Validation [52145239296](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52145239296) passed and PR #25 was squash-merged as `53bc26a1814ede4b59e588cf25b4201ad7169abb`.

This makes future collection audits more informative; it does not improve the 33.33% historical signature join, alter archived data, or prove fee-aware profitability. No collection or RPC calls were started, live signing/trading remains disabled, and Session 6 remains sealed.

## Recommended next evidence gate

Before any fee-aware portfolio replay is interpreted, a new Parsed Streams session should pass a data-quality gate using the generated metadata coverage report. At minimum, inspect unique-signature fee coverage, within-signature fee conflicts, raw-transaction join coverage, timestamp basis, and reserve-chain connectivity. If fee coverage is too sparse or conflicts exist, stop and diagnose the collector/source rather than silently falling back to fixed fees or presenting partial results as representative.

Collection has not been started; a separate explicit go-ahead is required before invoking the Helius-backed collection workflow.


## Run 13 Parsed Streams collection and per-launch completeness audit — 2026-12-27

The 30-minute Parsed Streams collection completed successfully in [run 52148521337](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52148521337); raw artifact [17992577467](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52148521337/artifacts/17992577467). The artifact was downloaded and inspected. A reproducible per-launch audit is added in [launch_completeness_audit.py](../analysis/launch_completeness_audit.py); detailed results and limits are in [RUN13_LAUNCH_COMPLETENESS_AUDIT_2026-12-27.md](RUN13_LAUNCH_COMPLETENESS_AUDIT_2026-12-27.md).

- 1,149 launches: 699 Mayhem-excluded and 450 non-Mayhem. Of the non-Mayhem launches, 281 have a nominally complete first-ten-minute observation window by launch receipt time + 10 minutes <= collection deadline; 169 launched too late.
- In the 281-launch cohort, 246 had at least one TradeEvent and 35 had none. The first-ten-minute tape has 25,755 rows, 25,607 unique signatures, 12,988 buys and 12,767 sells.
- The v0.2 filter recorded 393 decisions overall (51 pass, 342 fail). Within the complete-window cohort: 27 pass, 215 fail and 39 have no recorded decision. The 24 remaining passes are late launches and are not part of the full ten-minute cohort.
- All 25,755 first-ten-minute TradeEvent rows have transaction fee and all four reserve fields. Only 7,241 / 25,607 unique signatures (28.27%) join to retained detailed raw transactions.
- Six WebSocket reconnect gaps total 6.681 seconds. Windows are nominally complete, not perfectly continuous. Receipt timestamps are local observation times, not chain execution times; block_time, transaction_index and compute units remain absent.

The filter is a collection-retention screen, not a security or profitability label. Preserve all 281 launches for controls; do not analyze only the 27 passes. Next: per-mint reserve-chain continuity/gap audit, then matched comparison of passed, failed and undecided groups. No additional Helius/RPC collection was started, Session 6 remains sealed, and live signing/trading remain disabled.


## Run 13 reserve continuity audit — 2026-12-27

The first-ten-minute reserve continuity audit for run 13 is documented in [RUN13_RESERVE_CONTINUITY_AUDIT_2026-12-27.md](RUN13_RESERVE_CONTINUITY_AUDIT_2026-12-27.md) and reproducible with [launch_window_reserve_audit.py](../analysis/launch_window_reserve_audit.py).

- Across 281 nominally complete non-Mayhem launch windows, 25,755 TradeEvent rows were considered. 25,056 were positive reserve transitions; 699 zero-amount/nonpositive-reserve rows were excluded from price-path graph construction.
- Exact virtual-reserve matching produced 24,826 edges connecting 25,044 events, with 12 isolated valid events.
- 230 observed components were all linear: zero ambiguous, branch or cycle components. However, 20 of the 205 mints with valid transitions have multiple disconnected components; 185 have one component. Disconnected components are not ordered relative to one another.
- 76 mints have no valid transition events: 35 have no TradeEvents in the window and 41 have only zero-amount events.
- All 27 v0.2 filter-pass mints have valid reserve-transition data; 167/215 failed and 11/39 undecided mints do. Keep rejected and undecided mints as controls.
- Individual TradeEvents are not all executable states: same-transaction multiple TradeEvents must still be collapsed to final transaction state before hypothetical replay. The graph establishes observed reserve continuity, not SDK-exact fills or profitability.

No complete 30-minute post-launch outcome window exists in this 30-minute collection. Do not use it to claim 30-minute 1.5x outcome coverage. No additional Helius/RPC collection, wallet signing or live trading was performed; Session 6 remains sealed.


## Run 13 first-ten-minute price-path audit — 2026-12-27

The first-ten-minute reserve-price path comparison is documented in [RUN13_PRICE_PATH_AUDIT_2026-12-27.md](RUN13_PRICE_PATH_AUDIT_2026-12-27.md) and reproducible with [launch_window_price_path_audit.py](../analysis/launch_window_price_path_audit.py).

The audit reconstructs the full exact reserve chain first, then retains only the final same-mint TradeEvent per transaction signature, matching the repository's executable-state rule. It includes only mints with one linear component; fragmented histories are not stitched.

- 185/281 full-window launches have one linear final-transaction price path: 22 filter passes, 152 failures and 11 undecided. 20 are fragmented and 76 have no valid positive reserve transitions.
- Across all included paths, filter-pass median price at 2s was 2.330x the first observed pre-price; median maximum additional upside after 2s was only 1.061x; median final price was 0.721x the 2s price.
- In the cleaner create-transaction-baseline subset (16 passes, 145 failures), passing launches had a median 2.056x price multiple by the decision point. None of the 16 gained another 50% after that point; median final price was 0.622x the decision price. Seven of 145 failed launches gained another 50% after 2s.
- This suggests v0.2 is a late momentum confirmation, not a demonstrated continuation entry signal. The cohort is small and these are reserve marks, not net returns. Fees, slippage, latency and execution are not modeled.
- The 30-minute collection has no complete 30-minute post-launch windows; it cannot validate a 1.5x/30m screen.

Do not use v0.2 pass as an entry trigger. Preserve rejected launches as controls and investigate a later pullback/reclaim entry only on the same exact reserve paths with final transaction states, fees and portfolio capacity. No new Helius/RPC collection, wallet signing or live trading was performed; Session 6 remains sealed.


## Run 13 pullback/reclaim exploration — 2026-12-27

The first-ten-minute pullback/reclaim grid is documented in [RUN13_PULLBACK_RECLAIM_EXPLORATION_2026-12-27.md](RUN13_PULLBACK_RECLAIM_EXPLORATION_2026-12-27.md) and reproducible with [launch_window_pullback_reclaim_audit.py](../analysis/launch_window_pullback_reclaim_audit.py).

- Tested causal first pullback/reclaim entries after the 2s decision point: 10%, 20% and 30% drawdowns from the running peak, followed by 5%, 10% or 15% recovery from the running trough.
- No v0.2-pass entry in any tested configuration achieved another 50% upside after entry. For 10% pullback / 5% reclaim, 10 passing mints entered; median max upside was 1.096x and median final mark was 0.860x entry. For 20% / 5%, five passed mints entered; median max upside was 1.027x and median final was 0.882x.
- The failed cohort produced more +50% upside cases than the pass cohort in every tested configuration, but sample sizes are small and results are gross reserve marks only.
- This is not evidence to adopt the failed cohort as a strategy. Do not tune the grid on this one collection. No fees, slippage, latency, execution failures or portfolio capacity are modeled.

The current two-second v0.2 filter should remain a collection cohort label, not an entry gate. The target 30-minute outcome criterion remains untested: this collection contains no complete 30-minute post-launch window. A 40-minute Parsed Streams collection would allow launches in the first ten minutes to receive a full 30-minute observation period and would require separate explicit approval. Session 6 remains sealed; no wallet signing or live trading.


## Run 13 matched multi-timepoint entry-context replay — 2026-12-27

Reproducible script: [run13_multitime_entry_context_audit.py](../analysis/run13_multitime_entry_context_audit.py). Full report: [RUN13_MULTITIME_ENTRY_CONTEXT_REPLAY_2026-12-27.md](RUN13_MULTITIME_ENTRY_CONTEXT_REPLAY_2026-12-27.md). Dataset replay and validation passed in [GitHub Actions run 52163918428](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52163918428).

The audit used the 281 complete ten-minute launch cohort and first-five-minute reserve chains: 188 single linear chains, 17 fragmented/ambiguous, zero conflicting duplicate keys. It compares entries after 500ms/1s/1.5s/2s snapshots, with a two-slot wait and a strict under-10-second entry limit.

On the 72 mints with resolved outcomes at all four snapshots, mean net results were -7.44%, -10.68%, -7.11% and -8.22%. No timing point was profitable. The strongest of 32 tested pre-entry feature associations was 2s sell volume (rho -0.281, p 0.0169), but it was not significant after multiple-testing correction (q 0.542). No entry filter is promoted.

The report is exploratory and based on one collection; the matched cohort excludes launches without an eligible trigger or resolved outcomes at every snapshot. Keep Session 6 sealed, preserve all launches as controls, and do not collect more data or tune thresholds without explicit approval.


## Creator-aware strict-chain outcome correction — 2026-12-27

A code-path audit found that `analysis/strict-chain-curve-replay.py` compared external wallets only with the mutable per-TradeEvent creator field. The five-session `dynamic-walkforward.yml` already downloaded each session's `launches.jsonl` and used it for corrected feature snapshots, but did not pass it into the strict-chain outcome replay. As a result, launch-creator trades could be misclassified as external entry triggers when the TradeEvent creator role changed.

This means the existing S1–S5 strict-chain outcomes, and derived dynamic walk-forward / feature-family statistics that consume those outcomes, are provisional until rebuilt. The feature snapshots themselves used schema v2 and excluded both the declared launch creator and per-TradeEvent creator; the contamination is in entry/outcome construction.

Correction prepared in branch `research/session6-feature-family-preregistration`:
- strict-chain replay now accepts `--launches`, uses `creator_arg` with legacy `creator` fallback, and never substitutes create payer;
- external buys/sells exclude both creator identities;
- when a launch file is supplied, a mint with unknown declared creator is fail-closed as having no external-flow trigger;
- replay summary reports launch-creator identity coverage;
- the S1–S5 walk-forward and frozen-holdout workflows now pass their launch files;
- regression tests cover creator-field mutation and unknown launch-creator identity;
- feature-family evaluator adds a final-session-only holdout mode so Session 6 outcomes cannot be pooled with development outcomes.

The old [feature-family report](ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md) is marked provisional. Do not rely on its prior creator-family association or outcome counts until the corrected S1–S5 replay is complete.

The preregistered [Session 6 confirmation protocol](SESSION6_FEATURE_FAMILY_CONFIRMATION_PROTOCOL_2026-12-27.md) is in place, but Session 6 remains sealed. Next: validate and merge the correction, let the existing S1–S5 workflow rebuild from archived artifacts only, inspect the new coverage and outcomes, and only then decide whether the frozen Session 6 test can proceed. No new collection, RPC backfill, Session 6 access, wallet signing or live trading occurred.


## Creator-aware S1–S5 replay completed; short-hold horizon correction underway — 2026-12-27

PR #31 merged the declared-launch-creator correction. Validation passed all 232 tests. The existing S1–S5 dynamic walk-forward then completed successfully in GitHub Actions run `52165342426`, using only the five archived session artifacts (no Helius/RPC calls).

At 100 bps slippage, the corrected unbounded TP/SL replay had 100% declared launch-creator identity coverage across 1,318 candidate rows:
- 889 no-entry abstentions;
- 429 entry attempts;
- 121 resolved outcomes (16 TP, 105 SL);
- 308 entered-unresolved outcomes;
- resolved-only mean -6.20%, median -5.29%.

The five-family prior-only analysis on its scored sessions (S2–S5) found the creator family association positive across all four sessions (weighted within-session rho 0.270; permutation p 0.0035; BH q 0.0175). Its AUC on the only session with both outcome classes was 0.522, near chance. Other four families did not survive multiple-testing correction. The dynamic walk-forward produced zero paper candidates at every tested slippage level.

These are corrected creator-identity results, but the replay had no hard time exit. That left 308/429 entry attempts unresolved and did not match the intended short-hold sniper. They are not sufficient to select coins. The median-split creator score is not promoted as a gate; it does not provide a reliable winner classifier.

A new 60-second short-hold replay mode is being added for the feature-family analysis:
- TP/SL remain active before the deadline;
- at the first observed later-slot mark at or after entry + 60 seconds, exit as TIME, prioritizing the hard deadline over TP/SL at that mark;
- if no valid deadline mark and fee schedule exist, retain unresolved;
- use the existing archived S1–S5 artifacts, creator-aware identity mapping, event fee schedule and 100 bps slippage.

The Session 6 protocol has been updated to this 60-second horizon. Session 6 remains sealed until the new S1–S5 short-hold replay and family audit pass and are reviewed. No new collection or historical backfill is authorized.


## S1–S5 hard-hold coverage audit — 2026-12-28

The 60-second replay completed successfully in workflow run `52235176495`, and the new exact-chain coverage audit was included in its artifact. The replay did not produce any TIME exits. The coverage audit explains why; unresolved entries are not evidence of a flat or zero return.

| Session | Actual entries with entry line | TP | SL | Unresolved actual entries | Unresolved with same-mint raw event at/after deadline |
|---|---:|---:|---:|---:|---:|
| S1 | 109 | 1 | 9 | 99 | 0 |
| S2 | 72 | 0 | 10 | 62 | 0 |
| S3 | 121 | 0 | 26 | 95 | 0 |
| S4 | 73 | 0 | 22 | 51 | 41 |
| S5 | 54 | 15 | 38 | 1 | 0 |
| Total | 429 | 16 | 105 | 308 | 41 |

All 308 unresolved actual entries lack a valid 60-second deadline mark in the entry's exact linear reserve component. In S4, 41 of the 51 unresolved entries do have later same-mint raw events, but those events are disconnected from the entry component; they cannot be substituted as exits. The remaining S4 entries and all unresolved S1–S3/S5 entries have no same-mint raw event at the deadline in the retained tape.

This means the 60-second feature-family report is unchanged from the TP/SL-only replay: it still scores 110 resolved outcomes (15 positive, 95 non-positive), with 308 entered-unresolved outcomes; no TIME outcomes were available. The creator feature association remains a weak continuous-return diagnostic (rho 0.270, adjusted q 0.0175), but winner AUC is 0.522 and is not a usable entry classifier. No feature family is promoted as an ENTER rule.

The 60-second replay is therefore not a valid short-hold outcome confirmation on S1–S5. Do not use disconnected events, stale marks, or last-seen prices to fill these gaps. Run 13's already-approved 30-minute archive is being evaluated separately using complete non-Mayhem cohorts with at least 60 seconds and 5 minutes of follow-up. Session 6 remains sealed until that development work is reviewed.


## Run 13 early-entry and 1.7x target-reachability results — 2026-12-28

The already-collected Run 13 archive (30-minute Parsed Streams session; no new RPC calls) was replayed in validation run `52236429722`. The run passed the repository test suite and uploaded the replay artifact.

### Short-hold replay using the frozen +8% / -5% exit model

Eligible non-Mayhem launch cohorts were formed using collection end time minus the hold horizon and a 10-second tail buffer:
- 60-second cohort: 423 launches; 314 passed the all-candidate first-2s observation universe. There were 162 no-entry abstentions and 152 actual entries. All 152 actual entries resolved: 27 TP, 122 SL, 3 TIME. Mean net return -4.28%; median -5.60%.
- 5-minute cohort: 346 launches; 255 passed the all-candidate first-2s observation universe. There were 135 no-entry abstentions and 120 actual entries. All 120 actual entries resolved: 19 TP, 100 SL, 1 TIME. Mean net return -5.05%; median -5.59%.
- The frozen early-flow filter produced 21 entries at 60 seconds (4 TP / 17 SL; mean -4.36%) and 14 entries at 5 minutes (1 TP / 13 SL; mean -6.34%).

The replay uses event protocol/creator fees, 100 bps adverse slippage on each side, $1 stake at $58/SOL, and a fixed 65,000-lamport network-fee assumption per side. It is a constant-product reserve approximation, not an SDK quote or actual execution. These outcomes are negative; the frozen early-flow screen did not improve them.

### Matched entry-time experiment

The first-five-minute exact-chain audit covered 281 launches with full 10-minute observation, 20,292 eligible trade rows, 205 mints with trade rows, 188 single linear chains and 17 fragmented/ambiguous mints. The same 72 mints had resolved outcomes at all four snapshots:
- 500ms: 7 TP / 64 SL / 1 TIME; mean -7.44%.
- 1,000ms: 7 TP / 64 SL / 1 TIME; mean -10.68%.
- 1,500ms: 9 TP / 62 SL / 1 TIME; mean -7.11%.
- 2,000ms: 5 TP / 66 SL / 1 TIME; mean -8.22%.

The 1,500ms result was least negative, not profitable. These outcomes do not justify choosing a snapshot or promoting any feature threshold as an entry rule.

### Direct 1.7x net-target reachability

A separate diagnostic used the 281-launch complete-10-minute cohort, 6-minute event windows, 187 single exact linear chains and 18 fragmented/ambiguous mints. Entry is the first external buy after each fixed snapshot and at least two slots of wait, strictly before 10 seconds. The target is net sell proceeds of at least 1.70x stake after event protocol/creator fees, transaction fees and 100 bps adverse slippage on each side.

| Snapshot | Entries | Confirmed 1.7x within 60s | 60s non-touch with valid deadline mark | 60s unknown | Confirmed 1.7x within 5m | 5m non-touch with valid deadline mark | 5m unknown |
|---|---:|---:|---:|---:|---:|---:|---:|
| 500ms | 95 | 4 | 65 | 26 | 6 | 22 | 67 |
| 1,000ms | 85 | 4 | 61 | 20 | 6 | 22 | 57 |
| 1,500ms | 75 | 2 | 56 | 17 | 4 | 19 | 52 |
| 2,000ms | 74 | 2 | 56 | 16 | 4 | 19 | 51 |

The 73 mints with entries at all four snapshots produced the same confirmed-touch counts shown for each snapshot. A confirmed target touch is positive evidence; a non-touch is counted only when the entry's exact component has a valid mark at/after the full deadline. Unknown cases are not counted as failures. The large unknown fraction means this single collection cannot estimate the true 1.7x hit rate reliably. Earlier snapshots had more confirmed target touches, but the counts are small and do not establish a profitable selection rule.

### Decision

No entry rule is validated. The existing +8% / -5% model loses on Run 13; the 1.7x target was confirmed only on a small number of entries, with substantial incomplete-chain uncertainty; and no tested early feature survived multiple-test correction. Do not promote the 1.5-second snapshot or any other threshold. Session 6 remains sealed and must not be used for further tuning.


## Run 13 1.7x target-versus-stop ordering — 2026-12-28

The follow-up stop-order audit completed successfully in workflow run `52237426114`. It records the first valid net 1.70x target mark and the first valid net 0.95x mark (-5% stop) on the same exact linear reserve component.

| Snapshot | Horizon | Confirmed 1.7x touches | Target before -5% stop | Stop before target |
|---|---:|---:|---:|---:|
| 500ms | 60s | 4 | 1 | 3 |
| 1,000ms | 60s | 4 | 1 | 3 |
| 1,500ms | 60s | 2 | 0 | 2 |
| 2,000ms | 60s | 2 | 0 | 2 |
| 500ms | 5m | 6 | 1 | 5 |
| 1,000ms | 5m | 6 | 1 | 5 |
| 1,500ms | 5m | 4 | 0 | 4 |
| 2,000ms | 5m | 4 | 0 | 4 |

Among the 73 mints with an entry at all four snapshots, only one mint (`44PsPxs3...`) had a confirmed 1.70x target mark before a -5% stop, and only with the 500ms/1,000ms entry (same observed entry transaction). Its net multiple reached approximately 1.719x. All other confirmed 1.70x touches occurred after the -5% stop would already have fired. At 1,500ms and 2,000ms, none of the confirmed target touches preceded the stop.

This distinction is decisive: a coin that reaches 1.70x only after first crossing the risk stop is not a valid target-first entry under that risk limit. The one target-first case is a single historical outlier, not a selection rule. Do not infer a wallet/flow threshold from it. Session 6 remains sealed.
