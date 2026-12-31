# Pumpfun-Sniper

## Canonical integrated strategy

The complete deterministic, selective, rule-based strategy specification combines prior repository findings with current causal market, wallet, creator, security, execution, portfolio and dynamic-exit research: [Integrated rule-based scalping strategy v1](research/INTEGRATED_RULE_BASED_SCALPING_STRATEGY_V1_2026-12-29.md). It is a research specification, not a validated profitable or live-approved strategy.

The executable research facade is [analysis/integrated_rule_strategy.py](analysis/integrated_rule_strategy.py). It wires the existing market, wallet, regime, security, execution-cost, utility and portfolio evidence modules into one deterministic entry/exit decision path. Its new tests are in [tests/test_integrated_rule_strategy.py](tests/test_integrated_rule_strategy.py), and the wiring/evidence contract is documented in [the implementation note](research/INTEGRATED_RULE_STRATEGY_IMPLEMENTATION_2026-12-29.md). Research-only: independent estimator approval is still empty, so the facade cannot authorize entries. The JSONL batch runner is [analysis/integrated_rule_strategy_batch.py](analysis/integrated_rule_strategy_batch.py) and produces per-mint decision traces plus action/abstention summaries.

Latest completed experiment: [Latest collector full evidence and portfolio replay run 52994596557](research/LATEST_COLLECTOR_FULL_EVIDENCE_REPLAY_RUN_52994596557_2026-12-31.md) — 71,445 decisions audited, zero integrated-policy entry authorizations, 144 execution scenarios, and the 0.1 SOL wallet replay lost 0.023371 SOL. Full evidence and stress analysis are documented.

Previous experiment: [Predictive wallet-funded replay run 52986242186](research/PREDICTIVE_WALLET_PORTFOLIO_REPLAY_RUN_52986242186_2026-12-31.md) — the frozen strict-pressure baseline lost 0.011273 SOL; none of the five predictive thresholds was validated.

Earlier completed experiment: [Run 52527353823 breadth/concentration audit](research/BREADTH_CONCENTRATION_AUDIT_RUN_52527353823_2026-12-29.md) — the pressure-only cohort remained an exploratory lead, while adding a simple breadth/low-concentration filter materially reduced coverage and performed worse.

## Integrated policy evidence integrity — 2026-12-31

The integrated policy now rejects stale or lookahead supplemental evidence and exit quotes unless their chain slot exactly matches the decision slot. The correction and archive-readiness indexing are covered by 57 passing integrated strategy, evidence-gate, readiness-audit and live-security-builder tests: [causal slot-binding correction](research/INTEGRATED_STRATEGY_CAUSAL_SLOT_BINDING_2026-12-31.md). This is an evidence-integrity fix, not a profitability claim. The archive readiness audit's prior-fee lookup is now indexed by chain slot instead of rescanning the full transaction history for every decision; the 54-test suite passed. Details: [readiness audit performance correction](research/INTEGRATED_ARCHIVE_READINESS_PERFORMANCE_2026-12-31.md). Market-window v2 also rejects ambiguous same-slot volume and marks live stream completeness unknown until a slot-watermark audit: [causal market metrics v2](research/CAUSAL_MARKET_WINDOW_METRICS_V2_2026-12-31.md).

## Consolidated research evidence

The cross-project experiment register documents findings from `entry-and-exit`, `scalping-bot`, `pumpfun-paper-trader`, the current research history, and the no-repeat experiment matrix: [Cross-project experiment evidence register](research/CROSS_PROJECT_EXPERIMENT_EVIDENCE_REGISTER_2026-12-29.md).


## Current research status — 2026-12-27

Five chronological collection sessions are archived. Two sessions (Dec 25 and Dec 26) have longer full-lifecycle tapes and have now been replayed with the committed matched dynamic-exit evaluator. **No profitable or production-ready strategy has been validated.** Research remains offline/paper-replay only; no wallet signing or live trades.

### Five-session walk-forward

The five-session walk-forward (run [51948355510](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51948355510), artifact [17912755706](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51948355510/artifacts/17912755706)) processed 26,212 feature snapshots. The adaptive policy abstained on all snapshots across fixed/event fee modes and 50/100/200/300 bps adverse slippage per side. On 1,308 feature-bearing labels, event-fee replay at 100 bps resolved 120 (16 TP, 104 SL) and left 1,188 unresolved. The resolved-only mean was -6.17%; 90.8% unresolved prevents interpreting it as whole-cohort expectancy.

### Reproducible dynamic-exit replay

The committed [dynamic-exit evaluator](analysis/dynamic-exit-replay.py) was run on both full-lifecycle sessions at 50/100/200/300 bps with event-specific protocol + creator fees:
- Session 4: [workflow run 51952482486](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482486), artifact 17912679945. There were 73 chain-mapped entry candidates, but 46 had no post-entry chain states and only 24 had a later-slot successor.
- Session 5: [workflow run 51952482460](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51952482460), artifact 17913319900. All 54 matched entries had at least three post-entry states.
- At 100 bps, fixed +8% / -5% resolved 15/73 in session 4 (mean -5.56%) and 52/54 in session 5 (mean -2.65%).
- Pure trailing and flow-exhaustion exits resolved 0/73 in session 4. In session 5 they each resolved 27/54 with positive resolved-only means (+7.06% and +14.01%), but half the cohort remained unresolved. These are not proven edges.
- The integrated dynamic rule resolved 7/73 in session 4 (mean -6.75%) and 50/54 in session 5 (mean -4.33%). It did not show stable improvement over the fixed baseline. A nominal -8% stop can gap to a much larger realized loss.

Full entry coverage, per-policy results, slippage sensitivity, limitations and next experiments: [reproducible session 4/5 replay report](research/REPRODUCIBLE_DYNAMIC_EXIT_REPLAY_SESSIONS_4_5_2026-12-26.md). The original notebook prototype is preserved in [the preliminary report](research/PRELIMINARY_DYNAMIC_EXIT_REPLAY_2026-12-26.md). Project status and ordered next tasks: [project status and next steps](research/PROJECT_STATUS_AND_NEXT_STEPS_2026-12-26.md).

### Next research priorities

1. Reconcile remaining per-mint differences between the original notebook and committed evaluator; keep reproducible outputs as the source of truth.
2. Add portfolio capital budgets, maximum concurrent positions, correlated exposure and drawdown controls; the slot-bucket mark-to-market and unresolved-position audit is now implemented as a diagnostic, but stale marks prevent treating it as executable account equity.
3. Continue point-in-time wallet and creator intelligence; see the [creator-state timeline](research/CREATOR_STATE_TIMELINE_RUN12_2026-12-26.md), [wallet relationship graph](research/WALLET_RELATIONSHIP_GRAPH_RUN12_2026-12-26.md), and [targeted wallet funding-network backfill](research/TARGETED_WALLET_FUNDING_NETWORK_RUN12_2026-12-26.md). Replicate funding and fee-payer patterns on independent sessions, then prove incremental lift over market/flow baselines.
4. Freeze a candidate rule family before using the sixth session as untouched confirmation.

Do not tune thresholds to force trades, convert unresolved paths into wins/losses, or promote resolved-only means. Dynamic rules and participant intelligence are both core workstreams.



A data-collection and replay-research project for studying Pump.fun launches and their first 10 seconds. This repository is research-only: it does not connect a wallet or submit trades.

### Corrected creator-sell exit test — 2026-12-27

The earlier creator-sell threshold audit used the reserve state before the entry TradeEvent to price its hypothetical buy; the actual replay enters against the post-entry state. That mismatch invalidates the previously reported return advantage. The corrected post-state comparison finds no profitable creator-sell exit edge: 0.5%/1% thresholds slightly reduce combined session PnL (-$0.00149), while 2% is neutral. No earlier exit releases a slot in the capacity-constrained session, and no additional candidates are admitted. The earlier positive return claim is withdrawn. See [corrected replay](research/CORRECTED_CREATOR_SELL_PORTFOLIO_REPLAY_2026-12-27.md) and [audit implementation](analysis/corrected_creator_sell_portfolio_audit.py). Session 6 remains untouched.

### Creator identity correction — 2026-12-27

The first-10-second feature builder now separates immutable declared launch creator from the mutable creator value observed on each TradeEvent. On the five archived sessions, this removed 274 buys and 660 sells by launch creators from the old external-flow classification across 368 mints. All 1,312 feature-bearing mints had declared-creator coverage in the rebuilt data.

The corrected five-session walk-forward [run 52108988435](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988435), artifact [17975379096](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988435/artifacts/17975379096), still produced zero paper candidates across fixed/event fee modes and 50/100/200/300 bps per-side slippage. The correction improved identity attribution, not profitability. Full results: [creator identity correction walk-forward report](research/CREATOR_IDENTITY_CORRECTION_FIVE_SESSION_WALKFORWARD_2026-12-27.md).

Latest pre-entry feature-family results: [ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md](research/ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md).

### Matched entry-timing replay — 2026-12-27

The five-session matched entry-timing replay [run 52112480420](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52112480420) completed successfully (artifact [17977114643](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52112480420/artifacts/17977114643)). It compared first/second/third eligible external buys and four-/six-slot delayed first-buy triggers on the same 1,318 candidate rows, with identical $1 sizing, event fees, 100 bps per-side slippage, 65,000-lamport network fees and fixed +8%/-5% exits.

No timing variant showed a stable improvement: the baseline resolved 121 entries (16 TP / 105 SL) and left 309 entered-unresolved; second-buy resolved 97 (11/86), third-buy 88 (7/81), wait-4 121 (14/107), and wait-6 115 (11/104). All 25 session/variant resolved-only means were negative. The wait-4 and wait-6 variants often selected the exact same event as baseline (85.5% and 75.7% of common entries). These are not whole-cohort expectancy results, and per-mint portfolio capacity was not simulated. Receipt timestamps do not establish exact intra-slot execution order. No variant is promoted; Session 6 remains untouched.

Full analysis and limitations: [matched entry-timing results](research/MATCHED_ENTRY_TIMING_RESULTS_2026-12-27.md). Current project status: [PROJECT_STATUS_2026-12-27.md](research/PROJECT_STATUS_2026-12-27.md).

### Parsed-stream timing and metadata coverage audit — 2026-12-27

An offline audit of the five original session artifacts found 24,422 TradeEvent rows and 23,282 unique signatures. All rows have slot and instruction indices, but **transaction_index is null on every TradeEvent** and **block_time is null on every retained raw transaction**. Raw transaction records contain actual transaction fees and fee payer, but join to only 7,761 / 23,282 TradeEvent signatures (33.33%); compute-unit usage and pre/post SOL balances are absent. The fixed 65,000-lamport network-fee assumption in the replay is therefore a proxy, not a historical per-trade fee measurement.

The reserve-state reconstruction does provide exact ordering within linear connected components: 16,534 exact reserve edges, including 7,926 same-slot cross-signature edges, with zero receipt-time inversions on linked edges. Disconnected/isolated events remain unordered. The archived workflow now includes a reproducible [parsed-stream metadata coverage audit](analysis/parsed_stream_metadata_coverage_audit.py) and the full [coverage report](research/PARSED_STREAM_TIMING_AND_METADATA_COVERAGE_2026-12-27.md).

PR [#16](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/16) updates future compact TradeEvents to carry transaction-level fee lamports and fee payer, with optional compute units, block time and transaction index when supplied by the stream. These transaction-level values repeat across multiple TradeEvents in one signature; fee accounting must deduplicate by signature. This does not backfill historical archives.
PR [#19](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/19) also runs the metadata coverage audit automatically after every new Parsed Streams collection and includes the JSON report in that collection's artifact. This is local analysis only; it adds no RPC/Helius requests. No new collection has been started.

A reserve-chain-ordered timing replay is integrated in [PR #18](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/18). Its five-session run [52124509443](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52124509443) completed successfully (artifact [17981852394](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52124509443/artifacts/17981852394)). The chain-ordered baseline resolved 117 entries (16 TP / 101 SL), left 262 entered-unresolved and abstained on 51 unorderable candidates. Second/third-buy and wait-4/wait-6 variants also remained negative across all five sessions. The chain-order correction mostly abstained on candidates outside linear reserve components; it did not create a profitable entry signal. Full analysis: [chain-ordered entry-timing results](research/CHAIN_ORDERED_ENTRY_TIMING_RESULTS_2026-12-27.md).

Current project status and ordered next steps: [PROJECT_STATUS_2026-12-27.md](research/PROJECT_STATUS_2026-12-27.md).

## Collector modes

The GitHub Actions workflow has two modes:

- **parsed (default):** Helius Parsed Streams sends full transaction notifications directly over WebSocket. This removes the old per-signature HTTP fetch queue that fell behind by more than 2,000 transactions in 15 seconds.
- **standard:** the earlier `logsSubscribe` + `getTransaction` collector, retained for comparison and fallback. Its bounded queue can fall behind during high-volume periods.

Both modes subscribe to Pump.fun (`6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`) and PumpSwap (`pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA`).

### Parsed mode data

Parsed mode connects to `wss://beta.helius-rpc.com`. The collection profile subscribes to Pump.fun create/create_v2 and buy/sell instruction variants, with CPI matching enabled and failed transactions excluded. PumpSwap is not subscribed in this profile. This is narrower than the historical broad collector: it narrows the subscribed event set, but it will not capture PumpSwap migration/pool activity or unrelated Pump.fun instructions. Instruction names are based on Helius's current Pump.fun program catalog and should be reviewed when the IDL changes.

Each notification is stored in `raw_transactions.jsonl` with:
- Full transaction account keys, slot, fee payer, fee and status/error.
- Top-level and inner instructions, decoded names/arguments/accounts where Helius has an IDL, and raw instruction fallback data otherwise.
- Native SOL transfers and SPL token transfers.
- The original Parsed Streams notification, matched instruction indexes, classification labels and local receipt timestamp.

After collection, the workflow runs a signature-based RPC recovery pass when reconnects were recorded. It overlaps the last delivered slot by 100 slots (to cover mid-slot disconnects), queries both program addresses through the current confirmed slot, fetches missing transaction payloads, and writes them separately to `recovered_transactions.jsonl` with a `recovery_status.json` coverage report. The separate file is intentional: recovered RPC transactions have chain `blockTime` (second resolution), while live Parsed Streams notifications use local receipt time. They must not be silently mixed into the provisional 10-second windows until launch and trade timestamps are normalized to a common chain-time basis. Recovery is best-effort and can still report unavailable transactions or RPC errors; inspect its status file.


The stream currently supports **confirmed** commitment only. Its subscription filter requests both failed transactions and CPI instructions. Its documented notification schema returns `blockTime: null` and does not include RPC pre/post token-balance arrays. Therefore, local receipt time is not chain execution time. The current 10-second analysis builder uses receipt time as a provisional observation window; it must not be interpreted as an exact chain-time replay. Slot and instruction data are retained for later ordering and enrichment. This is an important limitation for a strategy whose entry and exit must both occur within the first 10 seconds.

Helius's December 2026 Gatekeeper update says Parsed Streams remains on `wss://beta.helius-rpc.com` even though standard RPC and LaserStream use `mainnet.helius-rpc.com`. Helius's changelog lists Parsed Streams as generally available on all plans and metered at 1 credit per delivered event. Check your Helius dashboard usage before long sessions.

### Standard mode data

Standard mode preserves the full Helius `getTransaction` result, including logs, outer/inner instructions, loaded account keys, pre/post SOL and token balances, fees, compute units, errors, slot and blockTime. It uses processed `logsSubscribe` notifications and confirmed `getTransaction` calls, prioritizes create transactions and caps its queue at 5,000. Overflow is counted and recorded. It also subscribes to detected mint, bonding-curve and associated bonding-curve accounts after the create transaction is decoded.

## Collection window

The configured duration is the **launch-cohort admission window**, not a hard process kill time.

For a 30-minute run:
1. Launches first observed during the 30 minutes are admitted to the session cohort.
2. At the deadline, the cohort closes; later-observed launches are marked ineligible.
3. The collector continues receiving program transactions for a 10-second completion tail.
4. The stream closes and output files are flushed before the GitHub artifact is uploaded.

In Parsed mode, eligibility is based on when the confirmed launch notification reaches this collector, not the original execution time. Confirmation latency can move a launch across the cohort deadline. The 10-second tail is also measured in local wall-clock time and cannot guarantee that every transaction executed during the final 10 seconds has already reached confirmed commitment.

## Run a collection

1. Add a repository secret named `HELIUS_API_KEY` under **Settings → Secrets and variables → Actions**.
2. Open **Actions → Collect Pump.fun data → Run workflow**.
3. Set `duration_minutes` (default 30; allowed range 1–180).
4. Leave `collector_mode` as **parsed** for the recommended run. Choose **standard** only to compare against the old RPC-fetch path.
6. Download the `pumpfun-raw-...` artifact after the workflow completes.


## Output files

| File | Contents |
|---|---|
| `events.jsonl` | Collector lifecycle, subscription acknowledgements, disconnect/reconnect events, parsed transaction summaries and errors |
| `raw_transactions.jsonl` | Full Parsed Streams notifications or full Standard RPC transaction payloads retained by the storage policy |
| `trade_events.jsonl` | Compact decoded Pump.fun TradeEvents for every admitted launch's first 10 seconds, including launches rejected by the detailed-raw retention filter |
| `launches.jsonl` | Detected Pump.fun create/create_v2 transactions, extracted mint and bonding-curve accounts, eligibility and slot |
| `collector_status.json` | Session duration, notification counts, launch counts, failures, reconnects and final status |
| `recovered_transactions.jsonl` | RPC transactions recovered after a Parsed Streams reconnect gap (when applicable) |
| `recovery_status.json` | Recovery range, fetched/unavailable counts and whether the scan completed cleanly |
| `account_updates.jsonl` | Standard mode only: account snapshots and updates for tracked launch accounts |

## Build provisional 10-second windows

After extracting an artifact:

```bash
node analysis/build-coin-windows.mjs data/<session-directory>
```

This writes `coin_windows_10s.jsonl`. It currently matches transactions whose account keys contain the launch mint, bonding curve or associated bonding-curve account and uses local notification receipt timestamps. Parsed mode has no blockTime in the stream payload, so treat these as provisional observation windows, not exact chain-time windows. Do not derive final sub-second entry/exit thresholds from them until chain-time and transaction-index enrichment is added.

For Standard mode, decode account snapshots before building windows:

```bash
node analysis/decode-account-updates.mjs data/<session-directory>
node analysis/build-coin-windows.mjs data/<session-directory>
```

Optional Parsed Events enrichment for a collected session:

```bash
HELIUS_API_KEY=your_key node analysis/enrich-parsed-events.mjs data/<session-directory>
```

That script batches signatures for supplemental decoded transaction data. Keep it optional and check current Helius credit costs before running it.

## Coverage and interpretation limits

- The stream is program-filtered to Pump.fun and PumpSwap. It is not a complete Solana firehose.
- Transactions unrelated to those programs are not collected, even if they move the same token.
- Parsed mode retains transaction-level token/native transfers, but the current schema does not provide pre/post account balance arrays or blockTime.
- Parsed mode does not currently open per-mint account subscriptions, track every buyer token account, creator wallet, pool/vault, or arbitrary SPL account.
- Reconnects create possible gaps. The collector records close codes, connection lifetimes, last delivered slots and notification timestamps; it detects stalled delivery and forces a reconnect. Reconnect backoff resets only after a stable connection. Automatic recovery is disabled in the Parsed profile; reconnect gaps must be recovered later with a separate recovery job.
- A local WebSocket receipt timestamp is not a chain execution timestamp. Same-slot transaction ordering also needs a transaction index before it can be treated as exact.
- Pump.fun bonding-curve and PumpSwap pool activity are different venues; preserve venue identity when reconstructing price and reserves.
- Never treat a missing notification or failed transaction as a successful trade.

The Parsed run intentionally collects a narrower event set focused on Pump.fun launch and curve-trade activity. Keep the filter version and coverage limitations with each artifact; do not compare its launch counts directly with the older broad Pump.fun + PumpSwap sessions. The intended research loop is: collect launches → reconstruct their early activity → analyze wallet concentration and liquidity/flow → form entry/exit hypotheses → replay with fees, impact, latency, failures and sellability → test on later unseen sessions.


## Initial first-10-second research setup

The first baseline is deliberately a short-horizon screen, not a profitability claim. It uses only each launch's first 10-second window and evaluates an entry signal at 2 seconds.

Configuration: `strategy/initial-10s-v1.json`

Initial entry screen:
- Ignore the launch/create transaction so the creator's initial activity does not count as independent demand.
- Require at least 3 successful non-create buy transactions within the first 2,000 ms.
- Require at least 3 distinct token recipients with a matching native outflow.
- Allow no more than 1 successful non-create sell transaction with a matching mint transfer in that same period.
- Exclude failed transactions from executed buy/sell counts.

The initial replay of 1,373 launches produced 127 candidates (9.25%) under the reproducible profiler. This is a candidate-selection baseline only. Native outflow is not yet verified swap cost, receipt timestamps are not chain execution timestamps, and price-based take-profit/stop-loss rules remain disabled until swap price reconstruction is validated. The provisional paper-replay time exit is 9,500 ms after the launch notification.

The replay workflow runs `analysis/initial-strategy-profile.mjs` and includes `initial_strategy_profile.json` in its artifact. Use the same profiler on later collection runs to compare candidate rates and signal distributions without changing the first-10-second horizon.


## First-500ms wallet-cluster research

The replay workflow also runs:

```bash
node analysis/wallet-cluster-analysis.mjs <session-directory>
```

This writes `wallet_cluster_analysis.json`. It:
- Restricts the analysis to normal-mode launches with reconstructed trade profiles; Mayhem is excluded.
- Identifies distinct non-creator wallets buying during the first 500ms, excluding the create transaction.
- Finds wallet pairs that co-occur as early buyers across at least three launches and groups tightly recurring pairs into multi-wallet cliques.
- Measures pair and cluster spot-price paths after a wallet quorum appears, through the 10-second window.
- Reports creator buy/sell activity after the create transaction and creator-wallet/early-buyer crossovers within the normal-mode cohort.

Interpretation cautions:
- Repeated co-occurrence is not proof of common ownership or control.
- Current 10-second windows do not establish pre-launch funding ancestry.
- Pair observations overlap when several pairs appear in the same launch; they are not independent samples.
- Returns are spot-path proxies, not $1 swap fills or realized P&L. Receipt time is not chain execution time, and latency, fees, failed sells, token taxes and actual swap impact are not fully modeled.
- Do not use a wallet pair as an entry signal until it has been evaluated on later unseen collection sessions.


### Mayhem exclusion and compact TradeEvent retention

Parsed mode is configured to collect **normal-mode launches only**. The collector reads the decoded Pump.fun `TradeEvent` `mayhem_mode` flag and applies a fail-closed policy:

- `mayhem_mode=true`: mark the mint as excluded and skip its current and subsequent compact TradeEvents and detailed transaction payloads.
- `mayhem_mode=false`: mark the mint as normal mode and retain eligible first-10-second TradeEvents.
- Missing or undecodable flag: skip the event and do not retain detailed transactions for that mint until a decoded false flag confirms normal mode.

Launch metadata is still written to `launches.jsonl` so coverage and excluded-launch counts can be audited. Full create-transaction payloads are not retained. The collector records Mayhem exclusions and unknown-flag skips in `events.jsonl` and `collector_status.json`.

The compact tape preserves the mint, signature, slot, local receipt time, instruction indexes, trader and creator, buy/sell direction, SOL/token amounts, virtual/real reserves and fee fields for confirmed normal-mode events. It is merged by `analysis/replay-audit.mjs` into `coin_windows_10s.jsonl`, deduplicating events already present in retained raw transactions.

Parsed Streams remains confirmed-only; the workflow does not pretend that setting a generic commitment variable makes it a processed or pre-confirmation feed. For lower-latency research, evaluate a separate preconfirmation/preprocessed feed and account for its different coverage, data format and billing before enabling it.


## Frozen first-10-second holdout workflow

A separate holdout workflow has been added so the existing research thresholds are not silently tuned on new data.

1. Run .github/workflows/collect-frozen-holdout.yml manually. The default duration is 15 minutes and collection ends by duration plus the 10-second completion tail. It uses confirmed Pump.fun-only Parsed Streams, excludes Mayhem launches and unknown-mode events, disables automatic RPC recovery, and retains the 10-second completion tail.
2. Record the collection run ID and exact raw artifact name.
3. Run .github/workflows/replay-frozen-holdout.yml with the baseline Dec 21 replay artifact run ID/name and the new holdout collection run ID/name. This stage downloads artifacts only; it makes no Helius calls.
4. Inspect the fixed-dollar curve replay artifact. The Strict Early Impulse v0.3 screen, atomic-batch context and broad external-buy diagnostic remain frozen. Do not tune thresholds after seeing the holdout.

The frozen rules, execution assumptions and decision criteria are in research/FROZEN_FIRST_10S_HOLDOUT_PROTOCOL_2026-12-22.md. The active dynamic entry/exit research hypotheses are in research/DYNAMIC_BOT_RULES_RESEARCH_SPEC_2026-12-26.md. The workflow does not submit trades, connect a wallet or sign transactions.


## Participant intelligence research

Wallet intelligence, creator/deployer intelligence and time-aware participant relationship analysis are core project objectives, not just auxiliary trading signals. The research programme covers longitudinal wallet behaviour and performance, creator launch histories and associated-wallet activity, direct funding/transfer evidence, cohort behaviour, launch quality and out-of-sample intelligence lift. See `research/DYNAMIC_BOT_RULES_RESEARCH_SPEC_2026-12-26.md` for the full mandate and `research/PARTICIPANT_INTELLIGENCE_COVERAGE_AUDIT_RUN12_2026-12-26.md` for the latest collection's measured field coverage and blockers.


## Participant intelligence (wallets, creators and relationships)

The current research programme profiles recurring wallets and declared creators across archived sessions, while keeping create transaction payers, declared creator arguments and time-varying TradeEvent creator values separate. See:
- [Creator identity semantics and collector correction](research/CREATOR_IDENTITY_SEMANTICS_AND_COLLECTOR_CORRECTION_2026-12-26.md)
- [Five-session wallet and creator participant profiles](research/FIVE_SESSION_WALLET_AND_CREATOR_PARTICIPANT_PROFILES_2026-12-26.md)
- Reproducible profile builder: [analysis/build-participant-profiles.py](analysis/build-participant-profiles.py)

The profile builder exports retrospective descriptive tables and a receipt-time-as-of wallet feature table. Its warnings about receipt-time ordering, missing transaction indices, selective raw-transaction coverage and non-PnL gross amounts are part of the research contract.


### Dynamic rule validation

- [Five-session dynamic rule walk-forward and fee sensitivity](research/FIVE_SESSION_DYNAMIC_RULE_WALKFORWARD_AND_FEE_SENSITIVITY_2026-12-26.md) — 26,212 causal snapshots, five chronological sessions, event-specific fee replay, and the next full-lifecycle dynamic exit experiments.


## Dynamic exit research

See [dynamic take-profit and stop-loss research specification](research/DYNAMIC_TAKE_PROFIT_STOP_LOSS_RESEARCH_SPEC_2026-12-26.md) for the planned state-dependent exit framework and matched replay tests.


- [Preliminary dynamic exit replay](research/PRELIMINARY_DYNAMIC_EXIT_REPLAY_2026-12-26.md).


- [Targeted wallet funding-network backfill](research/TARGETED_WALLET_FUNDING_NETWORK_RUN12_2026-12-26.md) — direct pretrade SOL flows, fee-payer participants and ARu4's multi-counterparty transfer network.
- [Prior-session wallet sell-behaviour experiment](research/PRIOR_SESSION_WALLET_SELL_BEHAVIOUR_2026-12-26.md) — tests whether historical early distribution behaviour adds risk context beyond current early net SOL flow.
- [Reproducible dynamic exit replay, sessions 4 and 5](research/REPRODUCIBLE_DYNAMIC_EXIT_REPLAY_SESSIONS_4_5_2026-12-26.md) — matched fixed/dynamic exits, depth-constrained sizing and unresolved portfolio exposure diagnostics.

- [Four-session historical wallet intelligence test](research/FOUR_SESSION_WALLET_INTELLIGENCE_2026-12-26.md) — four prior sessions profiled chronologically and tested against the December 26 tape; descriptive risk context only.
- Reproducible analysis: [analysis/four-session-wallet-intelligence.py](analysis/four-session-wallet-intelligence.py).

- [Selective entry and abstention audit](research/SELECTIVE_ENTRY_AND_ABSTENTION_AUDIT_2026-12-26.md) — tests the current five binary checks against sessions 4–5 and documents why passing a filter is not an automatic buy.
- Reproducible analysis: [analysis/selection-abstention-audit.py](analysis/selection-abstention-audit.py).


### Creator-flow incremental-value audit

- [Session-5 creator-flow incremental audit](research/SESSION5_CREATOR_FLOW_INCREMENTAL_AUDIT_2026-12-26.md) — observed first-10-second creator net flow has a raw Spearman association of +0.444 with later reserve-mark return in 86 mints, but only +0.078 after controlling for ranked early external net SOL flow. This does not establish an incremental creator edge or justify a buy/sell rule.
- Reproducible audit: [analysis/creator_flow_incremental_audit.py](analysis/creator_flow_incremental_audit.py); tests: [tests/test_creator_flow_incremental_audit.py](tests/test_creator_flow_incremental_audit.py).


### Matched executable intelligence-layer comparison

- [Matched intelligence vs exact-chain outcomes](research/MATCHED_INTELLIGENCE_EXECUTABLE_AUDIT_2026-12-26.md) compares market/curve, external-flow, wallet-recurrence and creator-flow features using the strictly pre-entry 2-second snapshot and the existing five-session exact-chain replay cohort.
- 1,308 matched launches: 879 no-entry abstentions, 429 entry attempts, 120 resolved and 309 unresolved after entry. No-entry abstentions are not open positions. Of the 309 entered-but-unresolved paths, 283 have zero later continuous reserve states; 26 have later states but no TP/SL trigger.
- Resolved-only pooled correlations are unstable and selection-biased. Wallet recurrence falls from rho +0.210 to partial rho +0.049 after controlling for basic external flow; creator net sell falls from -0.267 to -0.128. No feature or rule is promoted.
- Reproduction: `analysis/matched_intelligence_executable_audit.py`; tests: `tests/test_matched_intelligence_executable_audit.py`.


### Adaptive trailing stop-loss experiment

- [Adaptive trailing stop-loss results](research/ADAPTIVE_TRAILING_STOP_LOSS_EXPERIMENT_2026-12-26.md) compares two monotonic, peak-relative stop variants using executable net liquidation, recent volatility, position-specific sell impact and external flow deterioration.
- At 100 bps adverse slippage per side, adaptive v2 resolved 55/127 pooled session-4/5 entries (72 unresolved) with -7.32% resolved mean; fixed +8/-5 resolved 67/127 (60 unresolved) with -3.30%. Worst adaptive-v2 resolved exit was -52.58%.
- Legacy pure trailing showed +7.06% resolved mean but resolved only 27/127 pooled entries; session-4 had zero trailing exits and unresolved session-5 trailing positions had a -30.27% median last mark. This is not a demonstrated edge.
- No trailing rule is approved. The next task is position-size-aware successor-state gap risk and portfolio loss-budget analysis.


### Exit-gap and position-risk audit

- [Exit-gap and position-risk findings](research/EXIT_GAP_AND_POSITION_RISK_AUDIT_2026-12-26.md) separates trigger-state losses from trigger-to-successor fill gaps and evaluates dollar loss across stake sizes and entry depth caps.
- In session 5, one adaptive-v2 stop was first observable at about -52.56% net; its successor fill was -52.58%. The -8% hard boundary had already been breached before the trigger could be acted on.
- Reducing stake scales dollar loss but does not remove the percentage collapse; entry depth caps do not guarantee future exit liquidity.
- Next: size from conservative loss-at-next-state tail risk and portfolio exposure, not just entry-time sell impact. No trailing rule is promoted.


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


### Thirteenth session-4 position recovered

- `7y4wYK3n...` recovered 32 unique TradeEvents (33 Helius credits), expanding from zero to 37 continuous post-entry states. Adaptive trailing v2 exited at +9.34% net after a +17.95% peak; trigger +12.41%, boundary +13.49%, trigger-to-fill gap -3.07 pp.
- Concurrent-risk replay: 14 resolved, 3 unresolved/open, 56 abstentions; mean resolved -19.86%; 11 hard-loss exits and 3 trailing exits (two profitable, one losing).
- Cumulative session-risk replay: 14 resolved, 3 unresolved/open, 56 abstentions; mean resolved -13.80%; all 14 hard-loss exits; realized net PnL about -$0.42 and about $0.45 unresolved stake unpriced.
- Three open positions still reserve the three slots. Next target `61CF7MHU...`. [Recovery run 51979634081](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979634081). No live trading.


### Dynamic-stop execution-latency experiment

- [Latency sensitivity report](research/DYNAMIC_STOP_EXECUTION_LATENCY_SENSITIVITY_2026-12-26.md) compares 0–3 additional eligible reserve-chain successor states after a stop trigger on recovered session 4 and archived session 5.
- Session 4 paired resolved trades improved on average with later fills (+0.71 to +4.20 pp); session 5 paired trades worsened (-2.39 to -4.67 pp). No universal wait rule is supported.
- Longer delays can keep slots occupied and increase abstentions. Lower aggregate dollar loss at higher delays is not evidence of improved expectancy because fewer entries were taken.
- Keep next eligible successor as the baseline until actual submission/confirmation latency is measured. Successor counts are stress tests, not wall-clock estimates. No live trading; sixth session untouched.


### Fourteenth session-4 position recovered

- `61CF7MHU...` recovered 4 unique TradeEvents (17 Helius credits), extending its path from zero to 6 continuous post-entry states. It exited via hard-loss cap at -9.84% under concurrent-risk sizing and -18.44% under cumulative session-risk sizing.
- Concurrent-risk replay: 15 resolved, 3 unresolved/open, 55 abstentions; mean resolved -19.19%; 12 hard-loss and 3 adaptive-trailing exits.
- Cumulative session-risk replay: 15 resolved, 3 unresolved/open, 55 abstentions; mean resolved -14.11%; all hard-loss; realized net PnL about -$0.44 and about $0.44 unresolved stake unpriced.
- Remaining open positions: `HavEyyvK...`, `AU35oSA...`, `3fnzcEs3...`. Next target `HavEyyvK...`. [Run 51980329089](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980329089). No live trading.


### Fifteenth session-4 position recovered

- `HavEyyvK...` recovered 52 unique TradeEvents (15 Helius credits), extending from zero to 54 continuous post-entry states. It exited via hard-loss cap at -15.71% under concurrent-risk sizing and -20.75% under cumulative session-risk sizing.
- Concurrent-risk replay: 16 resolved, 3 unresolved/open, 54 abstentions; mean resolved -18.97%; 13 hard-loss and 3 adaptive-trailing exits.
- Cumulative session-risk replay: 16 resolved, 3 unresolved/open, 54 abstentions; mean resolved -14.52%; all hard-loss; realized net PnL about -$0.45 and about $0.44 unresolved stake unpriced.
- Remaining open positions: `AU35oSA...`, `3fnzcEs3...`, `EdgeViyr...`. Next target `AU35oSA...`. [Run 51980810253](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980810253). No live trading.


### Sixteenth session-4 position recovered

- `AU35oSA...` recovered 49 unique TradeEvents (14 Helius credits), extending from zero to 86 continuous post-entry states. It exited via hard-loss cap at -13.88% under concurrent-risk sizing and -17.87% under cumulative session-risk sizing.
- Concurrent-risk replay: 17 resolved, 3 unresolved/open, 53 abstentions; mean resolved -18.67%; 14 hard-loss and 3 adaptive-trailing exits.
- Cumulative session-risk replay: 17 resolved, 3 unresolved/open, 53 abstentions; mean resolved -14.72%; all hard-loss; realized net PnL about -$0.46 and about $0.44 unresolved stake unpriced.
- Remaining open positions: `3fnzcEs3...`, `EdgeViyr...`, `6jp9eHta...`. Next target `3fnzcEs3...`. [Run 51981123648](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981123648). No live trading.


### Seventeenth session-4 position recovered

- `3fnzcEs3...` recovered 39 unique TradeEvents (40 Helius credits), extending from zero to 54 continuous post-entry states. It exited via hard-loss cap at -15.99% under concurrent-risk sizing and -28.06% under cumulative session-risk sizing.
- Concurrent-risk replay: 18 resolved, 3 unresolved/open, 52 abstentions; mean resolved -18.52%; 15 hard-loss and 3 adaptive-trailing exits.
- Cumulative session-risk replay: 18 resolved, 3 unresolved/open, 52 abstentions; mean resolved -15.46%; all hard-loss; realized net PnL about -$0.47 and about $0.43 unresolved stake unpriced.
- Remaining open positions: `EdgeViyr...`, `6jp9eHta...`, `8vp9eH...`. Next target `EdgeViyr...`. [Run 51981447285](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981447285). No live trading.


### Eighteenth session-4 position recovered

- `EdgeViyr...` recovered 4 unique TradeEvents (13 Helius credits), extending from zero to 8 continuous post-entry states. It exited via hard-loss cap at -8.56% under concurrent-risk sizing and -22.11% under cumulative session-risk sizing.
- Concurrent-risk replay: 19 resolved, 3 unresolved/open, 51 abstentions; mean resolved -18.00%; 16 hard-loss and 3 adaptive-trailing exits.
- Cumulative session-risk replay: 19 resolved, 3 unresolved/open, 51 abstentions; mean resolved -15.81%; all hard-loss; realized net PnL about -$0.48 and about $0.43 unresolved stake unpriced.
- Remaining open positions: `6jp9eHta...`, `8vp6XgR...`, `6Fd5qru...`. Next target `6jp9eHta...`. [Run 51981802192](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981802192). No live trading.


### Adaptive combined dynamic stop v3

- New candidate `adaptive_combined_v3` adds a monotonic initial protective stop from entry, tightened by observed volatility, exit-impact deterioration and external sell pressure; after +4% net peak it uses the adaptive trailing boundary. The -8% hard-loss floor remains a backstop, not a guaranteed fill.
- Matched replay report: [Combined dynamic stop vs adaptive trailing v2](research/COMBINED_DYNAMIC_STOP_VS_ADAPTIVE_TRAILING_2026-12-26.md).
- On session 4/5, v3 reduced mean losses and worst resolved losses versus trailing-only v2, but still had negative mean expectancy. Incremental improvement over the existing combined rule was small (+0.12 to +0.38 pp paired mean; only 1–2 trades changed positively), so freeze v3 rather than tune it on the same sessions.
- Validation [run 51982140011](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51982140011) passed. No live trading; session 6 remains untouched.


### Twenty-first merged session-4 recovery

- Merged the v3-priority backfill, v2 backfill batch and D6f pilot: original 6,220 rows retained; 2,572 unique recovered events after deduplication; 2,431 duplicate rows merged.
- Recovered `8J3CMZS...` (30 new events, 71 states) and `p2kjBb7...` (20 new events, 48 states). Adaptive combined v3 exits: -9.86% / -10.76% (hard loss) and -6.25% / -7.15% (flow invalidation) under concurrent/cumulative sizing respectively.
- Current v3 concurrent-risk replay: 28 resolved, 3 unresolved, 42 abstentions; mean -9.04%, worst -54.07%, net PnL about -$0.84.
- Cumulative session-risk replay: 29 resolved, 3 unresolved, 41 abstentions; mean -8.30%, worst -17.53%, net PnL about -$0.51. Unresolved exposure remains; no positive edge proven.
- Remaining concurrent-risk unresolved positions: `DZwJpvj...`, `AvxNBD...`, `BWMcP6...`. [Run 51983880962](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51983880962). No live trading.


### Matched session-5 adaptive-v3 latency replication

- [Full session-5 replication report](research/SESSION5_ADAPTIVE_V3_EXIT_LATENCY_REPLICATION_2026-12-26.md) and [workflow run 51989819147](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51989819147).
- Session 5 used the same adaptive-combined-v3 policy as session 4: mean resolved net return remained negative at all 0–3 successor-state delays (-10.46%, -10.87%, -6.82%, -8.96%); realized paper PnL ranged from -$0.499 to -$0.330.
- Session-4 delay-2/3 positive means were outlier-driven (median remained negative) and did not replicate. Longer delays also increased capacity abstentions.
- Decision: no adaptive-v3 promotion and no fixed delay rule. Session 6 remains untouched; no live trading.


### Matched-entry adaptive-v3 exit audit

- [Session-5 adaptive-v3 latency replication](research/SESSION5_ADAPTIVE_V3_EXIT_LATENCY_REPLICATION_2026-12-26.md): same v3 policy reproduced on session 5 at 0–3 successor-state delays; all mean resolved returns and realized PnL remained negative.
- [Matched v3 versus fixed exit difference audit](research/MATCHED_V3_VS_FIXED_EXIT_DIFFERENCE_AUDIT_2026-12-26.md): on identical delay-0 entries, v3 was worse on 45/53 paired resolved session-5 trades (mean -5.44 pp versus fixed); the session-4 marginal gain did not replicate.
- No v3 promotion and no fixed successor-delay rule. Session 6 remains untouched; paper research only.


### Cross-session adaptive v3 stop diagnostics

- [Cross-session per-state stop diagnostic report](research/CROSS_SESSION_ADAPTIVE_V3_STOP_DIAGNOSTICS_2026-12-26.md).
- On latest recovered sessions 4–5, 50/55 hard-cap exits occurred with zero rolling-volatility estimate and only 1–2 post-entry observations; 48/55 remained at the -8% protective floor.
- Across 11 protective-stop exits, median trigger-to-fill change was -0.85 pp and worst was -16.73 pp. Stops are thresholds, not guaranteed fills.
- Integer-rounded impact estimates had only two distinct ratios across 298 states, limiting depth sensitivity.
- v3 remains unapproved; no threshold tuning on sessions 4–5. Session 6 remains untouched.


### Precise reserve-impact correction (adaptive v4)

- [Precise-depth v4 report](research/PRECISE_DEPTH_IMPACT_V4_COMPARISON_2026-12-26.md).
- Six session-5 states were falsely classified as 2x depth deterioration by integer-rounded impact; precise ratios were only 0.703–0.719, meaning impact had improved.
- Added `adaptive_combined_v4_precise_depth` while preserving v3 unchanged. On session 5, v4 removed the false tightening but did not change any realized exit PnL or aggregate result.
- V4 is a measurement correction under research, not an approved strategy. Session 4 recovered-path comparison remains next; session 6 untouched.


### Final recovered session-4 v3/v4 comparison

- Workflow [51993901922](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901922) replayed the final twenty-second recovery artifact with identical v3/v4 entries and risk assumptions.
- Session 4: 73 attempts, 32 resolved, 3 unresolved, 38 capacity abstentions; v3 and v4 outcomes were identical (mean -8.56%, median -9.11%, worst -17.53%).
- Fixed +8/-5 mean was -8.81%; paired v3 vs fixed was only +0.26 pp mean / +0.03 pp median across 32 resolved entries, with a worse P10. No proven edge.
- Updated [precise-depth v4 report](research/PRECISE_DEPTH_IMPACT_V4_COMPARISON_2026-12-26.md) and [cross-session stop diagnostics](research/CROSS_SESSION_ADAPTIVE_V3_STOP_DIAGNOSTICS_2026-12-26.md). Session 6 remains untouched.


### Pre-entry volatility and early-flow context audit

- [Full sessions 4–5 report](research/PRE_ENTRY_VOLATILITY_AND_FLOW_CONTEXT_AUDIT_2026-12-26.md).
- Early two-second price volatility was not useful in this sample (pooled rho -0.064; opposite signs by session); do not use it to tighten initial stops.
- Early net-buy-depth had a modest adverse association in both sessions (pooled rho -0.228). Keep it as a candidate continuous risk modifier only; no hard veto or approved threshold.
- Reproducible workflow [51994464745](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51994464745). Session 6 remains untouched.


### Prior-only early net-buy-depth threshold test

- A session-4 historical 67th-percentile threshold flagged 48/53 session-5 entries with features; 47 resolved (4 wins, 43 losses). Five passed (3 wins, 2 losses; mean +1.73%), while one feature-missing resolved loss must remain abstained.
- This is a highly selective, tiny candidate group and the session-5 distribution shifted sharply. 80th/90th percentile cutoffs did not yield positive pass groups.
- Keep the 67th-percentile rule as a hypothesis only; no tuning on sessions 4–5. Full data and limitations in [the pre-entry context report](research/PRE_ENTRY_VOLATILITY_AND_FLOW_CONTEXT_AUDIT_2026-12-26.md).


### Portfolio-level early net-buy-depth gate replay

- [Full portfolio replay report](research/PRIOR_ONLY_NET_BUY_DEPTH_GATE_PORTFOLIO_REPLAY_2026-12-26.md).
- The expanding 67th-percentile / 30-prior-launch gate was applied before portfolio capacity, so later passing entries could use freed slots.
- Session 4 did not validate the edge: v3 mean -11.00%, worst -54.54%, worse than fixed on 10/14 paired resolved trades.
- Session 5 retained only six entries; v3 resolved four (3 wins/1 loss) and left two unresolved. Resolved mean +6.86% is too small/incomplete to promote.
- Gate remains frozen and unapproved; session 6 remains untouched.


### Creator inventory and sell-pressure audit

- [Full creator intelligence report](research/CREATOR_INVENTORY_AND_SELL_PRESSURE_AUDIT_2026-12-26.md).
- Across gated sessions 4–5, seven resolved entries had a confirmed creator sell at/through the v3 trigger; six lost and one won. Creator represented 57%–100% of sell SOL in the trigger slot.
- One session-4 creator sold 310.23M tokens for 12.67 SOL after buying them for 12.20 SOL at launch; this accounted for 99.4% of trigger-slot sell flow and caused an approximately 50.1% reserve-price drop.
- Creator inventory size alone was not predictive in this small sample. Keep creator flow separate from external-wallet flow; test creator sell-aware exits and prior-launch creator history. No hard veto approved.


### Creator prior-sell history intelligence

- [Full point-in-time creator history report](research/CREATOR_PRIOR_SELL_HISTORY_AUDIT_2026-12-26.md).
- Session 5 cross-session test: creators who had sold at least one prior launch sold the current launch in 26/33 cases (78.8%); repeat creators with no prior sells did so in only 2/356 (0.56%). First-time creators sold in 62/139 (44.6%).
- Treat this as a continuous creator-risk prior, not a hard veto or direct PnL signal. Combine it with current creator sells and remaining inventory; session 6 remains untouched.


### Creator history on ungated entries

- The [creator prior-sell report](research/CREATOR_PRIOR_SELL_HISTORY_AUDIT_2026-12-26.md) now includes all ungated entry attempts.
- Session 5: 12 entries from prior-seller creators all had a current creator sell; v3 resolved 1 win / 11 losses (mean -12.42%). First-time creator entries resolved 6 wins / 35 losses plus one unresolved (mean -9.89%).
- The prior-seller group also underperformed the fixed baseline (2 wins / 10 losses, mean -6.90%). Treat prior creator selling as a continuous risk prior, not a hard veto; both groups remain negative.


**Qualification:** creator prior-sell history strongly predicts repeat creator selling in the observed captures, but session-5 entry-return differences versus first-time creators were not statistically clear (v3 one-sided Mann–Whitney p=0.232; fixed p=0.147). This is a sell-propensity feature, not yet a proven PnL edge.


### Creator risk-score and pre-entry selling audit

- [Full sessions 4–5 audit](research/CREATOR_RISK_SCORE_AND_PRE_ENTRY_SELLING_AUDIT_2026-12-26.md). Joined the existing ungated creator-history and sell-pressure artifacts across 127 entry attempts; no new collection was run and session 6 remains untouched.
- An equal-weight, Beta-smoothed creator score had weak/non-replicating rank association with resolved v3 returns (session 4 rho -0.035, n=32; session 5 rho +0.137, n=53). Current pre-entry sell-share and remaining-inventory proxy correlations reversed sign between sessions.
- Pre-entry creator selling was not a stable veto: session 5's pre-sell cohort was less negative than its no-pre-sell cohort, while session 4 showed almost no separation. Both cohorts remained negative.
- Decision: no creator score, veto or sizing rule is promoted. Next test is a creator-sell-aware executable exit on matched entries, measuring later-slot proceeds, trigger-to-fill gap, winners sacrificed and losses avoided.


### Creator-sell-aware executable exit replay

- [Full matched sessions 4–5 report](research/CREATOR_SELL_AWARE_EXECUTABLE_EXIT_AUDIT_2026-12-26.md). The rule triggers on the first confirmed launch-creator sell after entry and fills at the next fee-complete later-slot reserve state; v3 is retained if it exited first. Capacity abstentions remain abstentions.
- Triggered 5/35 actual session-4 positions and 12/54 session-5 positions. Creator selling often dominated the trigger-slot sell flow, but the hybrid changed no win counts, unresolved counts, abstentions or worst loss.
- Mean resolved return improved only +0.29 pp in session 4 and +0.05 pp in session 5; aggregate per-position paper PnL difference was about +$0.018. No edge or rule promotion.
- Next: full portfolio replay with capacity reallocation and compare depth-normalized creator-sell size, acceleration and confirmation rules. Session 6 remains untouched.


### Creator-sell size-threshold audit — superseded

- The original exploratory position-level comparison and script are retained for audit history: [superseded report](research/CREATOR_SELL_SIZE_THRESHOLD_AUDIT_2026-12-26.md) and [script](analysis/creator_sell_threshold_audit.py).
- **Do not use its reported +1.92 pp pooled improvement or its 0.5%/1%/2% thresholds.** The original hypothetical entry quote used pre-state reserves, inconsistent with the actual replay's post-entry execution state.
- The corrected chronological portfolio replay found no improvement: 0.5%/1% thresholds reduced combined realized PnL by about $0.00149; 2% was neutral. No losses were avoided, one small part of a winner was sacrificed, and no capacity was released to admit another entry.
- Decision: no creator-sell threshold or automatic creator exit is approved. See [corrected portfolio replay](research/CORRECTED_CREATOR_SELL_PORTFOLIO_REPLAY_2026-12-27.md). Session 6 remains untouched.


### Entry-time market / participant context alignment

- [Full session-4/5 audit](research/ENTRY_TIME_CONTEXT_ALIGNMENT_AUDIT_2026-12-27.md), [reproducible script](analysis/entry_context_incremental_audit.py), and [unit tests](tests/test_entry_context_incremental_audit.py).
- Strictly pre-entry snapshots joined to 125/127 attempts; 83 resolved, 4 unresolved and 38 capacity-abstained. The resolved feature-joined cohort was 8W/75L with mean v3 return -9.70%.
- Effective buyers / unique buyer rate / same-slot breadth had weak positive session-stratified rank associations, but none of 17 features survived multiple-testing correction. Net buy depth and wallet recurrence were not useful standalone associations in this sample.
- No entry threshold, veto, composite score, or sizing rule is promoted. Session 6 remains untouched.


### Prior-wallet behaviour at actual entry vs exact-chain outcomes

- [Full audit](research/PRIOR_WALLET_EXACT_ENTRY_OUTCOME_AUDIT_2026-12-27.md), [analysis script](analysis/prior_wallet_exact_entry_audit.py), and [unit tests](tests/test_prior_wallet_exact_entry_audit.py).
- The prior-session sell-fraction signal that looked adverse against later spot marks did not replicate against actual session-5 v3 exact-chain exits (rho -0.016 among 26 covered resolved entries).
- Known-profile wallet share of pre-entry buy SOL had a weak positive association (rho +0.244, n=53), but this is exploratory, not wallet skill or a promoted rule. No entry/exit/sizing logic changes.

### Five-session pre-entry context audit against strict-chain outcomes

- [Full five-session report](research/FIVE_SESSION_PRE_ENTRY_CONTEXT_STRICT_CHAIN_AUDIT_2026-12-27.md), [analysis script](analysis/five_session_entry_context_audit.py), and [unit tests](tests/test_five_session_entry_context_audit.py).
- Joined the latest strictly pre-entry causal snapshot to the all-event strict-chain replay across sessions 1–5: 1,318 replay candidates comprised 888 no-entry cases, 309 entered-but-no-continuous-exit cases, and 121 resolved entries; 120 resolved entries had a prior feature snapshot (16W/104L).
- Buy acceleration had the largest pooled within-session association (rho +0.534; permutation p=0.016), but it reversed sign between sessions 1–2 and 3–5 and failed BH correction (q=0.272). None of the 17 tested features survived multiple-testing correction.
- No feature threshold, veto, composite score, entry, exit, sizing or trailing rule is promoted. The resolved sample is heavily selected; unresolved positions remain unresolved. Session 6 remains untouched.

### Session-4 reserve-chain recovery and fixed-fee sizing audit

- [Full report](research/SESSION4_CHAIN_RECOVERY_AND_FIXED_FEE_FLOOR_AUDIT_2026-12-27.md).
- Thirty-fourth recovery archive: [workflow run 52019208374](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52019208374). 5,552 unique historical TradeEvents recovered; all 73 matched session-4 entries now have continuous later-slot, fee-complete reserve chains. No session-6 data was read.
- With continuity closed, cumulative session-risk replay resolves 73/73 but returns 3 wins / 70 losses, mean -32.45%, and realized net PnL -$0.9469 on the illustrative $1 risk budget. The concurrent-risk replay remains a separate view (47 resolved, 23 capacity abstentions, 3 no-exit-trigger unresolved).
- Added optional dynamic --max-fixed-fee-share-pct sizing floor. On session 4, 10% floor: 49 resolved / 24 fee-floor abstentions, PnL -$0.719; 5%: 29 resolved / 44 abstentions, PnL -$0.505; 2% rejects all entries as infeasible. These are still losing results; no threshold is promoted.
- [Session-4 sensitivity run 52020006861](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52020006861) and [session-5 cross-session check 52020387047](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52020387047). Session 5 also remains negative: 10% floor 37 resolved / 16 abstained, PnL -$0.364; 5% floor 25 resolved / 28 abstained, PnL -$0.205; one unresolved in both. Session 5 is not a pristine holdout. The floor defaults off, preserving existing replay behavior.


### Session-4 exit and fixed-network-fee attribution — 2026-12-27

A follow-up audit separates the fixed 130,000-lamport round-trip network fee from the adaptive-v3 net-return denominator. In the 73-entry cumulative session-risk replay, 63 exits were labelled hard-loss-cap; mean net exit return was -32.45%, but adding back only the fixed network fee gives -4.42% mean (still negative, and still includes modeled curve/protocol fees and slippage). The fixed-fee share averaged 28.03% of stake (median 6.69%, p90 36.36%, maximum 870.79%). Mean trigger-to-fill gap was +0.087 percentage points (median +0.049 pp, p90 +3.82 pp). Archived session 5 shows the same cost distortion but a smaller mean fixed-fee share (8.07%; median 6.15%); its mean return after adding back only fixed network fees remains negative at -2.32%, with one unresolved trade excluded from return statistics. This confirms that dust-sized entries materially distort stop accounting; it does not validate a profitable exit rule. A new shadow trigger-basis check found that 56/63 session-4 and 31/35 session-5 hard-loss-cap triggers had not crossed -8% after adding back only the fixed network fee by the original trigger; session-5 had seven such triggers at or above zero on that basis. This shows the cap is fee-denominator-sensitive, not that those positions would never later have fallen further. v4 precise-depth made no numerical or timing changes versus v3 in either archived session. Trigger context also shows that only 2/63 session-4 hard-cap exits had at least two external sells in the last-five-event window, versus 6/6 protective-stop exits; this is descriptive and flow identity can be imperfect. See [session-4 exit and fee attribution audit](research/SESSION4_DYNAMIC_EXIT_FEE_ATTRIBUTION_AUDIT_2026-12-27.md) and [reproducible audit script](analysis/fixed_network_fee_attribution_audit.py). The new audit has unit tests and is included in validation.


### Adaptive v5 fee-independent risk replay — 2026-12-27

- [Full session-4/session-5 report](research/ADAPTIVE_V5_FEE_INDEPENDENT_EXIT_REPLAY_2026-12-27.md).
- Added research-only `adaptive_combined_v5_fee_independent`: adaptive boundaries, volatility, peak/trailing and return-sign decisions use economic net return plus only the fixed round-trip network-fee share. Realized PnL still includes all fees and modeled slippage. V5 uses precise reserve-impact ratios; v3/v4 remain unchanged comparison policies.
- Replayed the same 73 recovered session-4 entries and 54 archived session-5 entries under the same cumulative session-risk and fee-floor assumptions. V5 did not establish a robust edge: resolved coverage fell because positions remained open and blocked later entries; session 5's 10% and 5% fee-floor aggregate PnL and drawdown were worse than v3, and v5 produced materially worse tail outcomes in several comparisons.
- No v5 rule or fee floor is promoted. Session 6 remains untouched and live signing remains disabled.
- Validation run [52068674031](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674031) passed 167 tests. Replays: [session 4](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674050), [session 5](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52068674026).


### Adaptive v5 matched trigger/fill/occupancy audit — 2026-12-27

- [Full report](research/ADAPTIVE_V5_MATCHED_TRIGGER_FILL_OCCUPANCY_AUDIT_2026-12-27.md).
- Added `analysis/adaptive_v5_occupancy_audit.py` and tests. The audit matches v3/v5 on the same entry candidates, reconstructs trigger and next-successor quotes from exact reserve chains, and reproduces the conservative three-slot occupancy rule.
- Session 4: v5 resolved 35, left 3 unresolved, and blocked 35 later candidates; median resolved holding duration was 14 slots vs 5 for v3. Session 5: v5 resolved 44, left 3 unresolved, and blocked 7; median duration 5 vs 3 slots. V5's median trigger-to-fill gap was -0.0008 pp in session 4 and -1.2611 pp in session 5. Session 5 had a -48.40 pp worst v5 trigger-to-fill gap.
- Reconstructed trigger and fill quotes matched replay results to floating-point rounding. This confirms the audit is following the same reserve path; it does not prove strategy edge.
- Finding: v5's main operational weakness is longer position occupancy and the resulting loss of later entry capacity, with an additional severe successor-fill tail in session 5. No rule is promoted.
- Audits: [session 4 run 52069541373](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541373), [session 5 run 52069541352](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541352). Validation [52069541338](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52069541338): 171 tests passed. Session 6 remains untouched; live signing/trading remain disabled.


### Independent v3/v5 shadow and changed-exit attribution — 2026-12-27

- [Independent per-entry shadow report](research/ADAPTIVE_V5_INDEPENDENT_PER_ENTRY_SHADOW_2026-12-27.md) and [changed-exit attribution report](research/ADAPTIVE_V5_CHANGED_EXIT_ATTRIBUTION_2026-12-27.md).
- Added `analysis/adaptive_exit_independent_shadow.py`: all 73 session-4 and 54 session-5 candidates are replayed independently with the same 5,747,126-lamport initial risk slice under both policies. This removes portfolio slot blocking and cumulative loss recycling; it is a shadow experiment, not a deployable portfolio simulation.
- Session 4: v3 66 resolved/7 unresolved; v5 64/9. Mean net return -9.18% v3 vs -8.44% v5, but v5 median and p10 were worse. Of 64 jointly resolved pairs, 52 identical, 5 v5 better, 7 worse.
- Session 5: both policies 50 resolved/4 unresolved. Mean net return -5.28% v3 vs -5.53% v5; median slightly worse under v5; 10th percentile and worst outcome identical. Of 50 jointly resolved pairs, 32 identical, 7 v5 better, 11 worse.
- Changed-exit attribution: 14 of 73 session-4 candidates and 18 of 54 session-5 candidates changed status/return. The 2.262% fixed-fee share shifts v5's economic hard-loss threshold from -8% to -10.262% and trailing activation from +4% risk-mark peak to +1.738% economic peak at this equal shadow stake. This explains the mechanical trade-off; it does not establish predictive advantage.
- No v5 rule is promoted. Audit workflows [session 4](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070312978) and [session 5](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070312947); validation [52070313036](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070313036) passed 174 tests. Session 6 remains untouched; live signing/trading remain disabled.


- Additional flow-window check: among changed resolved exits, the rolling condition (non-positive external net flow plus at least two sells) became active at the v5 trigger in 9/12 session-4 and 12/18 session-5 pairs. Its association with immediate successor-fill gaps reversed between sessions, so it is not a reliable standalone execution predictor. Full diagnostic is in the changed-exit attribution report.
- Fixed v5 output diagnostics so trigger and final protective/trailing boundaries are exposed on the v5 trade record, and the protective-boundary breach flag uses the fee-independent risk mark. This does not change exit decisions or replay PnL; regression tests now assert the diagnostic fields.
- Latest validation [52070902591](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070902591) passed 174 tests. Session 4/5 replay audits [52070902533](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070902533) and [52070902500](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070902500) succeeded.


### Creator identity and external-flow attribution — 2026-12-27

- [Full audit report](research/ADAPTIVE_V5_CREATOR_IDENTITY_FLOW_ATTRIBUTION_AUDIT_2026-12-27.md).
- Anchored launch creator to the creator field on the earliest create TradeEvent. Trigger-time filtering uses only creator identities known by that trigger; no future component events are used.
- Session 4 row-level / launch-plus-prefix-filter / launch-creator-only flow flags: v3 38 / 37 / 33; v5 45 / 44 / 40. Session 5: v3 17 / 14 / 14; v5 28 / 21 / 21. All trigger windows mapped to raw rows.
- Session 5 has 26 mints with exactly one creator-field transition; in all 26, the initial creator field matches the create-event launch creator. The original launch creator appears as user on 127 events where the current creator field differs, including 121 sells across 24 mints and 19 wallets (147.5261 SOL).
- **Signer verification complete: 121/121 mismatch sells identify the launch creator as both fee payer and explicit signer.** 20 came from the raw archive; 101 were recovered by targeted RPC.
- One transition has a directly observed Pump instruction, MigrateBondingCurveCreator, between the old and new creator-field events. The decoded event shows old_creator is the launch creator and, in this sample, new_creator equals the sharing_config account and the subsequent TradeEvent creator field. The launch creator signed the transaction. This confirms one concrete migration mechanism and that the post-migration creator field can be a fee-sharing config address, not the original creator wallet; it does not prove all 26 transitions use it.
- The first history scan had 50/52 address queries at the 1,000-signature limit, one rate-limited query and 11 transaction lookup errors. A paginated retry is underway; absence of an instruction in the other intervals is not yet conclusive.
- This corrects flow attribution, not trading edge. Keep launch creator and current creator field distinct; do not infer common beneficial ownership from metadata or funding alone. No strategy rule promoted.
- Validation [52077571627](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52077571627) passed 188 Python tests plus Node parser tests. Session 4 [52073383714](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52073383714), session 5 signer audit [52075095294](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52075095294).
- Session 6 remains untouched; live signing/trading remain disabled.


### Transaction-fee-aware replay integration — 2026-12-27

PR [#20](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/20) adds a signature-deduplicated causal transaction-fee estimator. PR [#21](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/21) adds explicit entry/exit fee accounting. PR [#22](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/22) integrates that accounting into the dynamic portfolio replay with a separate `--network-fee-mode transaction` option; the default `fixed` mode remains the comparison baseline. Pump protocol/creator fee bps remain separate.

Transaction mode uses exact signature fees or nearest-rank p90 from at least five unique signatures in the latest 32 strictly prior slots. It subtracts entry and exit transaction fees independently and abstains when entry or expected exit fee evidence is insufficient. Existing position-cap and risk-budget controls are retained.

**Do not interpret this as a new profitable result.** The archived S1–S5 compact TradeEvents lack transaction fee fields, and raw transaction fee joins cover only 33.33% of unique TradeEvent signatures. The mode must be evaluated on a future Parsed Streams collection only after the automatic metadata coverage audit confirms adequate signature-level coverage. No collection was started; Session 6 remains sealed.


### Transaction-final reserve states — 2026-12-27

PR [#23](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/23) fixes a replay execution issue: multiple same-mint TradeEvents from one Solana transaction are now treated as one executable reserve state, using the transaction's final state. This applies to entry quotes, stop/target observations, and successor exit fills. The original entry candidate source line is retained separately for auditability.

Validation [52140598323](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52140598323) passed, including the full Python test discovery and Node parser tests. This is a correctness fix, not evidence of improved strategy profitability. No historical replay was reinterpreted or promoted as a result.


## Cross-repository audit and complete trader system — 2026-12-30

The consolidated research audit, repository-history inventory, cross-project experiment findings, deterministic dynamic strategy, hard evidence gates, exit framework and next 30-minute-per-coin paper data protocol are documented in [CROSS_REPO_FORENSIC_AUDIT_AND_DYNAMIC_TRADER_SYSTEM_2026-12-30.md](research/CROSS_REPO_FORENSIC_AUDIT_AND_DYNAMIC_TRADER_SYSTEM_2026-12-30.md). This is a research synthesis, not a profitability claim or live-trading authorization. The existing fail-closed estimator approval boundary remains in force.
