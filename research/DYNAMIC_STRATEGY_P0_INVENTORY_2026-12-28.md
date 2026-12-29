# Dynamic strategy P0 inventory and evidence coverage — 2026-12-28

**Status:** P0 desk audit from already archived reports and source files; no data collection or replay was triggered.
**Session 6:** Sealed and not accessed.
**Strategy status:** Research has started; no entry, exit or sizing rule is promoted.

## 1. Existing reusable implementation — avoid duplicate modules

| Capability | Existing source | Current role / limitation |
|---|---|---|
| Causal first-10s features | `analysis/dynamic_first10_features.py` | Builds 500ms receipt-time snapshots; separates launch creator and TradeEvent creator; uses only prior observed events. Receipt time is not chain execution time. |
| Causal robust normalization | `analysis/dynamic-regime-adaptation.py` | Prior/local robust normalization and regime/utility helpers. Must preserve prior-only fit and unknown states. |
| Interpretable regime experts | `analysis/dynamic_regime_experts.py` | Explicit structural weights for accumulation, organic expansion, whale impulse, second wave, exhaustion and distribution. Weights are hypotheses, not calibrated profitable coefficients. |
| Walk-forward policy evaluator | `analysis/dynamic_walkforward.py` | Chronological session processing, prior-only normalization and outcome ledger. Existing five-session run abstained on every snapshot. |
| Matched event-driven exit replay | `analysis/dynamic-exit-replay.py` | Keeps entries matched across exit policies; trigger at chain state and fill at next eligible successor. Contains many previously tested trailing, exhaustion, invalidation and protective-boundary variants. |
| Exact reserve-chain reconstruction | `analysis/reserve-transition-reconstruct.py` and `analysis/strict-chain-curve-replay.py` | Uses linear connected reserve components; does not invent fills across gaps. |
| Entry feature-family evaluation | `analysis/entry_feature_family_walkforward.py` | Five prior-only feature families with within-session tests and multiple-testing correction. Diagnostic, not a trade selector. |
| Portfolio and risk controls | Existing helpers in `analysis/dynamic-exit-replay.py` and portfolio audits | Risk-budget sizing, fixed-fee floor, concurrent slots and session-risk reservation exist; integrated whole-cohort strategy replay remains incomplete. |
| Creator and wallet context | `analysis/build-creator-state-timeline.py`, `analysis/build-wallet-relationship-graph.py`, `analysis/build-wallet-history-index.py`, targeted history scripts | Useful point-in-time provenance; wallet graph and raw transaction details are partial. Do not infer common ownership from weak graph edges. |
| Security and eligibility | `analysis/security_fixture_decoder.py`, `analysis/security_policy_v1.py`, `analysis/security_evidence_builder.py` | Separate fail-closed security gate; current Run13 snapshot proves current-state account facts only, not historical launch-time security or sellability. |

Do not create another first-10 feature builder, regime scorer, reserve-chain mapper, generic trailing-stop script, creator-sell threshold audit or wallet-ranking study.

## 2. Existing experiments — status and no-repeat list

| Question already tested | Result | Disposition |
|---|---|---|
| First/second/third external buy and 2/4/6-slot waits | No stable improvement; all session/variant resolved-only means negative; many unresolved. | Keep first-buy comparator for matched research only. Do not repeat wait variants. |
| Market/curve, external-flow, participant, creator and chain-observability family scores | Only launch-creator net selling associated with continuous resolved return after correction; AUC 0.522 in the only evaluable session. | Creator feature remains context/downside hypothesis only. Do not turn the correlation into a threshold. |
| Creator sale size as earlier exit / slot release | Corrected post-entry portfolio replay showed no PnL or capacity benefit. Earlier positive claim was withdrawn. | Reject that exit rule. |
| Hard cap, volatility stop, thesis invalidation, trailing, flow exhaustion and combinations | No stable profitable policy; positive S5 resolved-only results for uncapped trailing/flow had 50% unresolved and no triggers in S4. | Do not rename or repeat these grids. |
| Wallet recurrence/ranking and graph patterns | No robust standalone predictive edge; incomplete raw history and identity uncertainty. | No wallet score as entry trigger or hard veto. |
| Dynamic five-session walk-forward | 26,212 snapshots; zero paper candidates in all tested fee/slippage configurations. | Do not weaken abstention gates to force trades. |
| Security snapshot | 8/8 contract-valid, all abstain; 8 pre-migration at observed slot, liquidity N/A, sellability unknown. | Security work continues separately; not an entry-performance signal. |

## 3. Data coverage constraints relevant to strategy

### Five-session parsed stream

- 24,422 TradeEvent rows and 23,282 distinct signatures.
- Signature, slot, outer/inner instruction indices and protocol/creator fee bps: 100% coverage.
- Transaction index and block time: 0%.
- Raw transaction metadata joins to 7,761 / 23,282 TradeEvent signatures (33.33%).
- Transaction-level fee and fee payer are present on all retained raw transaction rows, but the retained raw set is selective.
- Compute units and pre/post SOL balance arrays: 0%.
- Reserve reconstruction: 16,534 exact edges, 18,989 events in linked components, 4,656 isolated eligible events, 2,455 multi-event components, 7,926 same-slot cross-signature edges, zero receipt-time inversions on linked edges. This orders events only within their connected linear components; it does not establish global or intra-slot transaction order.

### Replay lifecycle

- Matched entry timing cohort: 1,318 candidate rows; 888 no-entry abstentions; 430 entry attempts; 121 resolved; 309 entered-unresolved.
- Session 4/5 dynamic-exit cohort: 127 entry candidates; S4 had 46 candidates with no post-entry chain states and only 24 with any later-slot successor; S5 had 54 with at least three post-entry states.
- Unresolved positions remain unresolved; resolved-only means are not whole-cohort expectancy.
- Existing network fee assumption of 65,000 lamports per side is a proxy, not measured historical fee for every trade.
- Reserve-based constant-product quotes are approximations, not official Pump SDK quotes or signed fills.

## 4. Highest-value unanswered strategy question

The next candidate is **not another fixed entry timestamp, buy-count, creator-sell threshold, trailing-stop or flow-exhaustion grid**.

The highest-value unanswered question is whether a causal, deterministic *joint policy* can improve whole-portfolio net utility by combining:

1. strict independent integrity/sellability gates;
2. causal market-state and regime evidence with explicit coverage/unknown state;
3. an entry utility hurdle after fee, depth, slippage and uncertainty penalties;
4. risk-budget and concurrent-position constraints;
5. event-driven exit-now versus continuation value, with next-valid-successor fills and no time-based forced exit.

This joint-policy question must be tested against the current baseline on the same candidate universe. The existing expert weights are structural priors and must not be treated as calibrated. The entry hurdle cannot be assigned a profitable numerical threshold until the experiment protocol, cost model and coverage are frozen.

A narrow secondary hypothesis is whether declared launch-creator net selling adds *loss-severity* information to a market-only risk estimate. The previous AUC result rules out treating it as a reliable winner classifier. It should be included only as an incremental/context test, not a stand-alone signal.

## 5. P0 exit criteria and immediate next implementation

P0 inventory is complete for the strategy-critical modules and five-session data coverage described above. Remaining code work should be integration, not more feature discovery.

Next:
1. Define the canonical decision event contract: as-of timestamp/slot, reserve-chain component/position, features and provenance, coverage, security gate, regime state, entry/exit utility components, portfolio constraints, decision and reason codes.
2. Add deterministic state transitions with fail-closed behavior. A missing security or sellability proof cannot be offset by a high market score.
3. Wire existing modules through adapters rather than duplicating them.
4. Build one whole-cohort development replay with all abstentions/unresolved cases and portfolio concurrency retained.
5. Only after the decision contract and replay are audited, select one falsifiable joint-policy experiment. Do not open Session 6 without the user's review and approval of a frozen confirmation protocol.

No RPC calls, new historical collection, backfill, Session 6 access, live signing or real-money execution occurred for this inventory.
