# Dynamic take-profit and stop-loss research specification — 2026-12-26

## Decision

The final paper-trading policy must not use a single fixed take-profit percentage or a single fixed stop-loss percentage. The historical +8% / -5% pair is retained only as a reproducible baseline label. It is not a proposed production rule.

Both exits are state-dependent and are recomputed from information observable at each decision point. The policy is long-only for the current Pump.fun replay work; a future short policy would need separate mechanics and evidence.

## 1. Dynamic stop-loss

The stop is a risk boundary, not a target price. At entry, initialize a maximum-loss budget using the executable quote, all known fees, adverse slippage assumptions, and a hard risk cap. Recompute the protective exit boundary after each newly observed, causally ordered reserve transition.

Inputs:
- Short-horizon realized volatility from consecutive valid reserve-chain prices.
- Executable sell depth / estimated price impact for the actual position size.
- Net external buy/sell flow and its acceleration over rolling event/slot windows.
- Buyer breadth, repeat-buyer persistence, and concentration.
- Creator-associated or historically risky participant selling, only when identity semantics are sufficiently resolved and the feature is point-in-time.
- Reserve-chain continuity and uncertainty. Missing or ambiguous chain segments must not be converted into synthetic prices.

Behaviour:
- Tighten the stop when volatility rises, executable depth deteriorates, sell pressure accelerates, buyer breadth collapses, or the entry thesis is invalidated.
- Do not widen the stop merely because price is approaching it, because the trade is losing, or to avoid realizing a loss.
- A volatility/depth stop may allow normal noise when depth is strong, but it must remain inside the hard loss budget after fees and realistic slippage.
- If the sell quote is no longer reliable or the reserve path is disconnected, mark the position as unpriceable/unresolved for research; do not pretend a stop was filled at a stale mark.
- Model stop execution using the next eligible observed chain state after the decision, not the same event that generated the signal. Include event-specific fees and adverse execution assumptions.

Candidate boundary families to compare:
1. Hard maximum-loss cap only (safety baseline).
2. Volatility-scaled stop, bounded by the hard cap.
3. Position-size / sell-depth impact stop, bounded by the hard cap.
4. Thesis-invalidation stop based on deterioration in the entry's causal flow conditions.
5. Combined volatility + depth + flow stop, bounded by the hard cap.

## 2. Dynamic take-profit and profit protection

There is no mandatory fixed upside target. The policy should allow a strong trade to continue while the evidence supporting continuation remains intact.

Inputs:
- Peak executable net liquidation value since entry, not merely last trade price.
- Giveback from that peak, scaled by current volatility and sell depth.
- Change in net external flow, buyer breadth, and buy/sell acceleration.
- Whether price progress is being achieved with expanding or shrinking participation.
- Evidence of absorption versus distribution, without assuming that one large trade proves intent.

Behaviour:
- Before meaningful profit exists, use thesis invalidation and the hard loss boundary; do not force a premature profit target.
- Once the trade has positive net profit after fees and execution costs, activate peak-relative profit protection.
- Let the permitted giveback expand modestly when flow remains strong and depth is healthy; tighten it when flow decays, sell pressure rises, or executable depth weakens.
- Exit when the dynamic giveback boundary is crossed on an executable chain state, or when a high-confidence flow-exhaustion / distribution condition invalidates continuation.
- Never calculate trailing protection from an unexecutable mid/mark price when the position's actual sell quote is materially worse.

Candidate take-profit families:
1. Peak-relative trailing exit with volatility/depth-scaled giveback.
2. Flow-exhaustion exit (buyer breadth/flow deterioration).
3. Distribution/absorption-failure exit.
4. Combined trailing + flow exit.
5. Partial profit-taking only as a separately tested variant; do not assume partial exits are beneficial after fees.

## 3. Dynamic exit state machine

Each position maintains:
- Entry quote, entry slot, entry event and entry thesis snapshot.
- Current executable net liquidation estimate and its data-quality status.
- Best observed executable net value since entry.
- Current volatility and depth estimates with sample counts.
- Flow/breadth state and its observation window.
- Current protective boundary and reason for the latest change.
- Hard maximum-loss boundary, which may never be relaxed.
- Exit trigger time/slot, decision event, execution event, fees, slippage and realized net outcome.

State transitions:
- `INITIAL_PROTECTION`: hard loss boundary active immediately.
- `THESIS_VALID`: continuation evidence remains sufficient; no fixed TP required.
- `PROFIT_PROTECTION`: positive net profit has occurred; peak-relative protection active.
- `THESIS_INVALIDATED`: causal entry conditions fail; submit a simulated exit at the next eligible state.
- `PROTECTIVE_EXIT`: hard cap or dynamic stop crossed.
- `TRAILING_EXIT`: peak giveback boundary crossed.
- `UNRESOLVED`: no trustworthy executable exit state is available. Keep this outcome separate; do not count it as a win, loss, or flat trade.

## 4. Causal and execution rules

- Compute features only from events that precede the decision event in the exact reserve chain. Do not use future events, full-launch summaries, or later wallet outcomes.
- A trigger observed on event N can only execute on a later eligible event, with the actual chain ordering and slot constraints respected.
- Never interpolate reserve gaps, carry stale prices forward as fills, or assume an exit can occur merely because a threshold was crossed in an unobserved interval.
- Use protocol + creator fee metadata from the execution event, plus separately itemized costs. Unknown fee components remain explicit assumptions.
- Run 50/100/200/300 bps adverse slippage per side as sensitivity, not as a claim that one is the true fill.
- Preserve missing-fee, ambiguous-chain, disconnected-path and unpriceable outcomes as distinct unresolved reasons.
- Apply the same entry candidates to every exit policy. This isolates exit quality from entry selection.
- Use identical entry size and costs initially. Dynamic sizing is a later, separate ablation.

## 5. Required matched replay matrix

On the same frozen entry candidates, compare:
- B0: historical fixed +8% / -5% baseline.
- S1: hard maximum-loss cap only.
- S2: volatility-scaled stop + hard cap.
- S3: depth/position-impact stop + hard cap.
- S4: thesis-invalidation stop + hard cap.
- T1: peak-relative trailing protection + hard cap.
- T2: flow-exhaustion take-profit + hard cap.
- T3: combined trailing + flow take-profit + hard cap.
- C1: combined dynamic stop and dynamic profit protection.

Report for every policy and slippage/fee setting:
- Number of common entry candidates, resolved exits and unresolved exits by reason.
- Net return distribution including all resolved trades, not only win rate.
- Median, mean, lower-tail outcomes, worst loss and maximum drawdown on chronological portfolio equity.
- Peak profit reached versus profit actually retained (giveback).
- Exit reason, time/slot held, and whether the exit was executable on a later chain state.
- Coverage and selection bias: resolved-only performance must never be presented as whole-cohort expectancy.
- Per-session results and leave-one-session-out stability; do not tune and validate on the same session.
- Ablations showing the incremental contribution of market, flow, participant and creator information.

## 6. Anti-overfit and promotion rules

- Freeze the policy definitions before running the five existing sessions.
- The five sessions may be used for development and comparative validation, but not repeated parameter tuning until a preferred result appears.
- Prefer small, interpretable rule families and broad parameter bands. Do not optimize one threshold to the best observed backtest.
- A dynamic policy is not promoted because it improves resolved-only mean, win rate, or one session. It must improve conservative net outcomes while retaining coverage and controlling the unresolved tail.
- Reserve the sixth genuinely later session as untouched confirmation after the policy and parameters are frozen.
- If no policy survives costs and session variation, record the negative result and continue researching entry quality/data coverage rather than loosening exits.

## 7. Current implementation status

As of 2026-12-26:
- Implemented: exact linear reserve-chain replay, hypothetical constant-product curve quotes, event-specific protocol + creator fee lookup, adverse slippage sensitivity, unresolved-path accounting.
- Baseline only: fixed +8% / -5% exit thresholds.
- Not yet implemented: dynamic stop updates, volatility/depth-aware stop boundaries, thesis invalidation, peak-relative trailing protection, flow-exhaustion exits, partial exits, chronological portfolio drawdown accounting.
- Therefore no dynamic exit family has been empirically evaluated or approved yet.

This document defines the experiment contract. It does not claim that dynamic exits are profitable or that the candidate signals are predictive.


## Addendum — adaptive trailing stop prototype (2026-12-26)

The replay now includes `adaptive_trailing_stop` and `adaptive_trailing_stop_v2`. Both maintain a monotonic peak-relative boundary, use the position's executable net liquidation mark, recent volatility, estimated sell impact for the actual token size and external flow deterioration, and retain the hard loss floor. V1 activates after a +2% peak with a 40% base giveback; v2 activates after +4% with a 35% base giveback.

The two-session test did not validate either variant. At 100 bps, pooled v2 resolved mean was -7.32% across 55 resolved entries, with 72 unresolved and a -52.58% worst resolved successor-state exit. The legacy pure trailing positive mean is dominated by unresolved paths. The stop is therefore research-only, not approved.

The next work is execution-gap and depth-constrained position-risk analysis, not more trailing-threshold tuning. See `research/ADAPTIVE_TRAILING_STOP_LOSS_EXPERIMENT_2026-12-26.md`.


## Addendum — portfolio-wide risk reservation and abstention (2026-12-26)

The replay's risk-budget mode now treats the configured percentage as a **portfolio-wide stress-loss budget**, divides it by the maximum number of simultaneous positions, and enforces a strict maximum of three open positions in the experiment. Unresolved positions keep their slots; exits release a slot only when the successor-state exit is observed strictly before a later entry slot. Same-slot candidate groups are admitted or abstained atomically because cross-mint transaction ordering is unavailable.

The sizing sensitivity used illustrative $1,000 equity, $5 maximum stake, 20 bps entry sell-impact cap, and 0.10%, 0.25%, 0.50% portfolio stress budgets. A 100% stake-loss assumption was the only tested stress assumption with no observed budget breaches in session 5; 25% and 50% assumptions were breached by losses reaching roughly 52–54% of stake.

Session 4 produced 3 unresolved positions and 70 abstentions, with no resolved exits due to missing post-entry coverage. Session 5 produced 43–44 resolved, 3 unresolved and 7–8 abstentions depending on budget. Session-5 resolved returns remained negative; the sizing mechanism limits exposure and does not create an edge.

See `research/PORTFOLIO_RISK_BUDGET_AND_ABSTENTION_EXPERIMENT_2026-12-26.md`. This remains research-only. The sixth session remains untouched.


## Addendum — historical recovery of a real open portfolio position

The first targeted Helius Parsed Events backfill expanded the earliest session-4 portfolio position from 2 to 32 continuous post-entry states. This changed it from unresolved to a hard-loss exit at approximately -69.44% net on the small risk-budget stake (about -$0.231 on a $0.333 stake). The -8% nominal hard stop had already been breached by the time the loss became observable. This is a concrete demonstration that dynamic trailing and hard stops are decision boundaries, not guaranteed fill limits.

The portfolio cap released the slot only after the observed successor-state exit and admitted one further candidate; three positions remain unresolved. The next historical backfill is focused on the next actually opened unresolved position. See `research/SESSION4_TARGETED_HISTORICAL_TRADEEVENT_BACKFILL_2026-12-26.md`.


## Addendum — recovered session-4 stop boundary versus observed gap

After backfilling three actually opened portfolio positions, the dynamic stop replay recorded the previous observed mark and the gap to the trigger mark:

- D6f: previous mark -7.83%, next trigger mark -69.91% (62.08 percentage-point gap); successor fill -69.44%.
- Dkfz: previous mark +360.60%, trailing boundary +351.75%, next trigger mark -10.25% (370.86 percentage-point gap); successor fill -10.48%.
- SqBri: trailing trigger +1.19% after +4.12% peak; successor fill -4.28%, 5.47 percentage points worse than trigger.

These are not merely stop-percentage calibration problems. They are state-observation and execution-gap problems. The trailing boundary can be crossed between observed states, and even when the trigger is observed, successor-state execution can give back the remaining gain. The next test must compare trigger-state executable quote, next eligible state, and delayed successor states without assuming the trigger quote is guaranteed.

The configured risk percentage is a maximum concurrent open stress budget, not a cumulative daily/session loss cap. A separate cumulative drawdown circuit breaker is required.


## Addendum — exact adaptive trailing-stop v2 rule and validation (2026-12-26)

### Current experimental rule

The stop is evaluated on **net executable liquidation return**, not gross token-price return. The mark includes the modeled sell fee, adverse slippage and round-trip network fee.

1. The initial hard-loss floor is -8% net. It is a decision boundary, not a guaranteed maximum loss.
2. Trailing protection activates only after the observed peak net executable return reaches +4%.
3. The v2 base giveback fraction is 35% of the peak. The initial candidate boundary is:

   `peak_net_pct - max(1.0 percentage point, peak_net_pct × giveback_fraction)`

4. The giveback fraction tightens as conditions deteriorate:
   - subtract up to 12 percentage points as recent net-mark volatility rises (2.5 points per volatility point, capped);
   - subtract 8 points when estimated exit impact is at least 1.5× entry impact, or 12 points at 2×;
   - subtract 10 points when the last-five-event external net flow is non-positive and at least two external sells occurred;
   - clamp the final fraction to 15–45%.
5. The boundary is monotonic: it can ratchet upward but never widen downward. It is never allowed below the -8% hard floor.
6. When an observed executable mark crosses a stop, the replay does **not** assume a fill at that mark. It sells at the next eligible exact reserve-chain successor. If that successor is missing, the position remains unresolved and keeps its portfolio slot.

The earlier v1 variant activates at +2% with a 40% base giveback. Both variants remain experimental; no parameter has been promoted as a live rule.

### What the recovered session-4 portfolio says

After eleven bounded historical backfill passes, the risk-budget-priority replay reports 12 resolved, 3 unresolved/open and 58 abstentions. Ten resolved exits were hard-loss-cap exits and two were adaptive-trailing exits; mean resolved net return was -18.94%. The three unresolved positions still reserve all three concurrent slots.

The separate cumulative session-loss budget replay (0.10% of an illustrative $1,000 account, 100% stake-loss stress, three maximum open positions) reports 13 resolved, 3 unresolved and 57 abstentions. All 13 resolved exits were hard-loss-cap exits; no trailing activation occurred at those smaller stakes. Realized net PnL was approximately -$0.41, with approximately $0.46 of terminal unresolved stake still unpriced. This is a risk-containment result, not a positive edge.

### Why the hard floor cannot be treated as a loss guarantee

Recovered paths show that the observed mark can jump across a stop before the next event is available, and the successor fill can be worse still. Examples include a -69.44% net exit after a nominal -8% hard-loss boundary was crossed between observations, and a +4.12% peak whose trailing trigger at +1.19% filled at -4.28%.

Therefore:
- keep the hard floor as a decision threshold, not a guaranteed loss cap;
- keep unresolved/unpriced exposure reserved;
- measure previous-mark-to-trigger gaps and trigger-to-fill gaps on every replay;
- retain a separate cumulative session-loss budget and concurrency cap;
- do not lower the +4% activation threshold or widen the giveback to improve these same sessions. Any threshold sensitivity must be evaluated on frozen entries and later untouched confirmation data.

### Code and tests

- `analysis/dynamic-exit-replay.py`: peak-relative adaptive boundary, volatility/depth/flow tightening, hard floor, next-successor execution.
- `tests/test_dynamic_exit_replay.py`: now tests activation threshold, peak-relative giveback, volatility/depth/sell-pressure tightening, monotonic ratchet and hard-floor behavior.
- Validation after these tests: [run 51978390219](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51978390219), successful.
- Session-4 historical backfill chain: [eleventh recovery run 51978607138](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51978607138).

The sixth session remains untouched. Research only; no live trading.


## Addendum — trailing-stop success case and execution-latency sensitivity (2026-12-26)

The thirteenth recovered session-4 position (`7y4wYK3n...`) is a clear example where adaptive trailing v2 protected a gain: peak net mark +17.95%, stop trigger +12.41%, boundary +13.49%, next eligible successor fill +9.34%. The trigger-to-fill gap was -3.07 percentage points. This is one successful trade, not evidence of positive portfolio expectancy: the concurrent-risk portfolio still had 14 resolved, 3 unresolved and 56 abstentions, with mean resolved net return -19.86%; 11 exits were hard-loss caps and 3 were trailing exits (two positive, one negative).

The cumulative session-risk configuration at smaller stake sizes had 14 resolved, 3 unresolved and 56 abstentions, mean resolved return -13.80%, all hard-loss exits, realized net PnL about -$0.42 and about $0.45 unresolved stake still unpriced. At these smaller sizes, the +4% trailing activation was never reached.

A new latency sensitivity skips 0–3 additional eligible exact-reserve successor states after a trigger. Session 4's 14 paired resolved trades improved by +0.71 to +4.20 pp on average as later states were used; session 5's paired resolved trades worsened by -2.39 to -4.67 pp. The sign reversal means no universal wait rule is justified. Delays also retain portfolio slots and increase abstentions. These are successor-count stress tests, not wall-clock latency estimates. Keep next eligible successor as the baseline until actual submission/confirmation latency is measured.

Full results: `research/DYNAMIC_STOP_EXECUTION_LATENCY_SENSITIVITY_2026-12-26.md`. Implementation: `--exit-delay-states` in `analysis/dynamic-exit-replay.py`; tests verify delayed fills, unresolved states and latest-mark preservation. The sixth session remains untouched.


## Addendum — fourteenth recovery and refreshed stop-latency results

The fourteenth recovery resolved `61CF7MHU...` after four new unique TradeEvents extended its reserve path to six post-entry states. It exited via the hard-loss cap at -9.84% under concurrent-risk sizing and -18.44% under cumulative session-risk sizing. The two percentages differ because stake size changes modeled fees and price impact.

The latest concurrent-risk portfolio now has 15 resolved, 3 unresolved and 55 abstentions; mean resolved net return -19.19%, with 12 hard-loss and 3 adaptive-trailing exits. The cumulative session-risk configuration has 15 resolved, 3 unresolved and 55 abstentions; mean resolved return -14.11%, all 15 exits hard-loss, realized net PnL about -$0.44, and about $0.44 unresolved stake still unpriced.

The session-4 latency report was refreshed on the fourteenth-recovery tape. On 15–16 paired resolved trades, skipping 1, 2 or 3 additional successor states changed mean net return by +0.26, +3.26 and +3.80 percentage points versus next-successor execution; the corresponding counts of better/worse delayed outcomes were 8/8, 9/6 and 8/7. Session 5 showed the opposite sign (-2.51, -2.39 and -4.67 pp). Do not promote a delayed-exit rule: the result is session-dependent and successor counts are not wall-clock latency.

See `research/DYNAMIC_STOP_EXECUTION_LATENCY_SENSITIVITY_2026-12-26.md`. Keep next eligible successor as baseline pending actual submission/confirmation timing data. No live trading; sixth session untouched.


## Addendum — trailing activation threshold comparison

The code contains two frozen variants for comparison: v1 activates at +2% net peak with a 40% base giveback; v2 activates at +4% with a 35% base giveback. Both use the same volatility/depth/flow tightening, monotonic ratchet and -8% hard floor.

- Session 4 concurrent-risk sizing: both variants generated 3 trailing exits; mean resolved net returns were -18.89% (v1) and -18.97% (v2), effectively no demonstrated difference. Under the smaller cumulative session-risk sizing, neither variant activated; all 16 resolved exits were hard-loss exits.
- Session 5 cumulative session-risk sizing: v1 generated 13 trailing exits and 40 hard-loss exits, mean resolved net -11.25% and realized net PnL -$0.615. v2 generated 10 trailing exits and 43 hard-loss exits, mean resolved net -11.32% and realized net PnL -$0.592.

The tiny mean-return difference and mixed dollar-PnL result do not justify selecting v1 or v2 as a profitable rule. Keep v2 as the conservative research default, retain v1 as a frozen comparison, and do not tune activation thresholds on these same sessions. Sixth-session confirmation remains untouched.
