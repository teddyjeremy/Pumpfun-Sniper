# Dynamic Rules Research and Adaptive Paper-Bot Specification

Date: 2026-12-26

## Mission

The primary objective is an adaptive, evidence-led paper-trading system. Participant intelligence is one input family, not the entire project. The system must discover when to trade, when not to trade, how to size risk, how to enter and exit, and when to change or disable a rule as market conditions and participant behaviour change.

No live signing or real-money trading is in scope.

## Parallel research tracks

All tracks must progress together and share a common event/time/coverage model.

### A. Dynamic market-regime rules
Discover market states from observable on-chain and curve data rather than hard-coded labels alone:
- launch age and lifecycle phase;
- bonding-curve reserve, price, depth and progress;
- trade intensity, buy/sell imbalance, net quote flow, acceleration and deceleration;
- volatility, drawdown, range expansion/contraction and reversal;
- liquidity/depth deterioration and slippage;
- transaction congestion, failed transactions and execution latency;
- migration/terminal-state transitions where observable.

Determine which variables are robust across launches and which require per-launch normalization.

### B. Entry and opportunity selection
Test, separately and in combinations:
- early organic demand versus isolated large buys;
- sustained net inflow versus one-off impulses;
- buyer breadth, concentration and repeat-buyer participation;
- buy/sell sequence, absorption, failed breakouts and reclaim/rejection;
- curve progress and remaining executable depth;
- participant-history and creator-history features;
- time since launch and time-of-day where supported.

Do not turn every descriptive statistic into a signal. Require out-of-sample incremental value over simple baselines.

### C. Dynamic exit and trade management
Test exits based on:
- invalidation of the entry thesis;
- flow reversal / buyer exhaustion / sell acceleration;
- volatility- and depth-aware stop placement;
- dynamic profit protection, trailing exits and partial realization;
- deteriorating execution quality or liquidity;
- regime changes and adverse participant behaviour.

Compare rule-based dynamic exits with fixed-stop/fixed-target and time-exit baselines. A maximum holding horizon can be a safety constraint, not the primary profit-taking rule.

### D. Dynamic risk and sizing
Derive position size from executable depth, expected slippage, volatility, loss distribution and uncertainty. Test:
- risk caps per trade and per time window;
- correlated exposure across mints;
- drawdown-based risk reduction / pause;
- uncertainty-aware abstention;
- tail-loss and gap/slippage stress;
- fee and priority-cost sensitivity.

No fixed win-rate target. Optimize for robust net expectancy, reward-to-risk, drawdown and survival, not trade count.

### E. Participant intelligence
Wallet, creator, payer, fee-recipient, funder and relationship features:
- wallet recurrence, activity and point-in-time behaviour;
- launch creator/payer separation and creator-state transitions;
- early buyers, repeat participants, seller cohorts and concentration;
- direct funding/transfer edges, clearly separated from co-occurrence;
- cohort outcomes only when executable PnL can be reconstructed.

Participant features must prove incremental predictive value over market-only rules. They must never be assumed to identify beneficial ownership or skill.

### F. Execution and microstructure
Model:
- observed notification/decision delay;
- transaction submission delay and quote staleness;
- curve price impact and slippage;
- event-specific fees, creator fees and priority fees;
- partial/failed/reordered execution;
- available reserve/depth and whether an order is executable.

No strategy is accepted on mid-price or idealized fills alone.

### G. Adaptive rule lifecycle
Every candidate rule must have:
- a hypothesis and mechanism;
- exact input fields and data coverage;
- decision timestamp and information cutoff;
- entry, exit, sizing, invalidation and abstention logic;
- fee/slippage/latency assumptions;
- training and chronological holdout windows;
- launch-, wallet- and creator-cold-start tests;
- regime-specific performance and stability;
- sample size and uncertainty;
- promotion, monitoring, decay and retirement conditions.

Rules can adapt only from information available at the decision time. No future leakage, retrospective cohort labels or threshold optimization on the final holdout.

## Shared experimental protocol

1. Build a timestamped event ledger and document source coverage.
2. Establish simple baselines: random/naive, buy-flow-only, reserve/price-only, fixed stop/target and current best paper policy.
3. Evaluate candidate feature families individually before combination:
   - market/curve only;
   - flow only;
   - participant only;
   - creator only;
   - execution/liquidity only;
   - combinations.
4. Use chronological walk-forward splits, with purging/embargo where overlapping trade outcomes could leak.
5. Include cold-start cohorts: new mint, unseen wallet, unseen creator, and unseen mint plus unseen participants.
6. Report gross and net outcomes, fees, slippage, latency, fill rate, expectancy, median/mean win and loss, reward-to-risk, drawdown, tail loss, exposure and number of trades.
7. Break down by regime, launch age, curve progress, liquidity, participant concentration and time window.
8. Use bootstrap or other uncertainty intervals; report the distribution, not only the best run.
9. Compare each new rule against the current champion on the same holdout.
10. Keep a frozen holdout untouched until a candidate is selected; then use a new future collection for confirmation.

## Dynamic adaptation requirements

Adaptation must be constrained and auditable:
- thresholds may be normalized by recent volatility, depth, launch age or per-mint baseline;
- model state may update only after outcomes become observable;
- regime transitions must use causal, available-at-time features;
- uncertainty or data-quality degradation should reduce risk or abstain;
- new rules run in shadow mode before promotion;
- promote only when improvement is repeatable across multiple chronological windows and does not worsen tail risk beyond predeclared limits;
- automatically decay or disable a rule when sample size, calibration or net expectancy deteriorates;
- maintain versioned rule configurations and a complete decision log.

## Required bot outputs per decision

- decision timestamp and input-data cutoff;
- mint and launch age;
- inferred regime and confidence;
- candidate setup and evidence;
- participant/creator context with coverage and confidence;
- expected entry price, size, slippage and fees;
- stop/invalidation and dynamic exit policy;
- risk budget and reason for sizing;
- action: enter / manage / exit / abstain;
- explicit reason and missing-data warnings;
- rule/model version.

## Required experiment scorecard

For every experiment:
- hypothesis, mechanism and feature set;
- data sessions and sample counts;
- train/validation/holdout dates;
- leakage checks;
- fills and rejection reasons;
- gross/net PnL under realistic costs;
- expectancy and reward-to-risk;
- win/loss distribution;
- max drawdown and tail loss;
- latency/slippage sensitivity;
- regime and cold-start breakdown;
- baseline comparison and confidence intervals;
- decision: reject / continue / shadow / promote.

## Current project status

- Participant recurrence profiles: descriptive first pass complete.
- Creator identity roles: semantics documented and collector fields separated; fresh capture validation still required.
- Dynamic regime adaptation: prior policy abstained all 24,002 snapshots in run #11; this is a diagnostic of policy/data compatibility, not proof there are no opportunities.
- Historical replay: several naive approaches failed under delay, fees or conservative execution. Preserve these negative findings as controls.
- Executable PnL: only valid where exact reserve paths, event-specific fees and realistic execution can be reconstructed. Do not substitute gross volume or idealized marks.

## Immediate priority queue

1. Audit the current dynamic regime and paper execution code against this specification. Identify exactly why candidate generation/abstention occurs and whether valid opportunities are being filtered out or correctly rejected.
2. Run a broad strategy experiment matrix on existing data: market-only, flow-only, participant-only, creator-only, execution-aware and combined; multiple entry families and dynamic exit families. Do not endlessly tune one threshold.
3. Compare dynamic exit policies against fixed and time-based baselines with fees, slippage and delay.
4. Add volatility/depth/uncertainty-aware sizing and correlated-exposure controls.
5. Build point-in-time wallet and creator features and measure incremental lift over market-only models.
6. Implement a versioned champion/challenger rule lifecycle with shadow decisions and decay/retirement.
7. Collect additional data only for concrete gaps discovered by these experiments, not by default.

## Non-negotiable principles

- The bot is dynamic; static thresholds are baselines, not the final design.
- Participant intelligence and market-rule research remain parallel workstreams.
- 5–15 minute sessions are collection/replay units, not assumed trade durations.
- No fixed trade count, win rate or arbitrary holding time target.
- No look-ahead, no unverified ownership assumptions, no unmodeled fees, and no live trading.
- The purpose is to discover robust repeatable edges, including the ability to abstain when evidence is weak.
