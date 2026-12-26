# Session 4 three-position historical recovery and dynamic-stop findings — 2026-12-26

## Backfills completed

Three positions that the portfolio replay had actually opened were recovered using finalized Helius Parsed Events Scan history, exact reserve reconstruction, and the same event-specific fee / 100 bps adverse-slippage replay.

| Position | New unique TradeEvents | Helius credits | Continuous post-entry states after recovery |
|---|---:|---:|---:|
| D6fMEdyF… (slot 485720427) | 17 | 14 | 32 |
| DkfzrKAF… (slot 485720466) | 67 | 71 | 522 |
| SqBriKB6… (slot 485720479) | 29 | 17 | 37 |
| **Total** | **113** | **102** | — |

The previous raw tape was preserved and recovered events were appended. Exact virtual-reserve continuity, not receipt-time sorting, was required before a new event could extend a chain. The same-slot D6f successor was accepted only because its reconstructed pre-state exactly equalled the entry post-state.

## What the recovered exits show

The portfolio used an illustrative $1,000 account, a 0.10% maximum concurrent open stress budget ($1), three concurrent slots, 100% stake-loss stress, a $5 maximum candidate stake and a 20 bps entry sell-impact cap. Each position therefore had approximately $0.333 of reserved stress capacity.

| Position | Peak net return | Stop boundary / trigger | Next eligible exit | Net dollar loss |
|---|---:|---:|---:|---:|
| D6f | -2.30% | Hard cap trigger -69.91% | -69.44% | about -$0.231 |
| Dkfz | +413.83% | Trailing boundary +351.75%; observed trigger -10.25% | -10.48% | about -$0.035 |
| SqBri | +4.12% | Trailing boundary +3.12%; trigger +1.19% | -4.28% | about -$0.014 |

### D6f — hard stop breached between observed states

- Previous observed mark: -7.83%.
- Next trigger observation: -69.91%.
- Change between observed marks: **-62.08 percentage points**.
- The -8% hard-loss boundary was not observed until the reserve state had already collapsed.
- Next successor fill was -69.44%, slightly better than the trigger mark but nowhere near the nominal -8% boundary.

### Dkfz — trailing stop failed to protect a very large peak across a reserve jump

- Peak executable net mark: +413.83%.
- Adaptive trailing boundary: +351.75%.
- Previous observed mark: +360.60%, still above the boundary.
- Next observed mark: -10.25%.
- Change between observations: **-370.86 percentage points**.
- Both the trailing boundary and hard-loss cap were breached at that next observation; the replay records the hard-cap reason because it has priority.
- Next successor fill: -10.48%.

This is the clearest evidence that a trailing stop cannot guarantee protection when price jumps from above its boundary to far below it between observable reserve states.

### SqBri — trailing trigger occurred, but successor execution erased the gain

- Peak: +4.12%.
- Previous observed mark: +4.12%.
- Trailing boundary at trigger: +3.12%.
- Trigger mark: +1.19%.
- Next eligible successor fill: -4.28%.
- Trigger-to-fill deterioration: **-5.47 percentage points**.

The adaptive trailing logic did trigger, but the modeled next-state fill turned a small positive trigger mark into a loss.

## Portfolio result after recovery

The three recovered positions are now resolved. The portfolio replay then admitted new candidates only after observed exits released slots.

- 73 total candidate entries.
- 3 resolved.
- 3 unresolved/open.
- 67 abstained because all three concurrent slots remained occupied.
- Maximum concurrent positions: 3.
- Mean resolved net return: **-28.07%**.
- Median resolved net return: -10.48%.
- Worst resolved net return: -69.44%.
- Exit reasons: two hard-loss-cap exits and one adaptive trailing-stop exit.

The unresolved positions are:
- `9sCDPFhE...` — 2 post-entry states, last observed mark -3.74%.
- `E5vU1XBZ...` — no executable post-entry state.
- `HSvYMW6S...` — 2 post-entry states, last observed mark -6.49%.

They remain open in the accounting and retain all three portfolio slots. The next bounded backfill is targeting the earliest unresolved position, 9sCDPFhE.

## Risk-budget scope clarification

The 0.10% figure is a **maximum concurrent open stress budget**, divided across three slots. It is not a cumulative daily/session loss limit. When an exit is observed, that slot's capacity is reused for a later entry. The realized losses from the three recovered positions therefore do not consume a separate daily loss allowance.

A separate cumulative session-loss / drawdown circuit breaker is still required before any live deployment. No live trading is enabled.

## Decision

- Keep adaptive trailing and hard stops as decision mechanisms, not guaranteed maximum-loss promises.
- Keep the 100%-of-stake stress assumption until a larger independent sample supports a lower value.
- Do not loosen trailing percentages to make these outcomes look better.
- Add latency-aware exit execution sensitivity: trigger-state quote (optimistic bound), next eligible state (current conservative model), and delayed successor states.
- Continue targeted historical recovery for the three unresolved positions, but preserve missing data as unresolved.

## Reproduction

- First actual-position backfill: [run 51974351618](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51974351618).
- Second actual-position backfill: [run 51974647774](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51974647774).
- Third actual-position backfill: [run 51975105116](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51975105116).
- Current replay with previous-observation and trailing-boundary diagnostics: [run 51975345063](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51975345063).
- Code: `analysis/dynamic-exit-replay.py`, `analysis/helius_parsed_events_backfill.py`.

The untouched sixth session remains reserved for independent confirmation after definitions and rules are frozen.


### Fourth session-4 portfolio position recovered

- A fourth bounded historical scan recovered 407 new unique TradeEvents for `9sCDPFhE...` (112 Helius credits; pagination remains incomplete, but the position's exit path was fully covered).
- The position expanded to 549 continuous post-entry states and resolved via adaptive trailing v2: peak +19.96%, trigger +11.62%, next eligible exit +10.06% net. The trigger-to-fill gap was -1.56 percentage points.
- The portfolio now has 4 resolved, 3 unresolved/open and 66 abstentions. Resolved mean is -18.53%; the three remaining positions still reserve all concurrent slots.
- Next backfill targets the earliest unresolved position, `E5vU1XBZ...`. The concurrent risk budget is not a cumulative daily loss cap; a separate session drawdown breaker remains necessary.


### Fifth session-4 portfolio position recovered

- The fifth bounded backfill targeted `E5vU1XBZ...`, recovered 16 new unique TradeEvents (15 Helius credits), and expanded the path to 40 continuous post-entry states.
- It resolved via the hard-loss path: previous observed mark -4.85%, trigger -22.82% (a -17.97 pp gap), next eligible exit -33.84% (another -11.02 pp trigger-to-fill deterioration).
- Portfolio status after this recovery: 5 resolved, 3 unresolved/open, 65 abstained. Mean resolved return -21.60%; worst -69.44%.
- The remaining unresolved candidates are `3mQ4gdbN...`, `5suWwwJp...`, and `HSvYMW6S...`. The next workflow reuses the prior broad-gap backfill for 5suW and targets the earliest unresolved position, without repeating that scan.


### Sixth session-4 backfill pass

- Backfill targeted `3mQ4gdbN...`, recovered 42 new unique TradeEvents for 21 Helius credits, and completed the requested slot window.
- The recovered position exited via hard-loss cap at -11.04% net.
- The earlier broad-gap technical backfill for `5suWwwJp...` was merged into the same tape; its portfolio-sized replay resolved near breakeven at -0.06% (the separate $1 fixed-stake technical pilot had a different +53.70% result due to stake-dependent fees/impact and must not be conflated).
- Session-4 portfolio now has 7 resolved, 3 unresolved/open, and 63 abstentions. Resolved mean is -17.01%; five hard-loss exits and two adaptive-trailing exits.
- Remaining open positions: `8MVJ7JMV...` (trigger observed but no successor fill), `3hoWyNoP...` (no post-entry state), and `HSvYMW6S...` (no exit trigger observed). The next bounded recovery targets 8MVJ.
- A scan charged 21 credits at the 10,000-transaction budget despite the previous 20-credit request reserve. The per-request reserve is now 25 credits; total run caps remain 120.


### Seventh session-4 portfolio position recovered

- Backfill targeted `8MVJ7JMV...`, recovered 384 new unique TradeEvents (106 Helius credits; pagination incomplete but the exit path was covered).
- The path expanded from 3 to 678 post-entry states; the previously unresolved hard-stop trigger now has a successor fill at -6.57% net after a -8.70% trigger mark.
- Session-4 portfolio now has 8 resolved, 3 unresolved/open and 62 abstentions. Resolved mean -15.71%; 6 hard-loss exits and 2 adaptive-trailing exits.
- Remaining unresolved positions: `3hoWyNoP...`, `A1sZgMdN...`, and `HSvYMW6S...`. The next bounded backfill targets 3hoWy.


### Eighth session-4 portfolio position recovered

- Backfill targeted `3hoWyNoP...`, recovered 14 new unique TradeEvents (16 Helius credits; complete slot window), and expanded the path from zero to 42 continuous post-entry states.
- It resolved via hard-loss cap at -62.89% net after a +10.17% peak; the trigger mark was -62.93%.
- Session-4 portfolio now has 9 resolved, 3 unresolved/open and 61 abstentions. Resolved mean -20.95%; 7 hard-loss exits and 2 adaptive-trailing exits.
- Remaining open positions: `A1sZgMdN...`, `HSvYMW6S...`, and `61CF7MHU...`. The next bounded backfill targets A1sZg.


### Ninth session-4 portfolio position recovered

- Backfill targeted `A1sZgMdN...`, recovered 28 new unique TradeEvents (17 Helius credits; complete slot window), and expanded the path from zero to 35 post-entry states.
- It resolved via hard-loss cap at -13.06% net after a -11.73% trigger mark.
- Session-4 portfolio now has 10 resolved, 3 unresolved/open and 60 abstentions. Resolved mean -20.16%; 8 hard-loss exits and 2 adaptive-trailing exits.
- Remaining open positions: `Gu9SE4RV...` (trigger but no successor), `HSvYMW6S...` (no exit trigger), and `61CF7MHU...` (no post-entry state). The next bounded backfill targets Gu9SE4RV.


### Tenth session-4 portfolio position recovered

- Backfill targeted `Gu9SE4RV...`, recovered 276 new unique TradeEvents (108 Helius credits; complete slot window), and expanded its path to 331 states.
- It resolved via hard-loss cap at -12.83% net after a -15.19% trigger mark.
- Session-4 portfolio now has 11 resolved, 3 unresolved/open and 59 abstentions. Resolved mean -19.49%; 9 hard-loss exits and 2 adaptive-trailing exits.
- The three unresolved positions are now `ADdFeM7m...`, `HSvYMW6S...`, and `61CF7MHU...`.
- The tenth workflow selected three targets while only one could fit inside the 120-credit cap; the first used 108 credits and the other two were not scanned. The zero-page status is now explicitly reported as credit-guard stopped, and future runs are limited to one target per cap.
- The next bounded backfill targets ADdFeM7m.


### Eleventh session-4 portfolio position recovered

- Backfill targeted `ADdFeM7m...`, recovered 5 new unique TradeEvents (13 Helius credits; complete slot window), and expanded the path from zero to 6 states.
- It resolved via hard-loss cap at -12.86% net after a -8.56% trigger mark.
- Session-4 portfolio now has 12 resolved, 3 unresolved/open and 58 abstentions. Resolved mean -18.94%; 10 hard-loss exits and 2 adaptive-trailing exits.
- Remaining unresolved positions: `HSvYMW6S...`, `7y4wYK3n...`, and `61CF7MHU...`. The next bounded backfill targets HSvY.


### Twelfth session-4 portfolio position recovered

- Backfill targeted `HSvYMW6S...`, recovered 24 new unique TradeEvents (14 Helius credits; complete slot window), and expanded the path from 2 to 55 post-entry states.
- It resolved via hard-loss cap at -60.04% net after a -60.12% trigger mark.
- Session-4 portfolio now has 13 resolved, 3 unresolved/open and 57 abstentions. Resolved mean -22.10%; 11 hard-loss exits and 2 adaptive-trailing exits.
- Remaining open positions: `7y4wYK3n...`, `61CF7MHU...`, and `HavEyyvK...`. All three currently have no executable post-entry reserve path. The next bounded backfill targets 7y4w.


### Twelfth session-4 portfolio position recovered

- Backfill targeted `HSvYMW6S...`, recovered 24 new unique TradeEvents (14 Helius credits; complete slot window), and expanded the path from 2 to 55 continuous post-entry states.
- It resolved via hard-loss cap: trigger mark -60.12%, next eligible exit -60.04%. The previous replay had left this position unresolved because only two post-entry states were available.
- The concurrent-risk replay now reports 13 resolved, 3 unresolved/open and 57 abstentions; mean resolved net return -22.10%, 11 hard-loss exits and 2 adaptive-trailing exits. The cumulative session-risk replay reports 13 resolved, 3 unresolved and 57 abstentions; mean resolved net return -14.23%, all 13 exits hard-loss exits.
- The cumulative session-risk replay's realized net PnL is approximately -$0.41, with approximately $0.46 of terminal unresolved stake still unpriced. The remaining three open positions have no executable post-entry state and continue to reserve all three slots.
- Remaining unresolved positions in the current concurrent-risk replay: `7y4wYK3n...`, `61CF7MHU...`, and `HavEyyvK...`. The next bounded backfill should target the earliest actually opened unresolved position; do not backfill abstained candidates as if they were positions.
- Recovery run: [run 51979244024](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979244024), artifact 17923824584. No live trading.


### Thirteenth session-4 portfolio position recovered

- Backfill targeted `7y4wYK3n...`, recovered 32 new unique TradeEvents (33 Helius credits; complete slot window), and expanded the path from zero to 37 continuous post-entry states.
- In the concurrent-risk replay it exited via adaptive trailing v2: peak +17.95%, trigger +12.41%, trailing boundary +13.49%, next eligible fill +9.34% net. The trigger-to-fill gap was -3.07 percentage points. This is a real profit-protection example, but not evidence of overall positive expectancy.
- The concurrent-risk replay now has 14 resolved, 3 unresolved/open and 56 abstentions; mean resolved return -19.86%, with 11 hard-loss exits and 3 adaptive-trailing exits (two profitable, one losing). The cumulative session-risk replay has 14 resolved, 3 unresolved and 56 abstentions; mean resolved return -13.80%, all 14 exits hard-loss, realized net PnL about -$0.42, and about $0.45 unresolved stake still unpriced.
- Remaining unresolved positions in the concurrent-risk replay: `61CF7MHU...`, `HavEyyvK...`, and `AU35oSA...`; all retain the three slots. Next recovery targets the earliest actually opened unresolved position, `61CF7MHU...`.
- Recovery run: [run 51979634081](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979634081), artifact 17924242063. No live trading.


### Fourteenth session-4 portfolio position recovered

- Backfill targeted `61CF7MHU...`, recovered 4 new unique TradeEvents (17 Helius credits; complete slot window), and expanded the path from zero to 6 continuous post-entry states.
- It resolved via hard-loss cap. The concurrent-risk sizing replay exited at -9.84% net; the cumulative session-risk sizing replay exited at -18.44% net. The difference is stake-dependent fee/impact and sizing, not a different price path.
- Concurrent-risk portfolio now has 15 resolved, 3 unresolved/open and 55 abstentions; mean resolved return -19.19%, with 12 hard-loss and 3 adaptive-trailing exits. Cumulative session-risk portfolio has 15 resolved, 3 unresolved and 55 abstentions; mean resolved return -14.11%, all hard-loss exits, realized net PnL about -$0.44 and about $0.44 unresolved stake unpriced.
- Remaining unresolved positions in the concurrent-risk replay: `HavEyyvK...`, `AU35oSA...`, and `3fnzcEs3...`. All three retain the portfolio slots. Next backfill targets `HavEyyvK...`.
- Recovery run: [run 51980329089](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980329089), artifact 17924975613. No live trading.


### Fifteenth session-4 portfolio position recovered

- Backfill targeted `HavEyyvK...`, recovered 52 new unique TradeEvents (15 Helius credits; complete slot window), and expanded the path from zero to 54 continuous post-entry states.
- It resolved via hard-loss cap at -15.71% net under concurrent-risk sizing and -20.75% under cumulative session-risk sizing; stake-dependent impact explains the difference.
- Concurrent-risk portfolio now has 16 resolved, 3 unresolved/open and 54 abstentions; mean resolved return -18.97%, with 13 hard-loss and 3 adaptive-trailing exits. Cumulative session-risk portfolio has 16 resolved, 3 unresolved and 54 abstentions; mean resolved return -14.52%, all hard-loss exits, realized net PnL about -$0.45 and about $0.44 unresolved stake unpriced.
- Remaining unresolved positions in the concurrent-risk replay: `AU35oSA...`, `3fnzcEs3...`, and `EdgeViyr...`. All three retain the portfolio slots. Next backfill targets `AU35oSA...`.
- Recovery run: [run 51980810253](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980810253), artifact 17925195143. No live trading.


### Sixteenth session-4 portfolio position recovered

- Backfill targeted `AU35oSA...`, recovered 49 new unique TradeEvents (14 Helius credits; complete slot window), and expanded the path from zero to 86 continuous post-entry states.
- It resolved via hard-loss cap at -13.88% net under concurrent-risk sizing and -17.87% under cumulative session-risk sizing; the difference is stake-dependent fee/impact.
- Concurrent-risk portfolio now has 17 resolved, 3 unresolved/open and 53 abstentions; mean resolved return -18.67%, with 14 hard-loss and 3 adaptive-trailing exits. Cumulative session-risk portfolio has 17 resolved, 3 unresolved and 53 abstentions; mean resolved return -14.72%, all hard-loss exits, realized net PnL about -$0.46 and about $0.44 unresolved stake unpriced.
- Remaining unresolved positions in the concurrent-risk replay: `3fnzcEs3...`, `EdgeViyr...`, and `6jp9eHta...`. All three retain the portfolio slots. Next backfill targets `3fnzcEs3...`.
- Recovery run: [run 51981123648](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981123648), artifact 17925140747. No live trading.


### Seventeenth session-4 portfolio position recovered

- Backfill targeted `3fnzcEs3...`, recovered 39 new unique TradeEvents (40 Helius credits; complete slot window), and expanded the path from zero to 54 continuous post-entry states.
- It resolved via hard-loss cap at -15.99% net under concurrent-risk sizing and -28.06% under cumulative session-risk sizing; stake-dependent fee/impact explains the difference.
- Concurrent-risk portfolio now has 18 resolved, 3 unresolved/open and 52 abstentions; mean resolved return -18.52%, with 15 hard-loss and 3 adaptive-trailing exits. Cumulative session-risk portfolio has 18 resolved, 3 unresolved and 52 abstentions; mean resolved return -15.46%, all hard-loss exits, realized net PnL about -$0.47 and about $0.43 unresolved stake unpriced.
- Remaining unresolved positions in the concurrent-risk replay: `EdgeViyr...`, `6jp9eHta...`, and `8vp9eH...`. All three retain the portfolio slots. Next backfill targets `EdgeViyr...`.
- Recovery run: [run 51981447285](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981447285), artifact 17925106507. No live trading.


### Eighteenth session-4 portfolio position recovered

- Backfill targeted `EdgeViyr...`, recovered 4 new unique TradeEvents (13 Helius credits; complete slot window), and expanded the path from zero to 8 continuous post-entry states.
- It resolved via hard-loss cap at -8.56% net under concurrent-risk sizing and -22.11% under cumulative session-risk sizing; the difference is stake-dependent fee/impact.
- Concurrent-risk portfolio now has 19 resolved, 3 unresolved/open and 51 abstentions; mean resolved return -18.00%, with 16 hard-loss and 3 adaptive-trailing exits. Cumulative session-risk portfolio has 19 resolved, 3 unresolved and 51 abstentions; mean resolved return -15.81%, all hard-loss exits, realized net PnL about -$0.48 and about $0.43 unresolved stake unpriced.
- Remaining unresolved positions in the concurrent-risk replay: `6jp9eHta...`, `8vp6XgR...`, and `6Fd5qru...`. All three retain the portfolio slots. Next backfill targets `6jp9eHta...`.
- Recovery run: [run 51981802192](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51981802192), artifact 17923894896. No live trading.


### Twenty-first merged session-4 recovery and adaptive combined v3 result

The v3-priority backfill, v2-priority batch and D6f pilot were merged deterministically. The original 6,220 TradeEvent rows remain the source base; 2,572 unique historical events were added after deduplication, with 2,431 duplicate rows merged. The twenty-first recovery then added 30 unique events to `8J3CMZS...` (71 continuous states) and 20 to `p2kjBb7...` (48 states). The former exited at -9.86% / -10.76% (concurrent/cumulative risk) via hard-loss cap; the latter at -6.25% / -7.15% via flow invalidation.

Adaptive combined v3 now has 28 resolved, 3 unresolved and 42 abstentions under concurrent-risk sizing (mean -9.04%, worst -54.07%, realized net PnL about -$0.84), and 29 resolved, 3 unresolved and 41 abstentions under cumulative session-risk sizing (mean -8.30%, worst -17.53%, realized net PnL about -$0.51). Three unresolved positions still reserve capacity: `DZwJpvj...`, `AvxNBD...`, `BWMcP6...`. This is still negative expectancy and unresolved exposure, not an approved trading strategy.

[Merge/recovery run 51983880962](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51983880962), artifact 17926231856. No live trading.
