# Portfolio risk-budget sizing and abstention experiment — 2026-12-26

## Objective

Test whether a fixed account-level stress-loss budget, divided across a strict maximum number of concurrent positions, can contain portfolio exposure when dynamic trailing exits are delayed or unavailable.

This is a research replay, not a live trading recommendation. The account balance is an illustrative $1,000, SOL/USD is held at $58, the maximum candidate stake is $5, immediate estimated sell-impact is capped at 20 bps, and exits use the adaptive trailing v2 policy at 100 bps adverse slippage per side with event-specific fees.

## Portfolio admission and sizing rule

For a $1,000 illustrative account:

- Portfolio stress budget = account equity × configured risk percentage.
- Per-slot stress allocation = portfolio stress budget / maximum open positions.
- Stake per position = per-slot stress allocation / assumed stress-loss fraction, capped by the $5 maximum and the 20 bps entry depth limit.
- Maximum concurrent positions = 3.
- Unresolved positions keep their slots reserved until an actual successor-state exit is observed.
- Same-slot candidates are admitted or abstained as a group. The replay does not invent cross-mint transaction ordering.
- When capacity is unavailable, the system abstains. A candidate is not an order.

Three portfolio budgets (0.10%, 0.25%, 0.50% of the illustrative equity) and three stress-loss assumptions (25%, 50%, 100% of position stake) were tested.

## Results: session 5

All configurations had 54 candidate entries. At 100% stress loss, results were:

| Portfolio risk budget | Resolved | Unresolved | Abstained | Median stake | Worst net return | Worst observed loss | Peak committed stake |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.10% ($1) | 43 | 3 | 8 | $0.33 | -54.06% | $0.18 | $1.00 |
| 0.25% ($2.50) | 44 | 3 | 7 | $0.83 | -52.72% | $0.44 | $2.50 |
| 0.50% ($5) | 44 | 3 | 7 | $1.67 | -52.30% | $0.87 | $5.00 |

Every configuration respected the three-position cap. The terminal unresolved stake remained reserved: $1.00, $2.50 and $5.00 respectively. These are not realized losses or guaranteed liquidation values.

### Stress assumption sensitivity

At a 0.10% portfolio risk budget:
- 25% assumed loss: 5 positions exceeded their planned stress allocation; largest breach was about 2.10×.
- 50% assumed loss: 4 positions exceeded allocation; largest breach was about 1.06×.
- 100% assumed loss: no observed position exceeded its planned stake-loss allocation.

At 0.25% and 0.50%, the pattern was similar: the 25% assumption produced five breaches (up to about 2.1×), the 50% assumption produced four (up to about 1.05–1.06×), and the 100% assumption produced no observed breaches.

This supports using 100% of stake as the conservative fallback for this small sample. It does not prove that 100% is a universal maximum: network costs, gaps, token-account costs and other execution effects can still make realized loss exceed the modeled stake.

## Results: session 4 — coverage failure is decisive

All nine configurations had 73 candidate entries. With the three-position cap:
- 3 positions were opened and remained unresolved.
- 70 candidates were abstained.
- 0 exits resolved under adaptive trailing v2.
- Peak concurrent positions stayed at 3.
- Under the 100% stress assumption, peak committed stake was $1.00, $2.50 or $5.00 for the three budget levels.
- All three open positions remained reserved at the end; one position in each configuration had no post-entry mark.

This is not evidence that the strategy lost zero or that the three open positions were safe. It shows the collector/replay had insufficient later chain coverage to establish exits. The portfolio cap correctly stopped the system from stacking more exposure on top of positions it could not verify had closed.

## Interpretation

1. **The portfolio cap solves a real accounting failure.** The earlier per-position-only prototype allowed up to 69 concurrent positions in session 4. The revised system never exceeds three.
2. **Abstention is essential.** Session 4's missing post-entry coverage caused 70 of 73 candidates to be skipped once three positions occupied all available slots. The system must not recycle capital merely because data is missing.
3. **A 25% or 50% loss assumption is too optimistic in this sample.** Observed adaptive-stop losses reached roughly 52–54% of stake, causing breaches of those assumed allocations.
4. **A 100% stake-loss stress assumption is the only tested setting with no observed per-position budget breach.** Treat it as a conservative fallback for research, not a proven bound.
5. **No profitability edge has been established.** Session 5 resolved returns remain negative; session 4 has no resolved exits. Sizing limits damage; it does not make a negative-expectancy strategy profitable.
6. **The trailing stop remains unapproved.** The worst net percentage loss is still severe because a stop can only react after the collapse is observable.

## Implementation

- `analysis/dynamic-exit-replay.py`: portfolio budget sizing, 3-position cap, unresolved-slot retention, same-slot atomic admission and explicit abstention.
- `analysis/risk_budget_sizing_audit.py`: separates resolved losses, unresolved marks, unpriced stake, abstentions and peak concurrent exposure.
- `tests/test_risk_budget_sizing.py`: sizing, unresolved reservation, same-slot handling and cap release tests.
- `tests/test_risk_budget_sizing_audit.py`: budget breach and unresolved-mark accounting tests.

## Reproduction

- Session 4: [run 51971773163](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51971773163), artifact 17920939093.
- Session 5: [run 51971773133](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51971773133), artifact 17921167496.
- Validation: [run 51971786378](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51971786378), successful.

## Next

Do not tune the risk percentages to improve these same sessions. Next fix the session-4 post-entry capture gap and validate portfolio admission on the next untouched session with all rules frozen. Continue wallet and creator intelligence in parallel, but do not allow unverified identity or missing chain coverage to relax risk limits. No live trading.


### Three session-4 portfolio positions recovered — 2026-12-26

- [Three-position recovery and dynamic-stop findings](research/SESSION4_THREE_POSITION_RECOVERY_AND_DYNAMIC_STOP_FINDINGS_2026-12-26.md) documents 113 newly recovered TradeEvents across the three positions actually opened by the portfolio replay, using 102 Helius credits across three bounded runs.
- D6f recovered 17 events and exited at -69.44% net; the previous observed mark was -7.83%, then the next observed state was -69.91% (a -62.08 pp jump).
- Dkfz recovered 67 events and exited at -10.48% after a +413.83% peak. Its trailing boundary was +351.75%, but the next observed mark was already -10.25% (a -370.86 pp jump from the prior mark).
- SqBri recovered 29 events; adaptive trailing triggered at +1.19% after a +4.12% peak, but next-state execution was -4.28% (a -5.47 pp trigger-to-fill gap).
- Portfolio replay now has 3 resolved, 3 unresolved/open and 67 abstentions; maximum concurrent positions remained 3. Resolved mean was -28.07%.
- The risk percentage is a maximum concurrent open stress budget, not a cumulative daily loss limit. A separate cumulative session drawdown circuit breaker remains required.
- Next historical backfill targets the earliest unresolved position. No live trading or strategy promotion.


### Twelfth session-4 recovery update

- `HSvYMW6S...` was backfilled with 24 new unique TradeEvents (14 Helius credits), expanding the path from 2 to 55 continuous post-entry states. It resolved at -60.04% net after a -60.12% hard-loss trigger.
- Concurrent-risk replay: 13 resolved, 3 unresolved/open, 57 abstentions; mean resolved return -22.10%; 11 hard-loss exits and 2 adaptive-trailing exits.
- Cumulative session-risk replay: 13 resolved, 3 unresolved/open, 57 abstentions; mean resolved return -14.23%; all exits hard-loss; realized net PnL about -$0.41; about $0.46 unresolved stake remains unpriced.
- The three unresolved positions continue to reserve all three slots. Next recovery must target only an actually opened unresolved position, not an abstained candidate. [Recovery run 51979244024](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979244024). No live trading.


### Updated result after thirteenth session-4 backfill

The next actually opened unresolved position (`7y4wYK3n...`) was recovered with 32 unique TradeEvents. The concurrent-risk configuration exited it using adaptive trailing v2 at +9.34% net after a +17.95% peak; trigger +12.41%, boundary +13.49%, and trigger-to-fill deterioration -3.07 percentage points. This raises the concurrent-risk portfolio to 14 resolved, 3 unresolved and 56 abstentions, with mean resolved return -19.86% (11 hard-loss and 3 adaptive-trailing exits; two trailing exits positive and one negative).

The cumulative session-risk configuration now has 14 resolved, 3 unresolved and 56 abstentions, mean resolved return -13.80%, all 14 exits via hard-loss cap, realized net PnL about -$0.42 and about $0.45 terminal unresolved stake still unpriced. Thus the cumulative risk cap controls dollar exposure but at these smaller stakes the +4% trailing activation was never reached. Neither configuration has demonstrated positive expectancy.

Recovery: [run 51979634081](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979634081). Three positions remain open and retain all concurrent slots.


### Updated session-4 result after fourteenth recovery

The fourteenth recovery targeted `61CF7MHU...`, adding four unique TradeEvents and extending its path from zero to six continuous post-entry states. It resolved via the hard-loss cap at -9.84% under concurrent-risk sizing and -18.44% under cumulative session-risk sizing because the modeled stake changes fee/impact outcomes.

The concurrent-risk replay now has 15 resolved, 3 unresolved and 55 abstentions; mean resolved return -19.19% (12 hard-loss and 3 adaptive-trailing exits). The cumulative session-risk replay has 15 resolved, 3 unresolved and 55 abstentions; mean resolved return -14.11%, all hard-loss exits, realized net PnL about -$0.44 and about $0.44 unresolved stake still unpriced. No positive edge has been established.

Recovery: [run 51980329089](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980329089). Three open positions remain and retain all concurrent slots.


### Updated session-4 result after fifteenth recovery

The fifteenth recovery targeted `HavEyyvK...`, adding 52 unique TradeEvents and extending its path from zero to 54 continuous post-entry states. It resolved via the hard-loss cap at -15.71% under concurrent-risk sizing and -20.75% under cumulative session-risk sizing.

The concurrent-risk replay now has 16 resolved, 3 unresolved and 54 abstentions; mean resolved return -18.97% (13 hard-loss and 3 adaptive-trailing exits). The cumulative session-risk replay has 16 resolved, 3 unresolved and 54 abstentions; mean resolved return -14.52%, all hard-loss exits, realized net PnL about -$0.45 and about $0.44 terminal unresolved stake still unpriced. No positive edge has been established.

Recovery: [run 51980810253](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980810253). Three open positions remain and retain all concurrent slots.


### Updated session-4 result after sixteenth recovery

The sixteenth recovery targeted `AU35oSA...`, adding 49 unique TradeEvents and extending its path from zero to 86 continuous post-entry states. It resolved via the hard-loss cap at -13.88% under concurrent-risk sizing and -17.87% under cumulative session-risk sizing.

The concurrent-risk replay now has 17 resolved, 3 unresolved and 53 abstentions; mean resolved return -18.67% (14 hard-loss and 3 adaptive-trailing exits). The cumulative session-risk replay has 17 resolved, 3 unresolved and 53 abstentions; mean resolved return -14.72%, all hard-loss exits, realized net PnL about -$0.46 and about $0.44 terminal unresolved stake still unpriced. No positive edge has been established.

Recovery: [run 51981123648](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981123648). Three open positions remain and retain all concurrent slots.


### Updated session-4 result after seventeenth recovery

The seventeenth recovery targeted `3fnzcEs3...`, adding 39 unique TradeEvents and extending its path from zero to 54 continuous post-entry states. It resolved via the hard-loss cap at -15.99% under concurrent-risk sizing and -28.06% under cumulative session-risk sizing.

The concurrent-risk replay now has 18 resolved, 3 unresolved and 52 abstentions; mean resolved return -18.52% (15 hard-loss and 3 adaptive-trailing exits). The cumulative session-risk replay has 18 resolved, 3 unresolved and 52 abstentions; mean resolved return -15.46%, all hard-loss exits, realized net PnL about -$0.47 and about $0.43 terminal unresolved stake still unpriced. No positive edge has been established.

Recovery: [run 51981447285](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981447285). Three open positions remain and retain all concurrent slots.


### Updated session-4 result after eighteenth recovery

The eighteenth recovery targeted `EdgeViyr...`, adding four unique TradeEvents and extending its path from zero to eight continuous post-entry states. It resolved via the hard-loss cap at -8.56% under concurrent-risk sizing and -22.11% under cumulative session-risk sizing.

The concurrent-risk replay now has 19 resolved, 3 unresolved and 51 abstentions; mean resolved return -18.00% (16 hard-loss and 3 adaptive-trailing exits). The cumulative session-risk replay has 19 resolved, 3 unresolved and 51 abstentions; mean resolved return -15.81%, all hard-loss exits, realized net PnL about -$0.48 and about $0.43 terminal unresolved stake still unpriced. No positive edge has been established.

Recovery: [run 51981802192](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981802192). Three open positions remain and retain all concurrent slots.
