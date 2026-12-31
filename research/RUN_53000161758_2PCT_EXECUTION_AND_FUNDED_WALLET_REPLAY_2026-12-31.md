# Run 53000161758 — 2% selective-pressure execution and funded-wallet replay

**Date:** 2026-12-31  
**Workflow:** https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53000161758  
**Commit:** `f445917a1a5470ccd69dde2d81f0e986215b6bcf`  
**Source collector replay:** run `52948191220`, raw artifact `18328107783`  
**Output artifact:** `latest-collector-full-evidence-replay-53000161758`, artifact ID `18343494170` (115,874,216 bytes)  
**Status:** all 20 workflow steps completed successfully, including tests, dataset reconstruction, both 144-scenario execution grids, both funded-wallet replays and artifact upload. Research only; no live trading.

## 1. What this run actually adds

This run reran the complete deterministic research pipeline after correcting unresolved-position entry-fee accounting. It added two outputs to the existing strict 10% pressure analysis:

- A 144-scenario full execution stress grid for the 2% pressure-entry rule.
- A funded 0.1 SOL wallet replay for the 2% rule using the same sizing, concurrency, reserve and fee policy as the 10% replay.

The regression test for unresolved positions retaining entry network-fee accounting passed. The collector syntax validation also passed.

**This is not a new independent market cohort.** The source is still Run13 from raw artifact `18328107783`. The 2% results are a new execution and portfolio analysis of that same dataset, not out-of-sample validation.

## 2. Dataset coverage

The paired dataset rebuilt successfully:

| Measure | Result |
|---|---:|
| Successful raw rows | 97,207 |
| Eligible SOL rows before deduplication | 71,445 |
| Non-SOL quote rows excluded | 25,761 |
| Decision examples | 71,445 |
| Resolved decisions | 70,830 |
| Unresolved decisions | 615 |
| Exact reserve edges | 70,830 |
| Ambiguous reserve components | 0 |
| Duplicate conflicts | 0 |
| Future successor pairs | 19,175,360 |

All 71,445 decision rows joined to chain states. There were no missing entry-fee, creator-identity or future-fee fields in the paired dataset.

The integrated evidence readiness result remains fail-closed. The presence of reserve and wallet diagnostic fields does not create complete versioned market, wallet, security, executable-quote, portfolio or utility policy evidence. Historical policy authorizations remained zero and live execution remained disabled. Security source diagnostics remained unknown for 70,771 decisions and rejected future evidence for 674; no configured freshness policy makes the raw security checks eligible to authorize entries.

## 3. Strategy rules compared

Both execution grids use:

- Earliest eligible linear reserve-chain component per mint.
- Decision at chain position 1.
- Entry signal when cumulative external net SOL divided by post-event virtual SOL reserves is strictly greater than the selected threshold.
- Exit at the first later complete five-external-event window where external net SOL is non-positive and at least two external sells occurred.
- One entry per mint.

The strict variant uses a 10% threshold and produced 17 candidates. The selective variant uses a 2% threshold and produced 224 candidates.

## 4. 2% execution stress grid

All 144 scenarios completed. They vary entry and exit delays (0, 1 or 2 observed events), failed attempts on each side (0 or 1), and synthetic slippage (0, 50, 100 or 200 bps per side). The following comparison fixes entry delay = 1 event, exit delay = 1 event, no failed attempts, stake = 0.015 SOL, and max positions = 3:

| Slippage each side | Accepted | Resolved | Wins / losses | W:L | Mean | Median | P10 | Worst |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | 55 | 52 | 34 / 18 | 1.89:1 | +9.86% | +6.39% | -12.10% | -37.61% |
| 50 bps | 55 | 52 | 33 / 19 | 1.74:1 | +8.76% | +5.32% | -12.99% | -38.24% |
| 100 bps | 55 | 52 | 30 / 22 | 1.36:1 | +7.66% | +4.25% | -13.87% | -38.87% |
| 200 bps | 55 | 52 | 30 / 22 | 1.36:1 | +5.48% | +2.14% | -15.62% | -40.11% |

At 100 bps per side, three positions maximum and one-event delays on both sides, 55 of 224 candidates were accepted by the capacity model; 169 were blocked. Of the 55 accepted, 52 resolved and 3 had an exit delay beyond the observed chain. The 52 resolved trades returned a mean +7.66% and median +4.25%, but only a 1.36:1 win/loss ratio. The worst trade lost 38.87%; CVaR10 was -23.98%.

Increasing slippage from 0 to 200 bps per side lowered mean return from +9.86% to +5.48%, and lowered the win/loss ratio from 1.89:1 to 1.36:1. This 2% configuration therefore performs better than the 10% configuration in the same delay/slippage scenario, but it still misses the required 3:1 target and retains severe downside.

Failed attempts and longer delays further weaken results. For example, at 100 bps per side, two-event entry and exit delays plus one failed attempt on each side produced 31 accepted, 28 resolved, 11 wins and 17 losses, with mean -3.02%, median -6.20%, P10 -39.85% and worst -45.37%. This is not a robust edge under execution friction.

### Direct comparison to 10% strict pressure

At one-event entry and exit delays, no failed attempts and 100 bps slippage per side:

| Measure | 10% threshold | 2% threshold |
|---|---:|---:|
| Signal candidates | 17 | 224 |
| Capacity accepted (3-position grid) | 17 | 55 |
| Resolved | 17 | 52 |
| Wins / losses | 5 / 12 | 30 / 22 |
| W:L | 0.42:1 | 1.36:1 |
| Mean net return | -8.77% | +7.66% |
| Median net return | -2.38% | +4.25% |
| P10 | -35.72% | -13.87% |
| Worst | -43.00% | -38.87% |

The 2% threshold is the stronger candidate of these two configurations on this cohort. This is a comparative finding, not validation or permission to deploy.

## 5. 2% funded wallet replay

The funded replay applies the requested portfolio rules:

- Starting wallet: 0.100 SOL.
- Initial trade: 0.015 SOL.
- Maximum trade: 0.100 SOL.
- Trade size: max(0.015 SOL, 15% of cost-basis equity rounded down to 0.001 SOL), capped at 0.100 SOL.
- One open position below 0.200 SOL equity; two at or above 0.200 SOL; three at or above 0.300 SOL.
- Fee reserve: 0.005 SOL.
- Entry and exit delays: one observed event each.
- Slippage: 100 bps each side.
- Network fee: 65,000 lamports per attempt per side.

| Portfolio measure | Result |
|---|---:|
| Signal candidates | 224 |
| Accepted positions | 10 |
| Closed trades | 9 |
| Unresolved positions | 1 |
| Blocked entries | 214 |
| Wins / losses among closed trades | 5 / 4 |
| Win/loss ratio | 1.25:1 |
| Starting wallet | 0.100000000 SOL |
| Ending available cash | 0.092652161 SOL |
| Unresolved position cost basis | 0.016000000 SOL |
| Ending equity at cost basis | 0.108652161 SOL |
| Realized net PnL from closed trades | +0.008717161 SOL |
| Maximum drawdown at cost basis | 0.004677830 SOL |
| Peak equity at cost basis | 0.110429739 SOL |
| Entry and exit network fees | 0.001235000 SOL |

The 214 blocked entries consist of 213 concurrency-limit blocks and one entry-delay-beyond-observed-chain block. The wallet stayed below 0.2 SOL, so the rule correctly allowed only one open position. Consequently, this replay did **not** take all 224 signals and did not activate the higher concurrency or larger trade sizes.

The one unresolved position has 0.016 SOL cost basis and an entry network fee of 65,000 lamports correctly included. It triggered an exit, but the configured one-event exit delay exceeded the available observed chain. It is not marked to market. Therefore, +0.008717161 SOL is realized PnL on the nine closed trades, while +0.108652161 SOL is only cost-basis equity including the unresolved position; neither should be misrepresented as a fully liquidated final wallet value.

The funded replay is encouraging compared with the 10% funded replay, but it is only nine closed trades and one unresolved position from the same Run13 cohort. Its 1.25:1 win/loss ratio is below the 3:1 objective. It is not sufficient evidence for live deployment.

## 6. Execution-model limitations

The grid and wallet replay are still reconstructions, not historical signed fills:

- Size-dependent constant-product quotes are reconstructed from reserve states.
- Protocol and creator fees are included using available fee fields.
- Slippage is a synthetic output haircut, not measured historical slippage.
- Delays are observed-event counts, not measured wall-clock or transaction-inclusion latency.
- Failed transactions are injected deterministically; they are not observed bot failure rates.
- Priority fees are not separately measured.
- Same-slot cross-mint ordering is unknown; the capacity model uses deterministic mint order.
- No historical official SDK quote or signed strategy fill exists in this dataset.

The 2% rule must not be promoted until its apparent edge survives independent chronological cohorts and better execution evidence.

## 7. Decision and next gate

1. Keep the 10% strict-pressure variant rejected. Its funded wallet result remains a 23.37% loss of starting capital.
2. Retain the 2% pressure + flow-exhaustion exit as the better research candidate, but **do not deploy it**. It has not reached 3:1, the funded result has only nine closed trades, and one position remains unresolved.
3. Do not count 224 signals as 224 wallet trades. The funded wallet accepted only 10 because the one-position capital rule was binding.
4. Preserve the 2% variant and all outputs as a frozen candidate. The next meaningful strategy experiment must test a materially different exit/risk-control rule against this same baseline, with the full funded wallet replay and scenario grid, not just signal-level returns.
5. Before any strategy promotion, run the frozen candidate on genuinely untouched chronological data and obtain point-in-time market-cap/volume, security, sellability and executable quote evidence. A fresh collector connection is still required; the prior collector run `52994182246` had 35 abnormal WebSocket closes and zero notifications, so it is not valid market data.
6. No live signing or execution was performed. Keep the integrated policy fail-closed.

## 8. Artifact

Artifact ID: `18343494170`  
Artifact name: `latest-collector-full-evidence-replay-53000161758`  
The artifact includes paired data, readiness/security outputs, both full 144-scenario execution grids, both funded-wallet replay outputs and the reproducibility manifest.
