# Unified Selective 50% Opportunity Trader — V0.3

Date: 2026-12-30  
Status: research/paper-replay challenger. Not approved for live execution.  
Purpose: identify a small number of unusually strong Pump.fun opportunities rather than trade every launch.

## 1. Objective

Primary opportunity label: a candidate has a plausible path to at least +50% net executable return from entry within the 30-minute observation cycle.

Portfolio objective: measure whether selective entries improve portfolio value after all costs, losses, concurrency and idle capital. A +50% coin move is not automatically a +50% portfolio return.

Selection capacity:
- Maximum five shortlisted candidates per 30-minute cohort; five is a ceiling, not a quota.
- Maximum three concurrent paper positions.
- Zero entries is valid when no candidate passes.
- Preserve a full rejected-candidate ledger to measure missed winners.

## 2. Architecture: one strategy, three setup routes

A/B/C are no longer separate strategies competing independently. They are three ways to identify a setup for one common candidate engine:

- **Continuation setup (former A):** impulse >=12% from the recent 10-second base; >=5 distinct non-creator buyers in 10 seconds; >=3 in each consecutive 5-second half; buy/sell quote ratio >=1.8; largest buyer share <=50%; positive price response in both halves; no verified creator sell in the preceding 10 seconds.
- **Absorption setup (former B):** sell pressure >=1.5x buy volume in a rolling 5-second window or >=3 meaningful sellers; then wait 3–10 seconds; price decline from sell-event low <=3%; >=3 distinct non-creator buyers return; a completed 5-second window turns net-buy positive; following 1-second price response is non-negative.
- **Pullback/reclaim setup (former C):** impulse >=15% over preceding 60 seconds; pullback retraces 10–40% of impulse in price space without breaking the impulse base; reclaim crosses the pullback pivot/high by >=1%; >=3 distinct buyers and positive net buy flow; largest buyer share <=60%.

Any one setup can nominate a candidate. Do not require all three setups simultaneously. If multiple setups trigger on one mint, merge them into one candidate and preserve all setup tags.

## 3. Common hard gates — apply to every setup

A setup nomination is not an entry. All hard gates must pass:

1. Normal Pump.fun bonding-curve route for this strategy version; migrated pools are a separate future route.
2. Candidate age <=300 seconds at entry; no entry after 10 minutes.
3. Market cap $5k–$10k only when timestamped USD evidence is available. If USD evidence is missing, mark UNKNOWN and do not claim the gate passed.
4. Valid curve state and reserve continuity; no unexplained state gap.
5. Exact-size buy and sell quote evidence available; quote age <=1 second.
6. Conservative one-way price impact <=3%; estimated round-trip impact <=6%.
7. Apply the actual per-token fee pair and network costs; do not assume one universal fee schedule.
8. Conservative net reward/risk >=1.30 using executable quotes.
9. No verified severe creator distribution or invalid creator identity. Use original launch creator, not mutable TradeEvent creator. Keep creator, event creator, signer, fee payer and fee recipient separate.
10. Reject unresolved route, failed sellability, stale data, or ambiguous event ordering that can change the entry decision.

Unknown is not pass. Every failed/unknown gate gets a named rejection reason.

## 4. Unified evidence score

After hard gates pass, rank candidates on a 100-point scale:

| Evidence | Weight |
|---|---:|
| Flow and executable depth | 25 |
| Independent participation and wallet concentration | 20 |
| Price response / efficiency of buy flow | 15 |
| Creator and wallet context | 15 |
| Price structure and setup quality | 15 |
| Execution quality | 10 |

Initial challenger threshold: **70/100**. This is an experiment threshold, not a proven probability or final optimized value.

Scoring rules:
- Score only evidence available at decision time.
- Count both distinct wallets and distinct transaction signatures.
- Flag atomic batches separately; one transaction with 12 seller instructions is not 12 independent transaction arrivals.
- Reduce score when one wallet dominates buying, when buy volume produces little price progress, or when selling expands.
- Creator sells are a strong risk feature; verified severe distribution is a hard veto.
- Do not allow a high score to override any failed hard gate.
- Tie-break: better conservative net utility, lower impact, lower creator risk, then earlier signal.

## 5. Candidate selection and portfolio arbitration

- Keep discovery broad enough to avoid selection bias, but deep evaluation is selective.
- Shortlist at most five candidates per 30-minute cohort.
- Open at most three concurrent paper positions.
- If more than three pass, rank by score and conservative executable utility.
- Do not open multiple positions in the same mint.
- Do not re-enter a mint in the same 30-minute cohort in V0.3.
- Initial paper notional remains $1 equivalent per position for comparability with the frozen baseline.
- Record candidates blocked by capacity as missed opportunities, not as rejected bad setups.

## 6. Position management challenger

Use net executable liquidation value, not reserve spot-price marks.

- Initial structural invalidation: -6% net where an executable exit exists.
- Emergency hard loss: -12% net; if the market gaps, record the actual quote/fill rather than assuming the stop price.
- Thesis invalidation: two consecutive 5-second sell-dominant windows, lower low below setup invalidation, buyer breadth collapse with seller breadth expansion, or material weakening of price response.
- At +20% net, take 25% off and protect the remainder with a trailing floor at +5% net where executable.
- At +35% net, take another 25% off.
- At +50% net, exit the remainder.
- Trail remaining size from the highest net executable liquidation value; use 35% giveback of the maximum open net gain after +8% activation, unless a tighter thesis invalidation or target exit occurs first.
- Fallback: at 120 seconds, exit if no setup continuation remains. Absolute maximum hold: 300 seconds after entry.
- If an exit quote is missing or invalid, mark EXIT_PENDING/UNRESOLVED. Never fabricate a fill.

This target ladder is a challenger to compare against the frozen exit policy. Do not blend its results with the baseline.

## 7. Fast replay outputs

For each mint and each candidate timestamp, record:
- setup tags and all features;
- hard-gate pass/fail/unknown plus exact reasons;
- evidence score and rank;
- hypothetical entry quote, fees, impact and fill status;
- executable net MFE/MAE;
- first timestamps reaching +20%, +30%, +40% and +50% net;
- maximum adverse move before each target;
- time to each target;
- exit rule, quote and net result;
- whether candidate was selected, rejected or blocked by concurrency;
- missed-winner label and exact reason.

Report separately:
1. raw reserve-price path opportunities;
2. candidates that triggered the unified setup;
3. candidates passing all hard gates;
4. candidates actually selected under the five-shortlist / three-position limits;
5. executable net portfolio PnL.

## 8. Run #16 fast scan — evidence boundary

The first fast scan on 437 direct-SOL mints found:
- 68 mints with a candidate observation at launch age 5–300 seconds followed by a +50% reserve-price-path touch in the observed tape;
- 36 reached the +50% path touch within 30 seconds;
- 28 reached it within 30 seconds with no more than 10% observed drawdown before the touch.

These are hindsight path labels, not strategy entries. The first five leads are recorded in the Run #16 replay report. This scan does not establish that the unified setup would have entered them or that the move was executable at $1 size after fees and impact.

## 9. Promotion criteria

Do not promote V0.3 based on the five highlighted mints. Run the same replay across all eligible mints and preserve all negatives. V0.3 must be compared side-by-side with the frozen baseline and report:
- number of selected trades and shortlisted candidates;
- percentage reaching +20/+30/+40/+50 net executable return;
- win rate, mean/median net return and portfolio return;
- maximum drawdown and loss distribution;
- fees, impact and failed/no-fill rates;
- missed profitable opportunities and losses avoided;
- results by setup tag and unified score band.

No threshold is promoted until the replay is reproducible, the signal detector is deterministic, and the sample is large enough to distinguish an actual improvement from a handful of outliers.
