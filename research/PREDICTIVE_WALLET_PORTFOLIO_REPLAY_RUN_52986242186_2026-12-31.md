# Predictive wallet-funded portfolio replay — run 52986242186

**Date:** 2026-12-31  
**Source commit:** `08246dfa4705878f398162c5b0b8038fdc210814`  
**Artifact:** `predictive-wallet-portfolio-replay-52986242186` (ID `18339061327`)  
**Schema:** `predictive-wallet-portfolio-replay-v2`  
**Status:** completed successfully; exploratory only; no strategy approval.

## 1. Scope and execution assumptions

The replay evaluated **736 position-zero chain components**. It compared a frozen strict-pressure baseline with five predictive cumulative-pressure thresholds. Both use the same one-position wallet ledger.

Baseline: signal at chain position 1 using the existing >10% pressure rule; enter at position 2 after one event.

| Parameter | Value |
|---|---:|
| Starting wallet | 0.100 SOL |
| Stake per entry | 0.015 SOL |
| Maximum simultaneous positions | 1 |
| Network fee per attempt per side | 65,000 lamports |
| Entry delay | 1 event |
| Exit delay | 0 events |
| Additional adverse slippage | 100 bps per side |
| Unresolved inventory | Stake locked at cost; no fabricated mark-to-market |
| Quote basis | Constant-product reserve reconstruction, not signed fills |

The wallet invariant is: free cash + unresolved stake = starting wallet + resolved net PnL - entry fees paid on unresolved positions.

## 2. Frozen baseline

| Candidates | Resolved | Wins | Losses | Win/loss | Mean net return* | Median net return* | Net wallet PnL | Ending equity |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 22 | 22 | 6 | 16 | 0.375 | -3.42% | -9.43% | -0.011273 SOL | 0.088727 SOL |

The baseline lost 0.011273 SOL, reducing the wallet from 0.100000 SOL to 0.088727 SOL. It remains a comparator, not an approved strategy.

## 3. Predictive threshold results

| Pressure threshold | Signals | Accepted | Wallet blocked | Resolved | Unresolved | W/L | Mean net return* | Median net return* | Net wallet PnL | Conservative equity |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.5% | 7 | 4 | 3 | 3 | 1 | 1/2 | -3.07% | -12.06% | -0.001383 SOL | 0.098552 SOL |
| 1% | 5 | 3 | 2 | 3 | 0 | 1/2 | -3.07% | -12.06% | -0.001383 SOL | 0.098617 SOL |
| 2% | 3 | 3 | 0 | 3 | 0 | 1/2 | -0.84% | -5.37% | -0.000379 SOL | 0.099621 SOL |
| 5% | 1 | 1 | 0 | 1 | 0 | 1/0 | +14.90% | +14.90% | +0.002235 SOL | 0.102235 SOL |
| 10% | 1 | 1 | 0 | 1 | 0 | 1/0 | +14.90% | +14.90% | +0.002235 SOL | 0.102235 SOL |

\* Mean and median returns are resolved-position statistics. They do not count unresolved inventory as a win or loss.

Interpretation:
- 0.5% and 1% both resolve 3 trades with 1 win and 2 losses; 0.5% also leaves 0.015 SOL locked in an unresolved position.
- 2% is less negative but still loses money.
- 5% and 10% each produce only one trade. Their shared single winning observation is insufficient to estimate expectancy, drawdown or tail risk.
- Wallet capacity blocks 3/7 signals at 0.5% and 2/5 at 1%. Signal count and accepted trade count must not be conflated.
- None of the thresholds establishes a stable improvement over the baseline.

## 4. Execution stress matrix

All values below use the same wallet ledger. Mean return is resolved-only. Conservative equity includes unresolved stake locked at cost.

| Scenario | Threshold | Resolved | Unresolved | W/L | Mean net return* | Net wallet PnL | Conservative equity |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base | 0.5% | 3 | 1 | 1/2 | -3.07% | -0.001383 | 0.098552 |
| Base | 1% | 3 | 0 | 1/2 | -3.07% | -0.001383 | 0.098617 |
| Base | 2% | 3 | 0 | 1/2 | -0.84% | -0.000379 | 0.099621 |
| Base | 5% / 10% | 1 | 0 | 1/0 | +14.90% | +0.002235 | 0.102235 |
| Entry delayed 2 events | 0.5% | 3 | 1 | 0/3 | -11.39% | -0.005127 | 0.094808 |
| Entry delayed 2 events | 1% | 3 | 0 | 0/3 | -11.39% | -0.005127 | 0.094873 |
| Entry delayed 2 events | 2% | 3 | 0 | 0/3 | -9.96% | -0.004481 | 0.095519 |
| Entry delayed 2 events | 5% / 10% | 1 | 0 | 0/1 | -6.77% | -0.001015 | 0.098985 |
| Exit delayed 1 event | 0.5% / 1% | 2 | 1 | 1/1 | -1.87% | -0.000561 | 0.099374 |
| Exit delayed 1 event | 2% | 3 | 0 | 1/2 | -2.28% | -0.001025 | 0.098975 |
| Exit delayed 1 event | 5% / 10% | 1 | 0 | 1/0 | +8.26% | +0.001239 | 0.101239 |
| One failed entry | 0.5% | 3 | 1 | 0/3 | -11.83% | -0.005322 | 0.094548 |
| One failed entry | 1% | 3 | 0 | 0/3 | -11.83% | -0.005322 | 0.094678 |
| One failed entry | 2% | 3 | 0 | 0/3 | -10.39% | -0.004676 | 0.095324 |
| One failed entry | 5% / 10% | 1 | 0 | 0/1 | -7.20% | -0.001080 | 0.098920 |
| One failed exit | 0.5% / 1% | 2 | 1 | 1/1 | -2.30% | -0.000691 | 0.099244 |
| One failed exit | 2% | 3 | 0 | 1/2 | -2.71% | -0.001220 | 0.098780 |
| One failed exit | 5% / 10% | 1 | 0 | 1/0 | +7.82% | +0.001174 | 0.101174 |
| 200 bps/side slippage | 0.5% | 3 | 1 | 1/2 | -5.04% | -0.002268 | 0.097667 |
| 200 bps/side slippage | 1% | 3 | 0 | 1/2 | -5.04% | -0.002268 | 0.097732 |
| 200 bps/side slippage | 2% | 3 | 0 | 1/2 | -2.85% | -0.001283 | 0.098717 |
| 200 bps/side slippage | 5% / 10% | 1 | 0 | 1/0 | +12.58% | +0.001887 | 0.101887 |
| Combined delay, failures and 200 bps | 0.5% / 1% | 2 | 1 | 0/2 | -19.91% | -0.005974 | 0.093896 |
| Combined delay, failures and 200 bps | 2% | 3 | 0 | 0/3 | -17.83% | -0.008025 | 0.091975 |
| Combined delay, failures and 200 bps | 5% / 10% | 1 | 0 | 0/1 | -25.05% | -0.003758 | 0.096242 |

### Stress conclusions

1. A second event of entry delay turns the sole 5%/10% winner into a loss; all lower-threshold resolved trades also become losses.
2. One failed entry attempt moves the 5%/10% result from +14.90% to -7.20%.
3. One failed exit attempt leaves the 5%/10% trade positive at +7.82%, but reduces the gain.
4. Doubling synthetic slippage worsens every threshold.
5. The combined adverse scenario loses at every threshold; the 5%/10% single trade falls to -25.05%.

These scenarios establish sensitivity, not the probability of each failure mode.

## 5. Decision and next experiment

**Do not promote any predictive pressure threshold.** Preserve the frozen strict-pressure baseline only as a historical comparator. The next experiment must evaluate the integrated discovery-to-exit system on an independent cohort with point-in-time eligibility and execution evidence. Mandatory unknowns must remain ABSTAIN. Do not tune thresholds on this cohort and then claim success on the same cohort.

## 6. Limitations

- Event-count delay is not wall-clock or transaction-inclusion latency.
- Slippage is a synthetic adverse haircut, not measured historical slippage.
- Quotes are reconstructed from reserve states, not historical SDK quotes or signed fills.
- Same-slot cross-mint order is ambiguous; deterministic mint order is used.
- Market-cap, USD volume, token age and security gates are not fabricated from reserve proxies.
- Thresholds are exploratory and require untouched-cohort validation.
