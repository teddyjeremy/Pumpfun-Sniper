# Dynamic strategy research charter — 2026-12-28

**Status:** Strategy development started; no strategy promoted.
**Scope:** Offline, deterministic, rule-based research and paper replay only.
**Branch:** `research/integrated-dynamic-intelligence-pipeline`
**Holdout:** Session 6 remains sealed. Do not read, replay, or modify its artifacts.

## 1. Decision: begin strategy development now

Security evidence engineering and strategy research are parallel workstreams. We do not need every security feature finished before designing and testing the market strategy. However, a candidate cannot be considered eligible for paper entry while critical security, migration, liquidity, or sellability evidence is unknown.

The first deliverable is a fully specified, causal state machine and a set of falsifiable hypotheses. It is not a production bot and does not authorize live execution.

## 2. Evidence baseline: what prior work actually says

| Research area | Existing evidence | Strategy consequence |
|---|---|---|
| First eligible external buy / 2-slot wait | Five-session matched replay: 430 entry attempts, 121 resolved (16 TP / 105 SL), 309 entered-unresolved, 888 no-entry. All five session resolved-only means negative. | Baseline comparator only; not an approved entry signal. |
| Second/third external buy and longer waits | No stable improvement; third-buy was worse in paired sessions; wait-4/wait-6 often selected the same event as baseline. | Do not rerun these timing variants under new names. |
| Feature families | Declared launch-creator net selling had within-session weighted Spearman +0.270, permutation p=0.0035, BH q=0.0175; but AUC was 0.522 in the only session with both outcome classes. Other market/curve, external-flow and participant families were not significant. | Creator selling is a candidate downside-risk/context feature, not a winner predictor or entry rule. Require independent confirmation. |
| Wallet intelligence | Prior wallet ranking did not show a reliable standalone edge after cost haircut; relationship signals have partial coverage and are not ownership proof. | Wallet/graph intelligence cannot independently trigger entries or vetoes. |
| Dynamic exits | Existing event-driven exits have not demonstrated stable positive net expectancy. Some attractive resolved-only results had high unresolved fractions. | Exit engine must compare exit-now with continuation value and preserve unresolved paths. No fixed maximum hold or forced time exit. |
| Costs and execution | Network-fee coverage is partial; 65,000 lamports per side is a replay proxy. Constant-product quotes omit some SDK/landing/priority-fee realities. | Stress costs and delay; label every proxy. Do not promote an edge that depends on optimistic costs or fills. |
| Security | Current fixture builder verifies several account facts but all eight records abstain because sellability is unknown; the snapshot is not launch-time proof. | Security and sellability gates remain separate from market opportunity scoring. |

Full source reports: `MATCHED_ENTRY_TIMING_RESULTS_2026-12-27.md`, `ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md`, `PROJECT_STATUS_2026-12-27.md`, and `INTEGRATED_DYNAMIC_INTELLIGENCE_PIPELINE_2026-12-28.md`.

## 3. Dynamic strategy v0 architecture

The strategy is an explicit state machine. Every transition is logged with the exact features, provenance, coverage, and reason codes known at that event.

1. **Integrity gate** — reject only verified hard failures; abstain on critical unknown, stale or unsupported evidence. This gate is independent of market momentum.
2. **Observe** — collect causal market/curve state while no entry is permitted. Never use future events, future session statistics or disconnected reserve paths.
3. **Classify state** — deterministic, interpretable evidence labels: organic expansion, concentrated impulse, absorption/reclaim, distribution, exhaustion, or unknown. Labels are descriptive until a test proves incremental utility.
4. **Evaluate entry** — compare conservative expected net opportunity against all-in entry/exit costs, downside tail and uncertainty. Enter only when every mandatory gate passes and the pre-registered lower-confidence utility hurdle is positive. Otherwise monitor or abstain.
5. **Size** — cap stake by risk budget, executable depth, exit impact, volatility, fixed-fee floor, uncertainty and portfolio exposure. No signal overrides a binding risk constraint.
6. **Manage position** — reassess after each valid executable event. Recompute thesis validity, executable liquidation value, continuation value, adverse gap risk, flow/creator deterioration and available exit depth.
7. **Exit** — exit at the earliest valid event when conservative continuation utility falls below the net executable value of exiting now, or a verified emergency condition invalidates holding. Do not use a fixed hold timer, fixed maximum hold, or forced time exit.
8. **Portfolio controller** — reserve capacity for unresolved positions; enforce concurrent-position, correlated-exposure and session-risk limits.
9. **Decision ledger** — preserve every enter, wait, abstain, reject, resize and exit decision with a reconstructable as-of snapshot.

“Dynamic” means the deterministic policy recomputes from new eligible evidence. It does not mean AI decision-making, opaque predictions, self-learning, or changing thresholds during a replay.

## 4. Candidate hypotheses — not yet rules

| ID | Hypothesis | Current status | Required test |
|---|---|---|---|
| H1 | Declared launch-creator net selling may help identify downside severity even if it does not identify winners. | Exploratory association only. | Test incremental lift over market-only baseline, with creator identity coverage and cold-start separated; measure false-rejection cost and portfolio net utility. |
| H2 | A combination of independent demand breadth, reserve depth and flow persistence may be more useful than any single impulse/volume feature. | Not established; component family alone was not significant. | Test a predeclared interaction on matched exact-chain entries; do not search arbitrary thresholds. |
| H3 | A valid absorption/reclaim state may improve entry opportunity only after sell pressure is absorbed and a higher low persists on the same reserve component. | Related pullback/reclaim and higher-low studies already exist; do not repeat them without identifying a genuinely new unanswered question. | First map prior studies and identify what exact failure/coverage issue remains. |
| H4 | A state-dependent exit-now versus continuation rule may reduce avoidable giveback and catastrophic gaps without a timer. | Not validated. | Paired replay on identical fixed entries; compare every valid exit event and actual next-successor fill, with fee/slippage/delay stress and unresolved accounting. |
| H5 | Dynamic size constrained by depth, tail risk, fee floor and correlated exposure may improve portfolio survival even without improving per-trade signal accuracy. | Components exist, full integrated portfolio replay remains incomplete. | Full concurrent-position replay; unresolved positions retain reserved risk and capital. |

No hypothesis is promoted because of a descriptive correlation or a positive resolved-only mean.

## 5. Experiment contract

Every candidate strategy comparison must:

- Use identical launch universes and matched entry candidates when comparing exits.
- Keep no-entry abstentions, rejected candidates, failed quotes, unresolved positions and missing-data cohorts in the denominator.
- Never label an unresolved path as a win, loss, flat return, or zero.
- Use only causal, point-in-time features and prior-session normalizers.
- Preserve exact reserve-chain components; never stitch disconnected paths.
- Distinguish observed chain order from local receipt timestamps and unknown intra-slot order.
- Include event-specific protocol/creator fees; disclose network-fee proxies; stress slippage, price impact, inclusion delay and failed exits.
- Report whole-cohort accounting, resolved outcomes, unresolved rate, per-session stability, net portfolio return, drawdown, tail loss, capacity and confidence intervals.
- Compare against the current baseline and simple non-adaptive comparators.
- Correct for multiple testing and record every experiment to prevent duplicate hypothesis searches.
- Freeze all definitions, features, costs, thresholds and metrics before requesting any independent holdout.
- Keep Session 6 sealed until the user reviews and approves the applicable protocol.

## 5A. P0 inventory completed

The strategy-critical module and five-session data-coverage inventory is recorded in [Dynamic Strategy P0 Inventory](DYNAMIC_STRATEGY_P0_INVENTORY_2026-12-28.md). It maps reusable code, marks previously tested hypotheses to prevent repetition, records the material execution/coverage gaps, and identifies the next unanswered question as whole-portfolio joint-policy utility rather than another isolated threshold grid.

## 6. Immediate implementation order

**S0 — Finish P0 inventory/coverage audit.** Reuse existing artifacts. Map each existing script, feature, report and test to the hypotheses above. Identify duplicates and the highest-value unanswered question. No collection, backfill or workflow dispatch.

**S1 — Canonical decision/state contract.** Define versioned input/output schemas and reason codes for integrity gate, observe, regime state, entry evaluation, sizing, position management, exit and portfolio controller. Add point-in-time and provenance tests.

**S2 — Implement the deterministic policy skeleton.** Reuse `dynamic_first10_features.py`, `dynamic_regime_experts.py`, `dynamic_walkforward.py`, `dynamic-exit-replay.py` and existing portfolio-risk components. Do not create parallel feature builders or duplicate existing tests. Keep all thresholds marked uncalibrated until a pre-registered test supports them.

**S3 — Run one development-only paired experiment.** Select the highest-value untested question after S0. Keep the entry cohort fixed for exit experiments. No Session 6 access.

**S4 — Publish a candidate card.** Each candidate must include exact rules, feature availability, gates, costs, expected failure modes, cohort accounting, session stability and a clear promote/reject/inconclusive decision.

## 7. Promotion standard

A strategy is not accepted because it produces trades or a high win rate. It must demonstrate repeatable positive net portfolio expectancy after realistic costs, bounded tail loss and drawdown, sufficiently low unresolved execution risk, and incremental out-of-sample value across independent sessions and regimes. If evidence is insufficient, the correct output remains abstain.

No live signing, wallet changes, production deployment, new RPC collection, historical backfill or Session 6 access is authorized by this charter.


## 8. First implementation checkpoint — deterministic decision contract

Added `analysis/dynamic_strategy_contract.py` and `tests/test_dynamic_strategy_contract.py`.

The contract currently:
- accepts the existing security policy's exact `eligible_for_strategy_screen` status; reject and unknown remain separate fail-closed outcomes;
- requires sellability, complete execution-cost status, known regime and available portfolio capacity before an entry can be considered;
- permits entry only when an upstream, explicitly computed conservative net-utility lower bound is strictly positive; zero/non-positive utility monitors rather than enters;
- compares executable exit-now net value with conservative continuation utility; exits when continuation is lower, otherwise holds;
- requires an executable quote for emergency exit and reports abstention if that quote is unavailable;
- validates point-in-time feature timestamps, chain-component/position provenance and decision reason codes.

This is a policy skeleton, not a complete strategy: it does not compute the utility bound, infer a profitable regime, set thresholds, create quotes or submit transactions. It contains no elapsed-time or maximum-hold exit. It is now wired into the walk-forward evaluator through a fail-closed adapter. The legacy TP/SL expert-ledger utility is kept as a diagnostic and is never promoted to entry net utility. Archived snapshots without explicit security, sellability, execution-cost, capacity and independent utility context abstain by design. See [Walk-forward Strategy Adapter](DYNAMIC_STRATEGY_WALKFORWARD_ADAPTER_2026-12-28.md).

### Validation

- Initial run exposed a mismatched test fixture (`eligible` versus the real security policy's `eligible_for_strategy_screen`). The fixture was corrected; policy behavior was not weakened.
- Latest full repository validation: 341 tests passed, 5 skipped.
- Dedicated security evidence contract/schema suite: 73 tests passed.
- PR validation passed. Historical Run13 replay/collection steps were skipped.
- PR fixture workflows downloaded/re-decoded existing artifacts; RPC capture/history steps were skipped. No new RPC request was made.
