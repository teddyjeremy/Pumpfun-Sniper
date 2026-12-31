# Run13 dynamic hold-time and exit experiment — 2026-12-31

**Status:** research-only; no live execution.  
**Source cohort:** Run13 raw collector artifact `18328107783`, source workflow run `52948191220`.  
**Entry rule held constant:** earliest qualifying mint component, chain position 1, normalized cumulative external net SOL / post-event virtual SOL reserve strictly greater than 2%.  
**Wallet:** 0.1 SOL initial equity, 0.015 SOL initial trade, 0.1 SOL maximum trade, 15% of cost-basis equity rounded down to 0.001 SOL, 0.005 SOL fee reserve, one/two/three open positions at 0.2/0.3 SOL equity thresholds.

## 1. Main dynamic exit candidate

The strongest wallet candidate in this experiment is a progress-aware time exit combined with confirmed external-flow exhaustion:

1. After the entry fill, monitor executable-mark estimates from the reconstructed reserve chain.
2. At 10 observed chain events, exit only if the trade's peak net mark has not exceeded +5% **and** its current net mark is at or below +5%.
3. If the trade has demonstrated progress above +5%, do not force it out at event 10.
4. Otherwise continue to hold until two consecutive complete five-external-event windows each show non-positive external net SOL and at least two external sells.
5. Exit at the next assumed fill state after the trigger. One- and two-event exit delays are both tested.

This is not a hard ten-event maximum. It gives weak/non-progressing trades a time-based exit while allowing trades that demonstrate momentum to continue until flow exhaustion is confirmed.

The selected version deliberately has no tight hard stop or trailing stop. In the ablation, a -12% hard stop reduced the wallet result; a -20% stop also reduced it. A -25% stop did not materially change this cohort. This does **not** mean risk is capped: delayed exits can still be substantially worse than a trigger mark.

## 2. Funded-wallet results

The wallet replay uses the same starting balance, sizing, fee reserve and progressive concurrency rules for the existing flow-only baseline and the dynamic candidate. Each cell below is the realised PnL on closed trades; ending equity includes unresolved positions at cost basis, not an invented market mark.

| Slippage per side | Exit delay | Baseline closed W/L | Baseline realised PnL | Dynamic closed W/L | Dynamic realised PnL | Dynamic cost-basis equity |
|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | 1 event | 9; 6/3 | +0.011529 SOL | 10; 9/1 | **+0.037629 SOL** | 0.137564 SOL |
| 100 bps | 1 event | 9; 5/4 | +0.008717 SOL | 10; 8/2 | **+0.032546 SOL** | 0.132481 SOL |
| 200 bps | 1 event | 9; 5/4 | +0.005657 SOL | 10; 7/3 | **+0.028287 SOL** | 0.128222 SOL |
| 0 bps | 2 events | 28; 15/13 | +0.027311 SOL | 10; 9/1 | **+0.036553 SOL** | 0.136488 SOL |
| 100 bps | 2 events | 28; 13/15 | +0.016812 SOL | 10; 8/2 | **+0.033787 SOL** | 0.133722 SOL |
| 200 bps | 2 events | 28; 12/16 | +0.008477 SOL | 10; 7/3 | **+0.029391 SOL** | 0.129326 SOL |

For the dynamic candidate, maximum drawdown at cost basis was approximately 0.00094–0.00159 SOL across these six wallet scenarios. The baseline ranged from approximately 0.00431 to 0.01430 SOL.

Each dynamic wallet scenario accepted 11 positions, closed 10 and retained one unresolved position. The unresolved position is not marked to market. There were 213 blocked candidates, primarily because the small wallet's concurrency limit was binding. The 224 candidate signals are not 224 executed trades.

The wallet results are promising, including at 200 bps synthetic slippage. They are nevertheless small samples: only ten closed trades per dynamic wallet scenario.

## 3. Holding-time sensitivity

At 100 bps slippage per side and one-event entry/exit delays, the funded-wallet time-window sweep gave:

| Dynamic stagnation checkpoint | Closed trades | Wins / losses | W:L | Realised PnL | Cost-basis ending equity | Max drawdown |
|---|---:|---:|---:|---:|---:|---:|
| 8 events; peak below +5%, current <= +5% | 12 | 8 / 4 | 2.00:1 | +0.037977 SOL | 0.137912 SOL | 0.003127 SOL |
| **10 events; peak below +5%, current <= +5%** | **10** | **8 / 2** | **4.00:1** | **+0.032546 SOL** | **0.132481 SOL** | **0.001240 SOL** |
| 12 events; peak below +5%, current <= +5% | 9 | 7 / 2 | 3.50:1 | +0.032014 SOL | 0.131949 SOL | 0.001271 SOL |
| 15 events; peak below +5%, current <= +5% | 9 | 4 / 5 | 0.80:1 | -0.000843 SOL | 0.099092 SOL | 0.009207 SOL |
| 20 events; peak below +5%, current <= +5% | 28 | 13 / 15 | 0.87:1 | +0.017098 SOL | 0.117033 SOL | 0.012378 SOL |

A fixed ten-event maximum-hold control produced +0.023925 SOL, 7 wins / 3 losses and 0.001170 SOL drawdown. The progress-aware ten-event condition produced a higher realised result and win/loss ratio in this cohort while not forcing out trades that had already shown progress.

The ten-event condition is the best balance found in this wallet sweep. The 8-event version produced slightly more PnL but more losing trades and greater drawdown. The 15- and 20-event variants were materially weaker.

## 4. Fixed-stake execution-grid cross-check

A separate fixed-stake, maximum-three-position execution grid was used to avoid relying only on the progressive wallet's compounding and selection effects. With one-event entry delay and two-event exit delay:

| Slippage per side | Dynamic resolved trades | Wins / losses | W:L | Mean net return | Median | Worst | CVaR10 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 bps | 14 | 11 / 3 | 3.67:1 | +18.81% | +9.30% | -16.89% | -13.18% |
| 100 bps | 14 | 10 / 4 | 2.50:1 | +16.95% | +10.80% | -18.57% | -14.93% |
| 200 bps | 14 | 9 / 5 | 1.80:1 | +14.59% | +8.56% | -20.22% | -16.65% |

The matched flow-only baseline under the same delays resolved 43 trades. Its win/loss ratios were 1.39:1, 1.15:1 and 0.95:1 at 0, 100 and 200 bps respectively; its worst trades were approximately -38% to -41%.

The fixed-stake dynamic rule is substantially more selective under the two-event exit-delay scenario. At one-event exit delay, however, the fixed-stake signal grid did **not** improve on the baseline: the dynamic version resolved 42 trades at 100 bps with 22 wins / 20 losses and +6.84% mean return, compared with the baseline's 52 resolved trades, 30 wins / 22 losses and +7.66% mean return. This disagreement between fixed-stake and wallet results is a reason to avoid promoting the strategy from this cohort.

## 5. Exit ablations and interpretation

- Requiring two consecutive negative five-event flow windows is more selective than exiting on the first negative window.
- The progress-aware time exit is better than a fixed maximum hold in the tested wallet cohort, but it is not universally better across all fixed-stake scenarios.
- A -12% hard stop reduced the dynamic wallet result; a -20% stop also reduced it. A -25% stop was not reached often enough to change the result.
- A 12% trailing activation plus 35% giveback was not selected: it reduced the wallet result relative to the no-trailing time/flow policy.
- The 10-event checkpoint is materially better than 15 or 20 events in the wallet sensitivity sweep.
- The strategy has not demonstrated a stable 3:1 ratio across every friction scenario. At 200 bps it falls to 2.33:1 in the funded wallet and 1.80:1 in the fixed-stake delayed grid.

## 6. Limitations and decision

These are still reconstructed experiments on the same Run13 archive, not an independent chronological holdout:

- Constant-product reserve quotes are not historical official SDK quotes or signed fills.
- Slippage is a synthetic haircut, not measured historical execution.
- Event-count delays are not measured wall-clock or inclusion latency.
- Network fees are fixed at 65,000 lamports per side; priority-fee distributions and all instruction-specific costs are not fully observed.
- Same-slot cross-mint ordering is unknown.
- The source cohort does not provide complete point-in-time market-cap, USD-volume, security, sellability and executable-quote evidence for live authorization.
- One dynamic wallet position remains unresolved; it is kept at cost basis and is not treated as closed.
- The sample size is too small to establish a reliable edge or tail-risk bound.

**Decision:** retain the 10-event progress-aware exit with two-window flow confirmation as the best current research candidate, ahead of the old one-window flow exit for the tested funded-wallet scenarios. Do not deploy it or enable signing. The next promotion gate is an untouched chronological cohort and better execution evidence. The fresh collector connection must also be repaired and independently verified before new data is treated as valid.
