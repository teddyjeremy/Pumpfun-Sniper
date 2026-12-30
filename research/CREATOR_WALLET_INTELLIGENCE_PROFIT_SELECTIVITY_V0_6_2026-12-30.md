# Creator + Wallet Intelligence Profit Selectivity — V0.6

Date: 2026-12-30
Status: research challenger specification; no numeric replay result is claimed here.
Parent comparison: V0.4 constructed Run16 replay.
Objective: reduce losing trades using point-in-time creator and wallet intelligence **without destroying the large winners or reducing net return**.

## 1. Correct objective

The user objective is a minimum **3:1 win-to-loss count ratio**: at least three winning trades for each losing trade (>=75% win rate among resolved trades). This is not the same as a 3:1 reward/risk ratio.

The 3:1 count target is a constraint, not the only objective. A candidate configuration is unacceptable if it reaches 75% wins by taking tiny profits while cutting the +50% winners or materially reducing total/mean net return. Report all of:
- resolved wins, losses, breakeven and unresolved;
- win/loss count ratio and win rate;
- mean and median net return;
- total net PnL on equal $1 notional;
- profit factor and expectancy;
- 10th percentile, worst trade and CVaR10;
- count and capture rate of +20%, +30%, +40%, +50% net executable opportunities;
- missed +50% opportunities and losses avoided by each intelligence feature;
- position occupancy and concurrency-blocked candidates.

No strategy is promoted from one cohort. Run16 is development data; use other archived cohorts for walk-forward/holdout confirmation.

## 2. Corrections to the prior V0.5 direction

Do not simply tighten buyer concentration, buyer count, or pre-entry price-rise caps. The Run13 breadth audit found:
- pressure-only: 103 selected, 68.0% positive, +170.85 mean net bps, +145.58 median;
- pressure + >=2 buyers + low concentration: only 6 selected, 33.3% positive, -111.49 mean and -252.83 median;
- coverage collapsed from 32.09% to 1.87%.

This directly rejects a universal low-concentration + breadth hard gate as a standalone improvement. Concentration is context, not a universal veto.

The current Run16 V0.4 challenger has +17.05% mean but -12.92% median and 25 wins/58 non-wins among 83 accepted trades. It is not acceptable to optimize a new filter merely by suppressing all volatile opportunities. Keep V0.4 frozen as the baseline and measure paired differences on exactly the same candidates.

## 3. Intelligence sources already implemented in the repository

Reuse and integrate existing work rather than inventing a generic wallet score:
- `analysis/dynamic_strategy_wallet_asof.py`: strict-lower-slot wallet history; same-slot activity is excluded; separates current-mint from cross-mint history.
- `analysis/dynamic_strategy_wallet_source_adapter.py`: source-wallet intelligence classification and provenance checks.
- `analysis/dynamic_strategy_wallet_intelligence_report.py`: joins pressure candidates to prior wallet and creator context.
- `analysis/build-wallet-history-index.py`, `analysis/build-wallet-relationship-graph.py`, `analysis/coordinated-wallet-relationships-first-10s.py`: history and relationship graph.
- `analysis/analyze-targeted-wallet-history.py`, `analysis/four-session-wallet-intelligence.py`, `analysis/wallet-realized-pnl-predictive-first-10s.py`, `analysis/wallet-sell-behaviour-first-10s.py`, `analysis/wallet-sell-lead-lag.py`: historical wallet behaviour, realized outcomes, sell behaviour and lead/lag.
- `analysis/creator_prior_sell_history_audit.py`, `analysis/creator_inventory_sell_pressure_audit.py`, `analysis/creator_concentration_risk_audit.py`, `analysis/creator_flow_incremental_audit.py`: creator prior launches, sell behaviour, inventory and incremental flow.
- `analysis/adaptive_v5_creator_flow_window_audit.py` and `research/ADAPTIVE_V5_CREATOR_IDENTITY_FLOW_ATTRIBUTION_AUDIT_2026-12-27.md`: canonical creator attribution correction.

Existing wallet research already warns that labels (bot/sniper/insider/bundler) are heuristics, a retrospective first-loss wallet guard did not survive a sequential prospective test, and prior wallet features must be evaluated as-of the decision. Wallet intelligence is a contextual predictor and risk-control input, not a standalone entry trigger.

## 4. Creator intelligence: use a point-in-time creator risk profile

Build a creator profile using only evidence with chain position strictly earlier than the candidate entry:
1. Prior launch count and number of distinct prior launches.
2. Prior launches with creator sells, creator sell rate, median first-sell delay and early-sell rate (first 2s/10s).
3. Prior creator sell volume relative to initial/available curve inventory where reconstructable.
4. Prior launch outcomes: net flow, drawdown, survival and post-launch continuation; do not label creator as good/bad from a single mint.
5. Creator wallet's prior activity as buyer/seller on other mints, realized sell behaviour and repeat early distribution.
6. Creator funding source, signer, fee payer, fee recipient and fee-sharing configuration as separate evidence fields.
7. Current mint creator selling, cumulative sold SOL, recent sell acceleration and whether sells are isolated or repeated.
8. Creator identity migration timeline. Do not trust mutable TradeEvent creator as canonical.

Creator treatment:
- **Hard veto:** verified original creator is actively distributing a material amount into the current candidate window, or a high-confidence creator-controlled wallet is doing so with signer/funding proof and the evidence is point-in-time.
- **Strong penalty:** creator has repeated early distribution on prior launches, or current creator sell rate is accelerating.
- **Neutral/unknown:** no prior launches, incomplete history, or ambiguous identity. Unknown is not a positive reputation and must not be silently treated as safe.
- **Positive context only:** repeated prior launches with no early distribution and good independently measured outcomes can improve ranking, but cannot override current sell pressure or execution gates.

The prior creator audit is not proof that all creator-field transitions are benign. In Session 5, 121/121 mismatch sells were signed and fee-paid by the original creator even though the mutable TradeEvent creator field had changed. Another observed migration maps new creator field to a fee-sharing config address. Keep original creator, current event creator, sharing config, signer, fee payer and beneficial-control inference distinct.

## 5. Wallet intelligence: rank actual participants, not raw wallet count

For each wallet participating in the candidate's current buy/sell flow, compute as-of-entry features:
- prior number of distinct other mints traded;
- prior buy/sell counts and SOL volume on other mints;
- realized PnL and realized win rate only where complete position accounting exists;
- tendency to sell early, median buy-to-first-sell delay and sell fraction;
- tendency to rebuy after selling;
- recurrence on prior launches and whether the wallet repeatedly appears in first seconds;
- wallet role evidence: creator, fee payer, signer, known program, repeat deployer, likely sniper/bot (heuristic only);
- funding source / common funder / transfer graph and co-arrival history;
- prior co-trading with other wallets in this candidate;
- prior lead/lag: does the wallet sell before the rest of its recurring cluster?
- current token holding estimate and net position where reconstructable.

Classify participants into evidence tiers:
- **Tier P (proven positive history):** sufficient prior sample, positive realized performance, no strong early-dump pattern.
- **Tier N (neutral/unknown):** insufficient history or mixed results.
- **Tier R (risk):** repeat early seller, consistently negative realized results, repeat creator-linked distribution, or reliable pre-dump lead/lag behaviour.
- **Tier X (high-confidence linked risk):** common control supported by multiple independent signals such as signer/funder evidence plus repeated synchronized activity. Correlation alone is not ownership proof.

For every signal calculate:
- buy volume share from P/N/R/X;
- distinct P wallets and distinct independent P funding clusters;
- sell volume and sell acceleration from R/X;
- P-wallet net flow and price response;
- whether one P wallet is dominating or several independent P clusters are adding;
- atomic-batch share, to avoid treating 12 same-signature instructions as 12 independent arrivals.

Do not require low concentration universally. A concentrated buy can be good if the dominant wallet has strong prior history and is not distributing; broad buying can be bad if the wallets are linked or have a history of fast exits.

## 6. Unified entry logic: intelligence confirms a strong pressure setup

Retain the existing pressure/price-response candidate as the nomination engine. Do not replace it with wallet scoring.

For each candidate, calculate the following independent evidence:
A. Market pressure: external net SOL flow / post-entry virtual SOL reserves; retain the previously explored >2% pressure condition as a challenger, not a promoted rule.
B. Price efficiency: reserve-price response per SOL of external net buying, acceleration/deceleration and whether price is holding gains.
C. Creator risk: current and historical creator profile above.
D. Wallet quality: P/N/R/X composition and point-in-time prior behaviour.
E. Distribution: fresh external sells, R/X sell acceleration, creator sells and top-seller identity.
F. Execution: route, fee schedule, exact-size quote, impact, sellability, latency and ambiguous ordering.

Candidate is only eligible when A and B show real pressure/positive price response, no verified creator/cluster distribution veto is active, and execution evidence is valid. C/D/E modify confidence and rank; avoid blanket concentration thresholds.

## 7. Test matrix: isolate incremental intelligence value

Run the same candidate set and same exit logic through these paired variants:
- V0.4 unchanged baseline.
- P: pressure + price response only.
- P+C: add creator current-state and prior-launch intelligence.
- P+W: add wallet participant quality and prior sell behaviour.
- P+C+W: combined creator and wallet intelligence.
- P+C+W+L: add linked-wallet/funding and lead/lag features.
- P+C+W+L with no blanket concentration veto.
- A diagnostic variant with blanket concentration veto, retained only to quantify how many winners it wrongly removes.

Every variant must use point-in-time data only. For each feature, report the incremental false losses removed, winning trades removed, +50% winners retained, net return change and confidence intervals. No future wallet trade or later creator event may leak into an earlier decision.

## 8. Selection objective and promotion rule

The optimization is constrained, not a single score:
1. First target: win/loss count ratio >=3.0 (>=75% resolved win rate).
2. Preserve or improve total net PnL and mean net return versus V0.4 on equal stake.
3. Preserve +50% opportunity capture; report the share of V0.4 +50% MFE candidates retained.
4. Reduce worst-loss tail and CVaR10; do not claim a stop is guaranteed to fill at its trigger.
5. Report median net return; a positive mean with negative median is not enough.
6. Maintain unresolved outcomes separately; do not classify them as wins or losses.
7. Compare on a separate holdout before promotion.

If no configuration satisfies all objectives, report the Pareto frontier: highest win rate, highest net return, best +50% capture and best downside profile. Do not fake a 3:1 ratio by shrinking take-profit, moving stops, excluding unresolved trades, or changing the denominator.

## 9. Exit logic: keep return potential while reducing avoidable losers

Do not lower targets as the first response. Compare exits only after entry intelligence is evaluated:
- Preserve a runner for +50% opportunities; compare partial exits versus full exit without assuming all reserve MFE is executable.
- Trigger early invalidation on verified creator/linked-risk selling, repeated R/X distribution, failed reclaim, and persistent negative external net flow with price deterioration.
- Distinguish a normal pullback from distribution: seller identity/history and price impact matter.
- Simulate next executable successor state, actual gap-through loss, fees and impact. No fill at a theoretical stop if the next state gaps.
- Measure whether wallet/creator-based early exits save more than they sacrifice in subsequent rebound and +50% continuation.

## 10. Required output

Produce one row per candidate and one row per simulated trade, with:
- entry timestamp/slot/component, mint and setup tags;
- every creator/wallet feature and its evidence/provenance;
- wallet tier counts and buy/sell quote volume by tier;
- hard veto / penalty / unknown reasons;
- score breakdown and selected/rejected decision;
- entry and exit quote evidence, costs, fill status and exact exit reason;
- net return, MAE/MFE, time to +20/+30/+40/+50;
- V0.4 paired outcome and per-feature counterfactual;
- whether the change avoided a loss, removed a winner, retained a +50% opportunity or blocked an unresolved candidate.

## 11. Explicit non-claims

This document is a corrected test direction. It is not a completed Run16 replay, does not claim a 3:1 win/loss ratio, and does not assert that any wallet or creator feature has proven predictive value on Run16. The existing audits establish useful data and identity corrections, not a ready-made profitable rule. Run16 direct-SOL data has incomplete prior wallet history for many participants, so missing history must remain unknown. Exact execution and independent holdout remain necessary.

## 12. Evidence documents

- `research/CONSTRUCTED_TRADE_REPLAY_RUN16_UNIFIED_V0_4_2026-12-30.md`
- `research/BREADTH_CONCENTRATION_AUDIT_RUN_52527353823_2026-12-29.md`
- `research/ADAPTIVE_V5_CREATOR_IDENTITY_FLOW_ATTRIBUTION_AUDIT_2026-12-27.md`
- `research/ADAPTIVE_V5_MATCHED_TRIGGER_FILL_OCCUPANCY_AUDIT_2026-12-27.md`
- `research/CROSS_REPO_FORENSIC_AUDIT_AND_DYNAMIC_TRADER_SYSTEM_2026-12-30.md`
