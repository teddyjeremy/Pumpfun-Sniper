# Frozen Trader Rulebook for the Next 30-Minute Data Cohort
**Version:** 0.1  
**Date:** 2026-12-30  
**Repository:** `teddyjeremy/Pumpfun-Sniper`  
**Purpose:** Freeze a deterministic trader policy before collecting the next small, high-quality cohort. Replay it unchanged, record every decision, measure both losses and missed profitable opportunities, then make evidence-based revisions.

> This is a testable research policy, not a claim of profitability. It is deliberately a family-based trader: continuation, absorption, and pullback/reclaim are separate entry paths. Do not force every coin through one rigid conjunction.

---

## 1. What the trader is trying to do

Find a small number of newly launched Pump.fun coins where independent demand is creating executable upward movement, buy only when the curve can be entered and exited at the intended size, and leave when the reason for holding is no longer true.

The objective is **positive net executable PnL**, not a high win rate, not the largest reserve-marked move, and not a target number of trades.

The trader must answer four questions for every eligible mint:

1. Was there a valid entry signal at a time when the strategy could actually have acted?
2. Could the intended buy and sell have been executed after all fees, impact, priority costs and latency?
3. Did the strategy make money or lose money under its frozen rules?
4. If it abstained or exited, did a later executable opportunity occur that it missed?

A profitable move after an abstention is not automatically a strategy failure: the entry may have been unsafe or unexecutable. It becomes a measurable missed opportunity only if the same safety, data, liquidity and execution requirements would have permitted the trade at that later timestamp.

## 2. Scope and fixed test contract

- Primary venue: Pump.fun bonding curve before migration. Treat migrated pools as a separate venue and do not mix their results with curve trades.
- Candidate discovery: launch age no more than 10 minutes when first considered.
- Entry deadline: no later than 5 minutes after launch.
- Market-cap context: initially focus on approximately $5,000–$10,000; record the exact source and timestamp. Do not treat an unverified market-cap estimate as a hard fact.
- Capture: 30 minutes per selected mint from the first eligible observation, retaining launch-relative timestamps.
- Deep cohort: select 5–10 high-information coins per collection batch, plus at least one rejected/low-activity control when available. Do not collect every launch deeply.
- Position size for paper replay: fixed notional of $1 equivalent per entry for comparability. Also report size sensitivity only where exact quotes exist; do not use a reserve proxy as an executable fill.
- Maximum simultaneous paper positions: 3. One open position per mint. No averaging down, martingale, or re-entry after a hard invalidation.
- No trade quota. Zero trades is a valid result.
- All thresholds below are frozen for this cohort. Do not tune them mid-run.

## 3. Hard gates — no signal can bypass these

Evaluate in order. A failed or unknown hard gate means `ABSTAIN`, with a machine-readable reason.

### G0 — Universe and timing
- Correct mint, launch signature and venue identity established.
- Launch age is known and <= 600 seconds at first evaluation.
- Proposed entry timestamp is <= 300 seconds after launch.
- Pump.fun curve is active and the mint has not migrated before the proposed entry.
- Quote asset, decimals and price units are known.
- Market-cap context and volume are timestamped; missing values are recorded, not silently imputed.

### G1 — Data integrity and causal ordering
- Deduplicate by signature and instruction/event identity, not by approximate timestamp alone.
- Preserve slot, transaction index, inner-instruction index and event index where available.
- Use post-transaction curve state for a transaction; never mix pre- and post-state.
- No reserve-gap interpolation across missing events.
- Features at time t may use only information available at or before t.
- Mark late, partial, stale, unresolved and censored data explicitly.
- If same-slot ordering is ambiguous, do not claim a precise fill or signal order.

### G2 — Security and sellability
- Verify mint and freeze authority state, Token-2022 extensions, metadata/program identity and curve ownership.
- Check creator identity and creator-linked sell activity using signer/fee-payer evidence; do not trust a mutable event creator field alone.
- Before paper entry, obtain an exact-size buy quote and exact-size sell quote (or a clearly documented conservative execution model) for the intended notional.
- Reject/abstain if the sell route is unavailable, the quote is stale, the curve state is inconsistent, or the expected exit impact is unbounded.
- For migrated pools, require independent LP lock/burn and pool authority evidence; never apply curve-only assumptions.

### G3 — Cost and net utility
Calculate:
`net_return = (sell_proceeds - buy_cost - all_fees - priority_cost - network_cost - rent_cost) / total_buy_debit`
Include venue/protocol fee, creator fee, quote-asset fee, slippage, price impact, network fee, priority fee, rent and failed-transaction cost where applicable. Use the actual fee configuration when known. If unknown, use a conservative bound and label it as an estimate.
- Require conservative expected net upside to exceed conservative downside by at least 1.5:1 at entry.
- Require the conservative executable exit quote to remain positive after all known costs.
- If the cost model cannot be established, `ABSTAIN_COST_UNKNOWN`; never substitute gross reserve movement.

## 4. State machine

Every mint moves through a logged state:
`DISCOVERED → SCREENED → WATCH → CANDIDATE → PAPER_ENTER → OPEN → EXIT_PENDING → CLOSED`

Alternative terminal/non-trade states:
`REJECTED`, `ABSTAIN`, `EXPIRED`, `UNRESOLVED`.

Every transition stores timestamp, prior state, new state, rule version, source event IDs, measured features and reason codes. A mint may have multiple family signals, but only one actual paper position. Record which family won the arbitration and which were suppressed.

## 5. Regime classifier

Use observable event features, not narrative labels. Recompute at each completed 1-second feature interval; publish 5-second summaries.

- **THIN:** insufficient distinct participants, quote volume or reliable curve observations.
- **ACCUMULATION:** net buy quote flow positive, buyer count increasing, no severe concentration or creator distribution.
- **IMPULSE:** price/curve quote rises with positive net buy flow and broad participation.
- **DISTRIBUTION:** sell quote flow dominates, seller breadth expands, or large holders/creator distribute.
- **ABSORPTION:** meaningful sells occur but price/curve state stops falling and independent buys absorb the offered supply.
- **PULLBACK:** price retraces from a measured local impulse high while the broader structure remains intact.
- **RECLAIM:** price recovers a defined pivot after a pullback, with renewed independent buy flow.
- **EXHAUSTION:** buy pressure and buyer breadth deteriorate, sell pressure expands, or upward price response weakens despite continued buys.
- **BROKEN:** structural invalidation, unsafe execution, failed sellability or severe distribution.
- **UNKNOWN:** insufficient or contradictory evidence.

Do not force a regime when evidence is incomplete. `UNKNOWN` means wait or abstain.

## 6. Three entry families

The three families are alternatives, not a single AND condition. Each must independently pass G0–G3.

### Family A — Independent-demand continuation (primary hypothesis)

**Thesis:** an impulse supported by multiple independent buyers can continue briefly when demand is broad rather than one-wallet or creator-driven.

Candidate conditions (frozen starting thresholds):
1. A local impulse of at least +12% from the recent 10-second base, measured using the same price/curve metric throughout the sample.
2. At least 5 distinct non-creator buyers in the preceding 10 seconds.
3. At least 3 distinct buyers in each of two consecutive 5-second windows.
4. Buy quote volume / sell quote volume >= 1.8 across the combined 10-second window; if sell volume is zero, preserve the zero-sell flag rather than divide by zero.
5. Largest buyer share <= 50% of buy quote volume in that window.
6. No verified creator sell in the preceding 10 seconds; any creator sell triggers a separate review rather than an automatic universal rejection.
7. Price/curve response is positive in both windows; rising buys with flat/falling price is not continuation.
8. Enter on the first completed 1-second interval after all conditions are true, only if the executable quote still passes G3.

Do not require the old 20% impulse + 10–40% pullback + three 2-second windows + >3:1 pressure conjunction. It produced zero official entries in the inspected Nov 10 cohort and the related shadow replay lost money.

### Family B — Post-sell absorption

**Thesis:** a sell wave can create an entry if supply is absorbed without further price damage and independent buyers return. A creator dump is not presumed absorbed.

Candidate conditions:
1. Identify a sell-pressure event: sell quote volume >= 1.5x buy quote volume over a rolling 5-second window, or at least 3 distinct sellers with meaningful sells. Record which trigger occurred.
2. Following the sell event, observe a 3–10 second absorption window.
3. During absorption, price/curve decline from the sell-event low is no worse than -3%; no reserve discontinuity or unexplained state gap.
4. At least 3 distinct non-creator buyers return during the absorption window.
5. Net buy quote flow turns positive in a completed 5-second window.
6. The subsequent 1-second price/curve response is non-negative and the exact-size sell quote remains available.
7. Enter only after conditions 2–6 are complete. Do not buy into the initial falling sell wave.

Tag separately: creator sell, known cluster sell, ordinary-holder sell, unknown seller. A creator sell does not qualify as a normal absorption event unless the supply is demonstrably absorbed and creator risk gates pass.

### Family C — Pullback and reclaim

**Thesis:** after an established impulse, a controlled pullback followed by a genuine reclaim can offer a better entry than chasing the high.

Candidate conditions:
1. An impulse >= +15% from a measured local base during the preceding 60 seconds.
2. Pullback retraces 10–40% of that impulse measured in price space; store exact high, low, base and formula.
3. Pullback does not break the impulse base or show a sustained distribution regime.
4. Reclaim crosses the pullback pivot/high by >= 1%, confirmed by a completed 1-second interval.
5. At least 3 distinct buyers in the reclaim confirmation window and positive net buy quote flow.
6. Largest buyer share <= 60% during confirmation.
7. No severe creator distribution or failed sellability check.
8. Enter only after reclaim confirmation and executable quotes pass G3.

This family is intentionally less restrictive than the old three-window >3:1 rule. The old strict pattern remains a labelled comparator, not a universal gate.

## 7. Family arbitration and trade selection

- If multiple families signal on the same mint, rank by: hard-gate quality, executable net utility, independent buyer breadth, lower concentration, lower creator risk, then earlier signal time.
- Never add scores to override a failed hard gate.
- Keep every family signal and near-miss in the ledger, including signals suppressed by an existing open position.
- If two different mints signal together and only one slot is available, choose the higher conservative net utility; tie-break by lower execution impact, then earlier signal.
- Use a transparent 0–100 evidence score only for ranking eligible candidates: flow/depth 25, independent participation 20, price response 15, creator/wallet context 15, structure 15, execution quality 10. Missing mandatory evidence means abstain, not a zero-score candidate. This score is not a probability.

## 8. Wallet and creator intelligence

Use wallet evidence as context and risk controls, not as an unverified magic predictor.

For every wallet, compute only from data timestamped before the decision:
- first-seen time and historical age;
- prior launches and participation;
- buy/sell timing and realized outcomes where verifiable;
- repeat co-participation and likely cluster links;
- share of current buy quote volume;
- whether it is creator, creator-linked, funder-linked, sniper/bundle-associated, or unknown;
- confidence and provenance for each label.

Rules:
- Separate launch creator, current event creator, fee-sharing recipient, transaction signer and fee payer.
- Creator-linked or coordinated cluster concentration reduces candidate rank and can veto only when identity confidence and risk evidence meet the declared policy.
- Do not call a wallet a profitable sniper based on one token or post-entry information.
- Do not use future wallet activity to classify an earlier decision.
- Record wallet features even when no trade is taken, so missed opportunities can be studied.

## 9. Position management and exits

Exits are event-driven. A fixed timer is a fallback, not the thesis.

At every completed 1-second interval while OPEN, evaluate:

**Immediate emergency exit**
- sellability disappears or the route fails;
- curve/pool state becomes invalid or migration changes the venue;
- verified severe creator distribution or structural break;
- data integrity becomes unsafe for managing the position.

**Thesis invalidation**
- entry-family condition reverses;
- sell quote flow dominates for two consecutive 5-second windows;
- buyer breadth collapses while seller breadth expands;
- price makes a lower low below the family-specific invalidation level;
- upward price response weakens materially despite continuing buy quote volume.

**Profit protection**
- Once net executable return reaches +8%, activate a trailing protection rule.
- Track the highest net executable liquidation value since entry, not a gross reserve mark.
- Exit if current net executable liquidation value gives back 35% of the maximum open net gain, provided the exit quote is valid.
- If the position reaches +20% net, record the event and protect at least +5% net where the executable quote permits; if the market gaps through the floor, record actual result, never fabricate a floor fill.
- These are initial frozen test parameters, not proven optimal settings.

**Time-based fallback**
- At 120 seconds in position, if no family continuation condition remains, exit at the next executable quote.
- Absolute maximum hold: 300 seconds after entry, then attempt exit at the next executable quote.
- If no valid exit quote/fill exists, mark `EXIT_PENDING` or `UNRESOLVED`; do not mark CLOSED or invent PnL.

Paper fill model must include quote freshness, latency, slippage and partial/no-fill behavior. Keep both requested and actual simulated fill prices.

## 10. The missed-opportunity and loss ledger — mandatory

This is central to the experiment. The trader must not hide losses, and must not hide profitable trades it missed.

For every mint, write one row per decision event:
- mint, launch time, event time, data cutoff and rule version;
- family A/B/C and regime;
- all features and source event IDs;
- hard-gate results and exact rejection/abstention reason;
- signal time, hypothetical entry quote, actual paper entry, or no-entry reason;
- exit signal, executable exit quote, fill status and realized net PnL;
- best executable net liquidation value after the decision (MFE);
- worst executable net liquidation value after the decision (MAE);
- best later entry opportunity and its executable net outcome;
- whether a missed move was actually tradable under G0–G3 at that later time;
- whether the loss was signal failure, execution failure, cost error, data failure, creator/wallet risk, or exit-policy failure.

Classify every abstention/missed move:
1. **Correct abstention:** later move looked profitable on a chart but no valid safe executable trade existed.
2. **Missed profitable opportunity:** all hard gates passed at a later timestamp and the frozen strategy did not enter; compute net executable counterfactual PnL.
3. **False positive:** strategy entered and lost after executable costs.
4. **Late entry:** the signal was valid earlier but implementation entered after much of the move.
5. **Bad exit:** a valid entry made money at some point but the exit rule gave back too much or caused a net loss.
6. **Unresolved:** evidence is insufficient; do not force a label.

Never call a reserve-price spike a missed profitable trade without an executable buy and sell quote path. Never call a coin a loss if no trade was opened. Report missed opportunity cost separately from strategy PnL.

## 11. Evaluation scoreboard

Report the following after the 30-minute capture and replay:

### Strategy performance
- number of discovered, screened, watched, candidates, entries, exits, abstentions and unresolved;
- trades by family and by regime;
- win rate, average/median net PnL, expectancy, profit factor, cumulative net PnL;
- maximum drawdown, worst trade, 5th/10th percentile trade, CVaR10;
- average hold time, fee share of gross move, slippage and impact;
- concurrent positions and rejected signals due to portfolio limits.

### Opportunity quality
- count of valid missed profitable opportunities;
- missed net PnL at the same $1 notional;
- missed opportunities by family and rejection reason;
- false-positive loss and bad-exit giveback;
- signal lead time before local executable high;
- how often a rejected coin later became tradable, and whether it passed all hard gates then.

### Data quality
- per-second bucket coverage across 30 minutes;
- transaction/event completeness and dedup counts;
- price/curve snapshot coverage;
- quote availability and staleness;
- creator/wallet attribution coverage;
- missing fees, unresolved transactions and censored exits.

Do not merge incomplete captures with complete ones without explicit stratification. Report every metric by complete/partial status.

## 12. Improvement protocol — no random threshold hunting

After the frozen cohort:
1. Diagnose the largest source of negative net utility: bad entries, bad exits, costs, creator risk, concentration, or data/execution mismatch.
2. Inspect every losing trade and every missed profitable opportunity individually.
3. Change one rule family or one causal mechanism at a time. Do not tune ten thresholds simultaneously.
4. Preserve the previous version and run both versions on the same replay.
5. Use chronological separation: earlier cohort for proposing a change, later untouched cohort for confirmation.
6. Require the change to improve net expectancy and tail risk without simply eliminating nearly all trades or hiding missed opportunities.
7. Publish a change table: old rule, new rule, reason, affected trades, PnL delta, missed-opportunity delta, sample size, confidence and decision.
8. Do not promote a rule from reserve marks alone. Promotion requires execution-aware evidence.

## 13. Frozen baseline and explicit hypotheses

| ID | Hypothesis | Test evidence | Falsification / downgrade |
|---|---|---|---|
| H-A | Independent buyer breadth plus positive net flow improves continuation entries | Family A net executable expectancy vs matched non-entry controls | Negative expectancy or no lift after costs |
| H-B | Sell pressure followed by stable price and returning independent buyers identifies absorption | Family B executable outcomes vs unabsorbed sell events | No improvement, or losses cluster after creator/cluster sells |
| H-C | Controlled pullback plus reclaim gives better entry economics than impulse chasing | Family C net PnL, drawdown and missed moves | Reclaim entries underperform or are mostly late |
| H-D | Wallet/creator context improves risk classification | Outcomes stratified by verified attribution confidence | No incremental predictive value or excessive false vetoes |
| H-E | Event-driven exits reduce giveback without cutting winners prematurely | Same entries replayed with baseline and candidate exits | Worse net expectancy/tail loss or excessive early exits |
| H-F | Strict old 20% impulse / 10–40% retrace / 3-window >3:1 gate is too restrictive as a universal rule | Compare its eligible signals and missed opportunities with A/B/C | Reconsider only if independent cohort shows superior net utility |

## 14. Required output files for the next collection

For each 30-minute coin capture:
- `manifest.json`: mint, launch, venue, source IDs, capture start/end, status and coverage.
- `events.jsonl`: raw normalized transactions/events with provenance and canonical ordering.
- `features_1s.parquet` or JSONL: causal per-second features.
- `features_5s.csv`: human-readable summaries.
- `decisions.jsonl`: every state transition, family signal and hard-gate result.
- `paper_trades.csv`: entries, exits, quote/fill assumptions, all costs and net PnL.
- `missed_opportunities.csv`: later executable opportunities and reason they were missed.
- `wallet_creator_asof.jsonl`: time-correct identity and behavior evidence.
- `quality_report.json`: completeness, missingness, duplicates, unresolved events and quote coverage.

A coin is `COMPLETE_30M` only when the full time span, event pagination, required price/curve state, and decision/quote evidence meet the declared completeness contract. Transaction pagination alone is not enough.

## 15. Final operating principle

**Every entry must justify its risk. Every exit must justify its timing. Every abstention must be audited for missed opportunity. Every loss must be attributed.**

The next cohort is not a threshold-optimization contest. It is a controlled experiment designed to show which of the three trader behaviours—continuation, absorption or pullback/reclaim—actually produces positive net executable outcomes, which loses money, and which leaves money on the table.


---

## 16. Exact frozen thresholds — version 0.2 (supersedes vague wording above)

This section is the executable parameter sheet. Where an earlier section uses words such as “meaningful”, “severe”, “positive” or “controlled”, use the numeric definitions below. These are deliberately permissive enough to generate a useful number of candidates; we will measure false positives and missed winners instead of silently tightening the filters until no trades occur.

### 16.1 Universe and entry eligibility

| Parameter | Frozen value |
|---|---:|
| Venue | Pump.fun bonding curve only |
| First observation age | 0–600 seconds |
| Latest permitted entry age | 300 seconds |
| Market-cap band at entry | $5,000–$10,000 |
| Rolling quote volume, preceding 30 sec | >= 0.50 SOL |
| Rolling buy quote volume, preceding 10 sec | >= 0.15 SOL |
| Distinct buyers, preceding 10 sec | >= 3 |
| Maximum paper notional | $1.00 equivalent |
| Maximum open positions | 3 |
| Maximum positions per mint | 1 |
| Maximum quote age at entry | 1 second |
| Maximum estimated round-trip price impact | 6% |
| Maximum estimated one-way price impact | 3% |
| Minimum conservative net reward / net risk | 1.30 |
| Entry families | A OR B OR C; do not require all three |

Market cap must be calculated from the same timestamped price and supply source used in the replay. If the source cannot provide a defensible market cap, label it missing and exclude it from the $5k–$10k cohort rather than inventing a value. Volume is quote-asset volume, not token units.

### 16.2 Family A — continuation: exact trigger

Evaluate completed, non-overlapping 5-second windows over the most recent 10 seconds.

All conditions:
1. Price increase from the 10-second window start to current price >= 8%.
2. At least 3 distinct non-creator buyers in the full 10-second window.
3. At least 1 distinct non-creator buyer in each 5-second half.
4. Buy quote volume / sell quote volume >= 1.35 over 10 seconds. If sell volume is zero, this condition passes only if buy quote volume >= 0.15 SOL.
5. Largest buyer's quote volume share <= 60%.
6. Current price is no more than 4% below the highest price reached in the 10-second window.
7. No verified creator sell >= 0.25 SOL in the preceding 10 seconds.
8. At least 0.15 SOL buy quote volume in the preceding 10 seconds.
9. G0–G3 pass.

Entry: first available quote after the second 5-second window closes and all conditions pass. Do not wait for another impulse candle. If the quote moves more than 3% against the signal price before the order decision, cancel that signal and log `LATE_ENTRY`.

### 16.3 Family B — absorption: exact trigger

A sell event is detected when either:
- sell quote volume / buy quote volume >= 1.30 over a completed 5-second window; OR
- at least 2 distinct sellers each sell >= 0.05 SOL within 5 seconds.

Then wait at least 2 seconds and no more than 8 seconds. Enter when all are true:
1. Price decline from the lowest price of the sell event to the current price is no worse than -4%.
2. Price has not made a new low during the last 2 completed seconds.
3. At least 2 distinct non-creator buyers have bought during the absorption window.
4. Buy quote volume during the latest 5 seconds >= sell quote volume during those same 5 seconds.
5. Latest 5-second price return >= 0%.
6. No verified creator sell >= 0.25 SOL during the absorption window.
7. G0–G3 pass.

Do not require a 3:1 buy/sell ratio or five buyers for this family. If the absorption conditions do not trigger within 8 seconds, expire the setup. A creator sell >= 0.25 SOL invalidates this setup for the current sell event; it does not permanently blacklist the mint.

### 16.4 Family C — pullback/reclaim: exact trigger

1. Identify an impulse high at least 12% above the lowest price in the preceding 60 seconds.
2. Pullback depth must be 8–45% of the impulse's absolute price gain:
   `depth = (impulse_high - pullback_low) / (impulse_high - impulse_base)`.
3. Pullback duration must be 3–45 seconds.
4. Pullback low must remain at least 2% above the impulse base. A lower low invalidates the setup.
5. Reclaim trigger is current price >= pullback pivot * 1.005, where pivot is the highest price reached during the pullback before its final downswing.
6. At least 2 distinct non-creator buyers in the latest 5 seconds.
7. Latest 5-second buy quote volume / sell quote volume >= 1.20. If sell volume is zero, buy volume must be >= 0.10 SOL.
8. Largest buyer share <= 65% over the latest 5 seconds.
9. No verified creator sell >= 0.25 SOL in the latest 10 seconds.
10. G0–G3 pass.

Enter on the first quote after a completed 1-second interval confirms the reclaim. If price is already more than 3% above the reclaim trigger when the quote is obtained, expire the setup rather than chase.

### 16.5 Family overlap and priority

When multiple families trigger on one mint:
1. Prefer the family with the lowest estimated round-trip impact.
2. Then prefer the highest conservative net reward/risk.
3. Then prefer the highest distinct-buyer count.
4. Then prefer the earliest signal.
Do not open multiple positions in one mint. Keep all overlapping signals in the decision log so we can compare which family would have performed better.

### 16.6 Exact exit thresholds

Use net executable liquidation return after costs, not gross chart return.

| Exit rule | Exact trigger |
|---|---|
| Hard loss | Exit when net executable liquidation return <= -12% |
| Structural stop | Exit after a completed 1-sec price/curve observation is 6% below entry price |
| Distribution stop | Exit when sell quote volume >= 1.5x buy quote volume in two consecutive 5-sec windows AND price return across those 10 sec <= -2% |
| Buyer failure | Exit when there are zero distinct non-creator buyers across 10 sec AND price return over same period <= -1% |
| Trail activation | Activate when maximum net executable open return >= +12% |
| Trailing giveback | Exit when current net executable open return <= 65% of the maximum net executable open return achieved since entry |
| Profit lock | Once maximum net open return >= +25%, do not allow a valid quoted exit below +8% net; if market gaps below it, use actual quote/fill and record slippage |
| Time fallback | At 90 seconds, exit if none of the entry family's continuation conditions have passed in the preceding 15 seconds |
| Maximum hold | 180 seconds; request exit at first valid quote at or after 180 sec |
| Data/quote failure | Mark EXIT_PENDING; retry quote on next 1-sec observation for up to 5 sec, then UNRESOLVED if still unavailable |

A stop trigger is an instruction to seek the next executable quote, not a guaranteed fill at the threshold. Record trigger price, quote price, simulated fill, delay and net result separately. If trail and hard-loss conditions trigger in the same interval, hard-loss reason takes precedence. If structural and distribution stops trigger together, record both.

### 16.7 Exact wallet/creator thresholds

- Creator sell >= 0.25 SOL in the last 10 sec: block Family A and C entry for 20 sec; invalidate current Family B absorption event.
- Creator cumulative sells >= 0.50 SOL during the capture: mark `CREATOR_DISTRIBUTION`; no new entries for that mint for the remainder of the 30-minute capture.
- Any one non-creator wallet >60% of buy quote volume in the family measurement window: fail that family signal.
- Top 3 non-creator buyers >80% of buy quote volume: fail that family signal.
- Known creator-linked cluster >=40% of buy quote volume: fail that family signal if cluster attribution confidence >=0.80; otherwise retain as a warning and record confidence.
- A wallet label based on future transactions is prohibited. All wallet/cluster labels must be as-of the decision timestamp.

### 16.8 Exact risk and portfolio limits for paper replay

- Notional: $1.00 equivalent per trade.
- Max simultaneous positions: 3.
- Max aggregate entry debit: $3.00 equivalent.
- No averaging down.
- No same-mint re-entry after a hard loss, structural stop or creator-distribution invalidation.
- One re-entry is allowed after a normal time/trailing exit only if a fresh independent family trigger occurs at least 30 seconds later and the mint still meets all universe gates.
- If 3 positions are open, log the new signal as `PORTFOLIO_CAPACITY`; continue tracking its counterfactual outcome for missed-opportunity analysis.
- Do not impose a minimum daily trade count or force a position to meet a quota.

### 16.9 Fixed comparison baselines

Run these baselines on the exact same 30-minute tapes:
- **A-only:** Family A entries and common exit engine.
- **B-only:** Family B entries and common exit engine.
- **C-only:** Family C entries and common exit engine.
- **Combined:** A/B/C arbitration and common exit engine.
- **Old-strict comparator:** old 20% impulse, 10–40% pullback, 1% reclaim, three 2-second windows, >3:1 buy/sell, >=3 buyers/window, >=5 buyers overall, largest buyer <=72%, sellers <=50% of buyers.

Do not compare results from different coins or different capture coverage as if they were paired. Report trades, net expectancy, total net PnL, profit factor, worst trade, CVaR10, drawdown, missed executable opportunities and trade count for each baseline.

### 16.10 How we decide what to change

- If a family has fewer than 10 valid signals in the cohort, report it as under-sampled; do not tune its thresholds from that sample.
- If a family has >=10 trades and negative net expectancy, inspect all losses and missed opportunities before changing it.
- If it has positive net expectancy but one extreme loss dominates, investigate tail-risk controls before tightening entry filters.
- If a filter blocks >=30% of otherwise valid family signals, quantify how many blocked signals later had positive executable net PnL. Remove or relax the filter only when later-cohort evidence supports it.
- Change one family or one exit mechanism per version. Keep old and new results side by side.
- Do not use a threshold change to erase a loss or retrospectively redefine a missed opportunity.

**Version 0.2 is now the authoritative numeric baseline for the next cohort.** Section 16 overrides conflicting descriptive thresholds in earlier sections. All values are frozen until the first cohort is replayed.
