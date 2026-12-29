# Integrated policy implementation v1 — 2026-12-29

## What is now wired

The canonical implementation entry point is `analysis/integrated_rule_strategy.py`. It composes existing, separately tested components instead of duplicating them:

- `dynamic_strategy_market_snapshot.py`: point-in-time launch age, market-cap, volume, quote-asset, reserve and feature-coverage validation.
- `dynamic_strategy_wallet_asof.py` + `dynamic_strategy_contract.py`: strictly prior-slot wallet/creator context and point-in-time snapshot validation.
- `dynamic_regime_experts.py` + `dynamic_regime_adaptation.py`: causal robust-normalized regime inference, explicit UNKNOWN, and transparent structural expert weights.
- `dynamic_strategy_evidence_gate.py`: same-mint/same-time security, execution, portfolio and independent utility evidence gates.
- `dynamic_strategy_execution_cost_evidence.py`, `dynamic_strategy_utility.py`, `dynamic_strategy_gross_edge.py`: execution cost and conservative net-utility research components.
- `security_policy_v1.py`: fail-closed token, authority, extension, metadata, curve, migration, liquidity and sellability checks.
- `dynamic_strategy_portfolio_reservations.py` and position-event evidence modules: reservation and lifecycle evidence.
- `integrated_rule_strategy.py`: single entry facade and position-bound flow-exhaustion exit trigger.

## Single entry call

Call `evaluate_integrated_entry(...)` with:
- current market snapshot;
- point-in-time wallet intelligence snapshot;
- causal robust z-feature vector;
- supplemental entry-family evidence;
- typed security, execution and portfolio evidence envelopes;
- independent utility evidence;
- mint, decision time, slot and configured minimum volume.

The function:
1. validates market and wallet evidence;
2. infers regime with explicit UNKNOWN;
3. evaluates three distinct entry families;
4. calls the existing selective evidence gate only when a family is confirmed;
5. records regime, family pass/unknown state and gate reasons.

### Entry family definitions

**Impulse continuation** requires complete point-in-time evidence for positive normalized external net flow, positive price response, and more buys than sells in the recent five-event window. Its structural confirmation requires positive causal z-evidence for net-buy depth, buy acceleration and price impact, with sell-depth z non-positive. Unique-buyer-rate and effective-buyer z-scores, raw buyer count and top-buyer share are contextual diagnostics, not universal hard gates: the pressure-candidate cohort was overwhelmingly single-buyer/concentrated, and adding a two-buyer/low-concentration gate reduced the cohort while worsening observed proxy outcomes. This does not prove concentrated launches are safe or profitable; concentration remains a manipulation and risk diagnostic, and the impulse family still cannot bypass security, executable economics or portfolio gates.

**Post-sell absorption** requires a complete supplemental envelope proving a sell burst relative to depth, absorption ratio at least 1, post-sell low held, improved price-response efficiency, seller acceleration no longer positive, persistent flow after the initiating buyer stops, and a fresh signal.

**Pullback/reclaim** requires a prior impulse, volatility-bounded pullback, held structure low, confirmed reclaim, renewed flow acceleration and a fresh signal.

A family condition is a candidate-generation rule only. It does not override hard gates or independently establish positive expectancy. Supplemental features must be point-in-time, same-mint and provenance-bound.

## Single exit call

Call `evaluate_integrated_exit(...)` with open-position identity, current time/slot, position-bound flow-exhaustion evidence, fresh exit quote evidence and continuation utility evidence.

The frozen flow exit candidate requires:
- exactly five external TradeEvents;
- verified event ordering and same exact reserve-chain component as entry;
- current window strictly after entry;
- complete creator attribution;
- continuous reserve chain;
- non-positive external net SOL flow.

A verified emergency or flow-exhaustion signal plus a fresh position-bound quote produces `exit_candidate`, not a fabricated fill. A separate successor quote/fill event must confirm the close. Without a trigger, the existing continuation-value gate remains authoritative and requires independent approval. There is no fixed maximum holding time.

## Important limitations (intentional)

- `APPROVED_NET_UTILITY_ESTIMATORS` remains empty by default. This prevents a research-only model or hand-authored positive score from authorizing ENTER. The new facade does not bypass this.
- Regime expert weights are transparent structural priors, not calibrated probabilities or profitability proof.
- The market snapshot currently has a configured $5k–$10k candidate band and 5-minute age limit; the volume minimum must be explicitly supplied from a pre-registered training-only calibration.
- Wallet profiles are point-in-time evidence. Their incremental predictive value is not yet proven.
- Absorption and pullback supplemental feature builders must be connected to complete causal event/chain evidence before those families can pass on real archives.
- Current quote/fill/portfolio provider registries remain unapproved. All outputs remain research/paper decisions.
- No live signing, real-money trading, production deployment or self-modifying policy is enabled.

## Batch replay interface

`analysis/integrated_rule_strategy_batch.py` reads one decision envelope per JSONL row and writes:
- one immutable decision trace per input row (same decision ID/mint/time, policy decision, regime/family diagnostics and reason codes);
- a summary of total records, action counts and most common abstention/rejection reasons.

Example:

```bash
python analysis/integrated_rule_strategy_batch.py \
  --input artifacts/integrated/decision-inputs.jsonl \
  --output artifacts/integrated/decisions.jsonl \
  --summary artifacts/integrated/summary.json
```

The input envelope is intentionally explicit; the runner will not fabricate missing wallet, security, quote, fee or portfolio evidence. Each input row must include the required point-in-time snapshots and typed evidence fields documented in the function signatures. Entry rows use `decision_type: "entry"`; position rows use `decision_type: "exit"`. Unknown decision types are recorded as ABSTAIN.

## Tests added

`tests/test_integrated_rule_strategy.py` covers:
- impulse family agreement across flow, price, breadth and causal z-features;
- missing features remain UNKNOWN;
- absorption and pullback/reclaim require all confirmations;
- flow exit requires exact five-event ordering, same chain component and creator attribution;
- integrated entry cannot bypass the empty independent-estimator approval registry.

The main validation workflow now includes the new module in `py_compile` and automatically discovers the test file through `unittest discover -s tests`.

## Archive readiness audit (2026-12-29)

`analysis/integrated_archive_readiness_audit.py` now joins each paired causal decision to its strict-slot wallet context by decision ID and writes one evidence-availability record per decision. It measures whether the existing archive can satisfy the integrated policy's versioned market snapshot, wallet snapshot, causal z-feature, supplemental family, typed security/execution/portfolio and utility contracts.

This is intentionally not an adapter that fabricates policy inputs. Paired reserve-chain features are not treated as USD market cap/volume or a complete market snapshot; strict-slot wallet context is not relabelled as the v1 wallet contract. Missing evidence remains missing. The output records `historical_policy_decisions_performed: false` and `decision_authorization: not_evaluated`.

The paired Session5/Run13 workflow now runs this audit immediately after constructing each wallet context and includes the readiness files in the existing dataset artifacts. Tests cover missingness, wallet-context matching, schema mismatch and duplicate decision IDs. The general validation workflow compiles the new module and discovers its tests.

## Next execution step

The facade and deterministic batch adapter are implemented. The remaining critical engineering work is to build versioned point-in-time market and wallet snapshot adapters from the actual collector schemas, with explicit provenance and missingness, then connect them to the facade without fabricating USD market cap/volume or wallet relationship fields. Replay only on an untouched holdout after the adapters and policy version are frozen; report every candidate, reject, abstention and unresolved path. Do not tune family thresholds on the same archive used to report confirmation.


## Per-launch wallet intelligence outcome report

Added `analysis/dynamic_strategy_wallet_intelligence_report.py` and wired it into the paired Session5 and Run13 archive workflow. It joins the frozen earliest-position pressure cohort to strict-lower-slot wallet context and the existing event-driven exit replay, then writes a single JSON report with per-mint records and cohort summaries.

The report exposes, side by side:
- reserve-normalized cumulative external net SOL flow and the frozen >0.02 exploratory candidate label;
- buyer count, top-buyer share, recent five-event flow and reserve price response;
- wallet prior-history coverage, cross-mint prior-history coverage, multi-mint participation, sell-heavy prior cross-mint activity, and concentration of indexed prior wallet volume;
- creator prior-launch count and prior other-mint activity;
- first-successor and dynamic-exit proxy outcomes, resolution status and states-to-exit.

It deliberately does **not** convert these wallet descriptors into a good-wallet score or hard entry filter. The historical experiments have not established that wallet-history cohorts improve net expectancy. Missing history remains unknown; no archive observation is not proof a wallet is new. The report is descriptive and preserves the known reserve-quote / network-fee limitations.

The prior readiness-audit CI failure was a contradictory test assertion: its fixture explicitly supplied `market_cap_usd`, while the test expected that field to be missing. The assertion is corrected to require the supplied field to be present. This is a fixture correction, not evidence that the integrated policy has been replayed.

**Execution status:** the report is now wired into the workflow, but no new Session5/Run13 report artifact has been generated in this continuation. The workflow is `workflow_dispatch` only; the available GitHub connection here can read and commit repository files but does not expose a workflow-dispatch action. Do not treat the new report as run or its outputs as known until the workflow is manually dispatched and its artifacts inspected.


## Source-field coverage audit (PR #54)

The archive readiness audit now reports non-null raw source feature and wallet-context field counts, plus each decision's available source fields. This is separate from strict `market_snapshot_v1` and `wallet_snapshot_v1` contract completeness: raw field presence does not silently satisfy a typed contract. Use these counts to define explicit adapters and identify genuinely unavailable fields. The merge passed pull-request validation; the main-branch push validation is tracked separately and must complete before the change is considered fully validated on `main`.
