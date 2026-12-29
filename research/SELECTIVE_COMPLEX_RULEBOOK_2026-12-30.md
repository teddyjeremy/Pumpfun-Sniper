# Selective complex rulebook — 2026-12-30

**Status:** deterministic research policy proposal; not a validated profitable strategy and not live-trading authorization.  
**Scope:** a small shortlist of exceptional Pump.fun bonding-curve opportunities, not broad all-coin coverage.  
**Inputs:** existing integrated strategy contracts and archived Session 5 / Run 13 evidence. No new data collection, threshold sweep, model fitting, or online learning.

## 1. Decision objective

The policy is deliberately selective. It should produce a short list of candidates worth inspecting or replaying, and abstain on the rest. It is not required to produce a fixed number of trades. A candidate is not an entry until every safety, causal, quote, cost, and portfolio gate passes.

The policy has three distinct outputs:

- **REJECT:** an observed hard disqualifier is present.
- **WATCH:** basic eligibility is met and one setup family is forming, but confirmation is incomplete.
- **ABSTAIN:** required evidence is missing, stale, contradictory, or not point-in-time safe.
- **ENTER_READY:** reserved for a future independently validated policy with approved net-utility and execution evidence. Current approval registries are empty, so this rulebook cannot emit an authorized entry.

## 2. Gate 0 — narrow launch universe

A launch is considered only when all of the following are true:

1. Exact Pump.fun mint and launch identity are known.
2. Entry age is no more than 300 seconds. Tokens older than 10 minutes are never considered; the stricter five-minute entry ceiling governs.
3. Market-cap estimate is between $5,000 and $10,000, with its SOL/USD conversion source and timestamp recorded.
4. A configured minimum volume requirement is met using a documented time window and quote conversion. Missing volume is UNKNOWN, not zero. The existing policy must not silently pass a candidate while the minimum volume is unconfigured.
5. The token is still on a verified Pump.fun bonding curve, or a migrated venue has its own independently verified pool, liquidity, fee, and quote adapter. Do not join curve and migrated-pool states as one continuous price series.
6. The intended quote asset and route are explicitly identified. Non-SOL quote assets are not converted or labelled as SOL without a valid conversion source.

These are eligibility constraints, not evidence of a trading edge.

## 3. Gate 1 — evidence integrity and safety (hard gates)

Reject or abstain unless all required evidence is bound to the exact mint and decision:

- Market, wallet, creator, security and quote evidence use the same mint and a decision-time cutoff.
- Every observed slot is at or before the decision slot. Same-slot cross-signature order is UNKNOWN unless the source proves order.
- Reserve chain is continuous across the candidate window; duplicate/conflicting events, gaps, decoder mismatch, or unexplained reserve discontinuity block entry.
- Creator identity is derived from launch creator and transaction signer/fee-payer evidence with role separation. Never use the mutable TradeEvent creator field alone to classify external sellers.
- Security evidence is historical and point-in-time. Current-state fixtures cannot prove launch-time safety.
- Mint/freeze authorities, token extensions, curve/pool identity, liquidity control, and sellability are individually represented. Unknown sellability blocks entry.
- A fresh size-specific buy quote and independently supported sell quote exist. A buy quote alone does not prove the token can be sold.
- Protocol and creator fee schedule is taken from the relevant observation; never assume one universal fee pair.
- Network and priority fee evidence, slippage/impact, latency, failed-attempt cost, and no-fill uncertainty are included in conservative net utility.

Known heuristic wallet labels (bot, sniper, insider, bundle, common owner) are never treated as ground truth. Funding links and timing clusters are relationship evidence with confidence, not proof of common ownership.

## 4. Gate 2 — setup family A: pressure-led continuation

**Purpose:** identify a strong initiating buy relative to available curve depth, then demand evidence that the move is not a single-wallet spike.

### A1. Initial pressure state

All must be observed at the decision point:

- Cumulative external net SOL flow is positive.
- External net SOL flow divided by post-event virtual SOL reserve is positive and is reported in its raw numerator/denominator as well as normalized form.
- The recent-five external-event window has positive net SOL flow and more buys than sells.
- Buy-side reserve impact is positive and sell-side depth pressure is not worsening.
- The reserve price has not already made an excessive extension relative to the launch's causal volatility baseline. If the volatility baseline is missing, do not invent a fixed percent extension threshold; mark the chase check UNKNOWN.

**2% pressure note:** the earlier (external\_net\_SOL / post\_event\_virtual\_SOL\_reserve > 0.02) cohort was positive on Run 13 reserve marks, but the cutoff was selected after inspecting Run 13 and the outcome was not executable PnL. Keep 2% as a named exploratory reference, not an approved production threshold. It cannot independently trigger a candidate.

### A2. Follow-through confirmation

The initiating buy is not enough. Require a later, strictly ordered external event/state after the initiating pressure state:

- External net flow remains positive over the updated causal event window.
- The later state does not depend on the same-slot ordering ambiguity.
- Price/reserve response does not deteriorate while net buying continues.
- A second independent source of demand is useful corroboration, but do not require a raw minimum of two buyers or low top-buyer concentration as a universal gate. The tested breadth + low-concentration overlay reduced the Run 13 cohort to six and had negative mean reserve marks.
- If the initiator stops buying and demand collapses, downgrade to WATCH/REJECT rather than chase the old signal.

This family is **PROVISIONAL**. Buy-dominant positive-flow states were the least adverse of the three event-state proxies tested, but medians remained negative and positive rates stayed below 45% at +5/+10 chain positions in both samples.

## 5. Gate 3 — setup family B: post-sell absorption

**Purpose:** consider a controlled entry only after a measurable supply burst has been absorbed and the post-sell structure is holding.

Require all evidence to be complete and time-ordered:

1. A verified external or creator sell burst is measured relative to pre-event reserve depth.
2. The post-sell low is established on the exact reserve chain.
3. The low holds through subsequent ordered observations; no same-slot inference.
4. Follow-on buying offsets the sell burst, rather than merely producing a positive cumulative flow number.
5. Price response per unit of net buying improves after the sell burst.
6. Seller acceleration is non-positive and external demand persists after the initiating buyer/cluster stops.
7. Creator-attributed flow is separated from external flow using corrected identity rules.
8. A fresh executable quote exists after the confirmation state.

Do **not** enter simply because creator selling occurred, because the creator's cumulative sell crossed positive, or because one or two later external flow changes were buys. Matched creator-sell analysis found that waiting past the crossing avoided the immediate creator-sell impact but did not create positive median successor economics; even buy→buy follow-through remained negative on median in both sessions.

This family is **PROVISIONAL / currently data-incomplete**. It must remain UNKNOWN when absorption ratio, post-sell low, price-response efficiency, or post-initiator flow cannot be measured.

## 6. Gate 4 — setup family C: pullback and reclaim

**Purpose:** avoid buying an extended impulse and require an actual structural reclaim.

Require:

- A prior impulse was confirmed before the pullback.
- Pullback depth is measured relative to a causal volatility/depth baseline, not a hard-coded percentage.
- The prior structural low holds.
- A reclaim is observed on a later ordered reserve state.
- External net flow re-accelerates after the reclaim.
- The signal remains fresh at quote time.

A negative spot-price change with positive recent-five flow is not proof of a pullback/reclaim. That proxy cohort was small, and its later medians remained negative in Run 13. Do not promote the family until the actual pullback and reclaim sequence is represented in the source data.

This family is **PROVISIONAL / currently data-incomplete**.

## 7. Gate 5 — creator and wallet intelligence overlay

Wallet intelligence is a risk/context overlay, not a standalone buy signal.

### Positive context (corroboration only)

- Point-in-time wallet history is available strictly before the decision slot.
- Repeat participation is observed across prior launches without using future wallet activity.
- Wallets have prior behaviour consistent with the current setup family, if sample support is sufficient.
- Creator, fee payer, funder, and trader roles are separately resolved.
- Cross-mint activity and funding-network evidence have explicit coverage and confidence.

### Negative context (risk escalation)

- Creator net selling is rising relative to reserve depth.
- A known set of early wallets is distributing into the candidate's buying pressure.
- A concentrated initiating wallet stops buying and no independent follow-through appears.
- Prior wallet history indicates rapid distribution after similar launches.
- Funding/creator links suggest correlated exposure; uncertain links are treated as sensitivity, not proven identity.

No wallet rank, sniper label, bot label, top-buyer share, creator-sell count, or funding graph alone may create an ENTER or hard veto. Require direct evidence and an independently tested incremental benefit before turning any into a binary rule.

## 8. Gate 6 — execution economics and candidate ranking

For every WATCH candidate, compute the intended stake's full round-trip economics:

[
U_{net}=V_{sell,conservative}-C_{buy}-C_{sell}-F_{network}-F_{priority}-C_{rent}-C_{failure}-C_{latency}
]

Use size-specific buy and sell quotes, actual protocol/creator fee schedule, adverse slippage/impact, quote-to-submit delay, transaction failure and no-fill probability. The cost model must not infer priority fees from transaction fees or assume a constant fee from a different slot.

Candidate ordering is lexicographic, not a hand-weighted score:

1. Complete safety and data-integrity evidence.
2. Complete executable quote and sellability evidence.
3. Positive conservative net-utility lower bound.
4. Strongest causal setup confirmation (A, B or C).
5. Lower creator/distribution risk.
6. Better point-in-time wallet corroboration and broader independent demand.
7. Lower size-specific impact and correlated portfolio exposure.

If two candidates are indistinguishable, prefer the one with better evidence coverage and lower tail risk. If no candidate passes, take no trade. The current utility estimator registry is empty, so no positive lower bound is currently approved.

## 9. Exit and position management

Do not impose a fixed maximum holding timer. Hold while the original thesis remains valid and executable continuation is not inferior to exiting.

Exit precedence:

1. Verified security, sellability, venue, or route emergency.
2. Structural invalidation: exact post-entry swing low breaks and persistent sell pressure confirms the break.
3. Entry-thesis invalidation: for the frozen research baseline, the first later same-component state with exactly five ordered external events and non-positive external net SOL flow is an exit *candidate*.
4. For absorption entries, absorption fails or renewed supply breaks the recovered structure.
5. For reclaim entries, the reclaimed level fails with renewed sell pressure.
6. Otherwise HOLD and continue observing.

A flow-exhaustion trigger is not a fill. Require a fresh position-bound sell quote and separate fill evidence. Do not assume the next reserve state is executable. If quote/fill evidence is absent, record EXIT_BLOCKED/UNRESOLVED and keep exposure open in the research ledger. Do not force-close at archive end.

No fixed stop, take-profit, trailing percentage, two-sell requirement, or continuation-value estimator is promoted by the current evidence. Those variants were mixed, negative, or inadequately supported in prior replay.

## 10. Candidate selection protocol — small number of coins

This is the operational change that prevents another all-coin sweep:

1. Apply Gate 0 and Gate 1 to the available archive.
2. Keep only the **first qualifying decision state per mint per setup family**. Do not create hundreds of near-duplicate states for the same coin.
3. Rank only the resulting small shortlist using Gates 2–6. Do not relax gates to fill a quota.
4. Produce a compact dossier for each shortlisted mint: launch timeline, reserve/flow path, initiator and follow-through, creator sells, wallet as-of evidence, security evidence, quotes/costs, setup pass/fail/unknown reasons, and exit path.
5. Select a few strongest candidates and a few closest near-misses. Reconstruct each deeply. Keep future outcome fields out of selection.
6. Evaluate their complete paths, including unresolved and failed execution cases. A candidate cannot be removed because its later outcome was inconvenient.
7. Freeze the rulebook before opening the next sealed chronological session. Do not tune on Session 6 or relabel Run 13 as untouched holdout.

This is a candidate dossier process, not a claim that the current archives already identify a profitable shortlist.

## 11. Explicit no-repeat decisions

Do not repeat these as standalone strategy experiments:

- First external buy or first-buy timing.
- Simple buyer-count / breadth / concentration thresholds.
- Creator sell count or creator crossing alone.
- Generic positive net flow without depth and follow-through.
- Slight threshold variations of the same impulse/pullback/reclaim rules.
- Fixed stop/trailing/profit-lock grids.
- Continuation-value exits using the current under-supported wallet-augmented estimator.
- Broad average-return comparisons across all coins.

## 12. Status and next implementation work

| Rule block | Status | Action |
|---|---|---|
| Five-minute age, $5k–$10k market-cap candidate eligibility | Existing contract; volume configuration incomplete | Preserve; fail closed on missing volume |
| Exact mint/slot/chain integrity and creator attribution | Existing contracts/audits | Reuse; enforce consistently |
| Pressure-led continuation | Provisional | Use as shortlist hypothesis only; do not authorize |
| Post-sell absorption | Provisional; required fields incomplete | Keep UNKNOWN until measured |
| Pullback/reclaim | Provisional; source coverage incomplete | Keep UNKNOWN until measured |
| Wallet/creator overlay | Context only | No standalone ranking/veto |
| Historical security and sellability | Provider evidence incomplete | Hard abstention |
| Full execution costs and conservative utility | Approval registry empty | Hard abstention |
| Dynamic exit | Research baseline only | Require fresh quote and fill evidence |
| Live trading/signing | Not in scope | Disabled |

**Immediate next implementation task:** build one deterministic shortlist/dossier runner on top of the existing integrated strategy and source adapters. It must accept the existing paired archives, select the earliest eligible state per mint/family, emit only the few highest-evidence candidates plus near-misses, and preserve all exclusion/abstention reasons. It must not create a new strategy facade, new archive adapter, another exit engine, or a broad threshold sweep.

**Bottom line:** the policy is a multi-gate pressure/absorption/reclaim strategy with creator and wallet context, hard safety and execution gates, and event-driven exits. It is the most defensible complex rule architecture from the evidence so far, but it is not yet a proven favourable expectancy strategy. ENTER remains disabled until independent execution-aware evidence supports it.
