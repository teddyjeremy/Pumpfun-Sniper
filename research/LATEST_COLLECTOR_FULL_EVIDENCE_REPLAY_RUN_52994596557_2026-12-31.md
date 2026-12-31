# Latest collector — full evidence, exit and portfolio replay

**Date:** 2026-12-31  
**Workflow:** [Replay Latest Collector Evidence and Full Portfolio](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52994596557)  
**Source collector run:** `52948191220`  
**Source raw artifact:** `18328107783`  
**Output artifact:** `latest-collector-full-evidence-replay-52994596557` (ID `18342676640`, 111,291,602 bytes)  
**Replay commit:** `420548726cc3eeadf7502f39737c4abdf515e5b0`  
**Status:** all workflow steps completed successfully. Research only; no live trading.

## 1. What was completed

The workflow rebuilt the causal paired dataset from the raw collector archive, then completed all of the following in one run:

1. Paired launch and trade events into exact reserve-chain decision examples.
2. Built strictly-prior-slot wallet and creator history.
3. Built receipt-time microstructure features and causal z-scores.
4. Audited point-in-time evidence readiness for every decision.
5. Mapped the available source evidence without manufacturing missing typed policy inputs.
6. Replayed the selective pressure/flow-exhaustion exit research at one and two recent sells.
7. Built wallet/creator outcome diagnostics.
8. Ran a 144-scenario full execution stress grid.
9. Ran the progressive wallet-funded replay using the 0.1 SOL starting wallet and the 0.015 SOL initial stake.
10. Uploaded the complete 111 MB output bundle.

The workflow's first attempt exposed a missing repository Python path. That was corrected. A subsequent audit exposed an O(decisions × fee-records) prior-fee scan; it was replaced with a reusable chain-slot index and binary-search lookups. The completed run includes the optimized audit.

## 2. Dataset and causal coverage

| Measure | Result |
|---|---:|
| Successful raw trade rows | 97,207 |
| Eligible SOL-quote rows before deduplication | 71,445 |
| Excluded non-SOL quote rows | 25,761 |
| Excluded invalid/nonpositive reserve rows | 1 |
| Paired decision examples | 71,445 |
| Resolved decisions | 70,830 |
| Unresolved decisions | 615 |
| Exact reserve edges | 70,830 |
| Linear reserve-chain components | 615 |
| Isolated components | 26 |
| Ambiguous components | 0 |
| Duplicate conflicts | 0 |
| Launch records | 3,814 |
| Indexed wallets | 7,124 |
| Indexed creator addresses | 491 |

All 71,445 decision examples joined to a current chain state. The wallet history uses strictly lower slots; same-slot activity is excluded because cross-mint order within the slot is not established.

### Causal microstructure availability

| Feature | Decisions with z-score |
|---|---:|
| Net-buy depth | 71,425 |
| Buy acceleration | 71,344 |
| Unique-buyer rate | 71,425 |
| Effective buyers | 64,396 |
| Price impact | 66,904 |
| Sell depth | 71,425 |
| Complete six-feature z-vector | 63,169 |
| Incomplete z-vector | 8,276 |

The z-score baseline uses up to 200 strictly lower-slot samples, with at least 20 required. Receipt timestamps are local confirmed-notification receipt times, not chain execution timestamps.

## 3. Integrated policy evidence readiness

The readiness audit processed all **71,445** decisions successfully. It did not run historical policy decisions or authorize trades.

| Evidence category | Complete / available |
|---|---:|
| Source market diagnostics available | 71,445 |
| Wallet-source diagnostics available | 71,445 |
| Decision-event transaction-fee diagnostics available | 71,445 |
| Prior fee-environment diagnostics available | 71,439 |
| Prior fee environment unknown | 6 |
| Complete market snapshot v1 | **0** |
| Complete wallet snapshot v1 | **0** |
| Security evidence known | **0** |
| Complete causal z-vector | 63,169 |
| Entry-family evidence envelopes | **0** |
| Execution evidence envelopes | **0** |
| Portfolio evidence envelopes | **0** |
| Utility evidence envelopes | **0** |
| Continuation-utility evidence envelopes | **0** |
| Actual policy entry authorizations | **0** |

Important distinction: source market and wallet diagnostics being available does **not** mean the complete versioned market and wallet policy snapshots exist. Reserve-derived features are not USD market cap, USD volume, or a complete market snapshot. Descriptive wallet history is not the versioned wallet-intelligence contract. Observed participant transaction fees are not an executable quote for the strategy's hypothetical transaction.

### Raw security account-state diagnostics

The new live-security builder decoded 71 raw account snapshots covering 66 unique mints:

| Check | Pass | Fail | Unknown / not applicable |
|---|---:|---:|---:|
| Mint authority | 64 | 0 | 7 |
| Freeze authority | 64 | 0 | 7 |
| Metadata authority | 64 | 0 | 7 |
| Token program | 64 | 0 | 7 |
| Token extensions | 64 | 0 | 7 |
| Bonding curve | 57 | 8 | 6 |
| Migration | 61 | 0 | 10 |
| Liquidity | 0 | 0 | 61 not applicable / 10 unknown |
| Sellability | 0 | 0 | 71 |

Snapshot status was 64 captured, 5 partial and 2 unknown. Eight snapshot records failed the bonding-curve reserve check, across five unique mints. Those are verified negative observations in the captured account state, not proof of a rug; the check reason was that the decoded bonding curve had no positive SOL or token reserves.

The point-in-time freshness policy is not configured. Therefore, even checks that passed at capture time remain diagnostic and cannot authorize entry. The readiness audit rejected 674 decision rows where the selected security snapshot was observed after that decision slot; the other 70,771 security joins remained unknown because no approved freshness policy exists. The older raw artifact also predates the `decision_slot` field in the account-snapshot schema, so the source snapshot's own launch-decision slot was missing for all 71 rows. The newer collector now writes that field.

**Security outcome: zero authorizations.** This is fail-closed behavior, not a claim that every observed mint is unsafe.

**Correct result: zero entry authorizations.** The evidence map deliberately leaves unknown market-cap, USD-volume, security, sellability, executable-quote, portfolio and utility evidence unknown. Session 6 was not accessed, and live execution remained disabled.

## 4. Selective pressure and flow-exhaustion exit replay

This is a separate exploratory route from the 10% strict-pressure execution grid below. Its entry threshold is cumulative external net SOL divided by post-event virtual SOL reserves, strictly greater than **2%**, at chain position 1. It exits on the first later complete five-external-event window with non-positive external net SOL flow. No maximum hold is imposed; untriggered positions remain unresolved.

| Metric | Result |
|---|---:|
| Unique mint earliest components with next state | 455 |
| Pressure candidate entries | 223 |
| Dynamic exits resolved | 218 |
| Dynamic exits unresolved | 5 |
| Exit resolution rate | 97.76% |
| First-successor mean / median | +132 / +105 bps |
| First-successor positive rate | 61.43% |
| First-successor worst / CVaR10 | -2,552 / -871 bps |
| Dynamic-exit mean / median | +1,886 / +1,600 bps |
| Dynamic-exit positive rate | 67.43% |
| Dynamic-exit worst / CVaR10 | -2,814 / -2,044 bps |

The two-recent-sells variant produced a dynamic-exit mean of +1,966 bps, median +1,671 bps, positive rate 68.35%, worst -2,814 bps and CVaR10 -2,017 bps, with the same 218 resolved and 5 unresolved in the replay summary.

These high means are not proof of a profitable live strategy. The distributions retain very large downside tails. The replay uses reconstructed reserve quotes, 65,000 lamports per side, no added slippage haircut, no measured latency, and no official SDK quote or signed fill. The 2% threshold was previously inspected on Run13; this is the Run13 cohort, not an untouched independent holdout. Do not promote it or use its same-cohort results as independent validation.

## 5. Full strict-pressure execution stress grid

The execution grid uses the frozen strict-pressure entry rule: earliest eligible component per mint, chain position 1, normalized external net SOL flow strictly greater than **10%** of post-event virtual SOL reserves. The exit is the first later complete five-external-event window with non-positive net SOL and at least two external sells.

There were **17 signal candidates**. All 17 were capacity-accepted in the 144 scenario grid with a three-position cap. The 144 scenarios vary entry delay (0/1/2 events), exit delay (0/1/2 events), failed entry attempts (0/1), failed exit attempts (0/1), and synthetic slippage (0/50/100/200 bps per side).

### Key scenarios

| Scenario | Wins / losses | Mean net return | Median | P10 | CVaR10 | Worst |
|---|---:|---:|---:|---:|---:|---:|
| Immediate, no failures, 0 bps | 8 / 9 | +2.86% | -4.36% | -25.33% | -26.10% | -26.86% |
| 1-event entry + 1-event exit delay, 100 bps/side | 5 / 12 | -8.77% | -2.38% | -35.72% | -39.36% | -43.00% |
| 1-event entry + 1-event exit delay, 200 bps/side | 5 / 12 | -10.62% | -4.36% | -37.03% | -40.60% | -44.17% |
| 2-event entry delay, 1-event exit delay, one failed attempt each side, 200 bps/side | 2 / 15 | -18.22% | -16.59% | -35.90% | -37.05% | -38.20% |

Simple averages across all 144 scenarios (not probability-weighted expectations) were: mean return -9.85%, median -6.43%, P10 -34.90%, and CVaR10 -37.13%.

### Average sensitivity by execution dimension

Each row averages the scenarios with that parameter value across all other settings.

| Dimension | Value | Average mean net return |
|---|---:|---:|
| Entry delay | 0 events | -5.47% |
| Entry delay | 1 event | -10.56% |
| Entry delay | 2 events | -13.51% |
| Exit delay | 0 events | -8.46% |
| Exit delay | 1 event | -10.48% |
| Exit delay | 2 events | -10.60% |
| Failed entry attempts | 0 | -7.53% |
| Failed entry attempts | 1 | -12.16% |
| Failed exit attempts | 0 | -9.10% |
| Failed exit attempts | 1 | -10.59% |
| Slippage per side | 0 bps | -8.23% |
| Slippage per side | 50 bps | -9.16% |
| Slippage per side | 100 bps | -10.08% |
| Slippage per side | 200 bps | -11.91% |

The best case is the unrealistic immediate/no-slippage corner, and even there the median trade is negative with a severe lower tail. Under the one-event entry/exit delay and 100 bps per-side slippage case, the strategy loses on average and has a 5/12 win/loss record. Entry delay, failed attempts and larger slippage all worsen the aggregate results.

## 6. Progressive wallet-funded replay

This replay used the requested starting wallet and scaling policy:

| Parameter | Rule |
|---|---:|
| Starting wallet | 0.100 SOL |
| Initial trade | 0.015 SOL |
| Maximum trade | 0.100 SOL |
| Sizing target | 15% of cost-basis wallet equity, rounded down to 0.001 SOL, never below initial trade, capped at 0.100 SOL |
| Fee reserve | 0.005 SOL |
| Two positions | At or above 0.200 SOL equity |
| Three positions | At or above 0.300 SOL equity |
| Entry / exit delay | 1 event / 1 event |
| Slippage | 100 bps per side |
| Network fee | 65,000 lamports per attempt per side |

| Portfolio result | Value |
|---|---:|
| Candidates | 17 |
| Accepted positions | 16 |
| Closed trades | 16 |
| Unresolved positions | 0 |
| Blocked entries | 1 |
| Wins / losses | 4 / 12 |
| Win/loss ratio | 0.333 |
| Realized net PnL | **-0.023370878 SOL** |
| Ending equity | **0.076629122 SOL** |
| Maximum drawdown at cost basis | 0.027854987 SOL |
| Total entry and exit network fees | 0.002080 SOL |

The one blocked entry was rejected by the one-position concurrency limit while another position remained open. All 16 accepted trades stayed at **0.015 SOL**, and every accepted entry used a concurrency limit of **one**. The wallet never approached 0.200 SOL, so neither larger sizing nor additional concurrency was activated. This is the correct outcome of the explicit growth rules: scaling is earned by equity growth, not assumed.

The wallet lost 23.37% of its starting equity in this replay. The 0.00208 SOL of network fees alone was 2.08% of the starting wallet; protocol/creator fees and synthetic slippage are additional costs in the modeled trade results.

## 7. Execution and data limitations

- Reserve-state execution reconstruction is not a historical signed fill.
- Constant-product reserve quotes are proxies, not historical official SDK quotes.
- Event-count delays are not measured wall-clock or transaction-inclusion latency.
- Synthetic slippage is not measured historical slippage.
- Priority fees are not separately observed; configured network fees are scenario assumptions.
- Failed attempts are deterministic failure-injection scenarios, not measured bot telemetry.
- Same-slot cross-mint order is unknown; deterministic mint order is used for capacity.
- USD market cap, USD volume, point-in-time security, sellability and executable quote evidence remain incomplete.
- No live execution, wallet signing, or historical policy authorization was performed.

## 8. Decision

1. **Do not promote the strict-pressure entry strategy.** The full execution grid is negative under realistic delay/slippage settings, and the wallet-funded replay loses 0.02337 SOL.
2. **Do not promote the 2% selective flow-exhaustion route.** Its same-cohort reconstructed returns are promising in the mean but retain severe tail losses and lack independent validation and measured execution.
3. **Keep the integrated strategy fail-closed.** It correctly produced zero authorizations because the full market, wallet, security, execution, portfolio and utility envelopes are absent.
4. The next data milestone is not more threshold tuning on Run13. It is collecting the missing point-in-time market/security/executable-quote evidence and then evaluating the frozen integrated strategy on a genuinely untouched cohort.

## 9. Artifact contents

The complete artifact contains:
- paired decisions and exact chain states;
- strictly-prior-slot wallet intelligence;
- causal microstructure feature rows and summary;
- integrated readiness rows and summary;
- integrated policy evidence map and summary;
- selective dynamic replay outputs for zero and two recent sells;
- wallet/creator outcome diagnostics;
- the 144-scenario full execution replay;
- the progressive wallet portfolio replay;
- the reproducibility manifest.

Artifact ID: `18341710659`. Retention expires 2027-01-30.


## 7. Progressive wallet result — decision outcome

The 0.1 SOL wallet replay is the controlling portfolio result, not the uninvested signal statistics.

| Measure | Result |
|---|---:|
| Candidates | 17 |
| Positions accepted | 16 |
| Closed trades | 16 |
| Unresolved positions | 0 |
| Entries blocked by concurrency | 1 |
| Wins / losses | 4 / 12 |
| Win/loss ratio | 0.33:1 |
| Starting wallet | 0.100000000 SOL |
| Ending available cash / cost-basis equity | 0.076629122 SOL |
| Realized net PnL | **-0.023370878 SOL** |
| Maximum drawdown at cost basis | 0.027854987 SOL |
| Peak cost-basis equity | 0.101660001 SOL |
| Entry and exit network fees | 0.002080000 SOL |

Sizing was max(0.015 SOL, 15% of cost-basis equity rounded down to 0.001 SOL), capped at 0.1 SOL. The concurrency rule was one position below 0.2 SOL equity, two at or above 0.2 SOL, and three at or above 0.3 SOL. The wallet never reached the thresholds to scale concurrency or size. The result is a loss of 23.37% of starting capital. The wallet replay had 100 bps synthetic slippage per side and one observed-event delay on entry and exit. It did not use signed fills or measured transaction inclusion latency.

**Portfolio decision: reject this strategy configuration.** Do not turn it on with real funds. A high signal-only mean from a different selective-exit experiment does not override this negative, fee- and slippage-adjusted wallet result.

## 8. Fresh collector run 52994182246 — zero usable observations

A separate 15-minute Parsed Streams collection was started after the collector updates. Its workflow completed successfully, but the uploaded artifact was only 5,606 bytes and contained no actual launch or trade observations:

| Collector measure | Result |
|---|---:|
| WebSocket connection attempts | 35 |
| Reconnects | 35 |
| Parsed notifications | **0** |
| Delivered events | **0** |
| Unique signatures | **0** |
| Launches detected | **0** |
| Trade events retained | **0** |
| Subscription acknowledgements | **0** |
| Account snapshots | **0** |
| Account updates | **0** |

Every observed close was abnormal code 1006 before the connection opened; there was no subscription acknowledgement and no last-delivered slot. The audit correctly marked all market, security and execution evidence missing. This run is a failed collection, despite the GitHub Actions job itself reporting success. It must not be counted as a zero-activity market sample or merged into the trading dataset.

The primary Parsed Streams endpoint remains `wss://beta.helius-rpc.com`, as specified by Helius's current Parsed Streams documentation. The account-state subscription uses the standard mainnet RPC WebSocket endpoint. The collector now records the underlying WebSocket error message, name, code, endpoint host and API-key slot instead of recording only a generic error; this diagnostic change was committed after run 52994182246 and has passed syntax/collector validation. A fresh collection is still required to identify why the previous handshake failed and to prove account updates are arriving.

## 9. Final decision and next experimental gate

1. **Do not deploy this strategy.** The funded wallet replay lost 0.023370878 SOL.
2. Keep the strict-pressure configuration rejected; even its immediate/no-slippage case has a negative median and severe tail losses.
3. Do not promote the 2% pressure + flow-exhaustion exit based on this same Run13 cohort. It has not passed an independent cohort and its extreme positive mean comes from a reserve-quote proxy with no measured slippage or execution latency.
4. Treat the new collector run as failed data acquisition. Fix and verify the WebSocket handshake before spending time collecting more strategy data.
5. The next valid strategy experiment must change the entry/exit logic, then run the complete funded wallet simulation across independent chronological cohorts, including the same size-dependent reserve quotes, fees, delays, failed attempts, slippage, concurrency and wallet conservation checks.

### Execution-model limitations

The complete replay is a disciplined reconstruction, not an exact historical execution replay. It uses constant-product reserve quotes, protocol/creator fee fields, synthetic slippage and event-count delays. It does not have historical official SDK quotes, signed strategy fills, measured priority fees, true transaction inclusion latency or exact same-slot cross-mint ordering. Unknown market cap, USD volume, current sellability and executable-quote evidence remain unknown. No live signing or execution occurred.
