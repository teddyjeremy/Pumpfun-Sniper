# Point-in-time creator prior-sell history audit — sessions 4–5 (2026-12-26)

## Executive conclusion

A creator's previous selling behaviour is a strong predictor of whether that same creator sells a later launch in these two chronological sessions.

The key cross-session test uses only prior information: for each session-5 launch, creator history includes all confirmed session-4 launches and only earlier session-5 launches. The creator's current launch is excluded from its own history.

- In session 5, creators with at least one prior launch and at least one prior creator-sell launch sold their current launch in **26/33 cases (78.8%)**, across 17 unique creators.
- Repeat creators with prior launches but no prior creator sell sold their current launch in only **2/356 cases (0.56%)**, across 47 unique creators.
- First-time creators sold their current launch in **62/139 cases (44.6%)**.

Session 4 showed the same separation: 22/49 (44.9%) for prior sellers versus 2/704 (0.28%) for repeat creators with no prior sells. This is a promising creator-behaviour prior, not a direct profitability signal or approved hard veto.

## Reproducibility

- Workflow [51997767838](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51997767838) succeeded; artifact [17930773973](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51997767838/artifacts/17930773973).
- Validation [51997767840](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51997767840) passed.
- Script: `analysis/creator_prior_sell_history_audit.py`.
- Tests: `tests/test_creator_prior_sell_history_audit.py`.
- Session-4 launch metadata + final combined events; session-5 launch metadata + raw TradeEvents; gated portfolio replay outputs.
- Creator identity is included only when launch `creator` equals `create_user`.
- Prior launch ordering is strict slot ordering. Same-slot launches are not treated as prior because transaction order may be unavailable.

## Prior creator-sell history versus current creator selling

### Session 4 — earlier session-4 launches only

| Current creator cohort | Launches | Unique creators | Current creator sells | Current sell rate |
|---|---:|---:|---:|---:|
| Prior seller (at least one prior launch with a creator sell) | 49 | 15 | 22 | 44.90% |
| Repeat creator, no prior sells | 704 | 72 | 2 | 0.28% |
| First-time creator | 225 | 224 | 56 | 24.89% |

### Session 5 — session 4 plus earlier session-5 launches as prior history

| Current creator cohort | Launches | Unique creators | Current creator sells | Current sell rate |
|---|---:|---:|---:|---:|
| Prior seller | 33 | 17 | 26 | 78.79% |
| Repeat creator, no prior sells | 356 | 47 | 2 | 0.56% |
| First-time creator | 139 | 135 | 62 | 44.60% |

The effect is not simply "repeat creators sell more." Repeat creators with no prior sells almost never sold in the current launch during these captures. The sharp distinction is whether the creator has previously sold one of their own launches.

## Prior sell-rate gradient

| Prior creator sell rate | Session 4 current sell rate | Session 5 current sell rate |
|---|---:|---:|
| 0–25% (excluding zero) | 1/13 (7.7%) | 0/4 (0%) |
| 25–50% | 5/14 (35.7%) | 2/2 (100%, very small n) |
| 50–75% | No observations | 0/1 |
| 75–100% | 16/22 (72.7%) | 24/26 (92.3%) |

The high prior-sell-rate group is small but directionally consistent across sessions. In session 5 it contained 26 launches across 15 unique creators; 24 current launches had a creator sell.

## Timing of current creator sells

Among session-5 launches with a current creator sell:
- Prior-seller cohort: 5/26 first sells occurred within 2 seconds; 14/26 within 10 seconds.
- Repeat never-sold cohort: 0/2 within 2 seconds; 2/2 within 10 seconds.
- First-time creators: 12/62 within 2 seconds; 37/62 within 10 seconds.

Prior sell history predicts whether the creator sells again more clearly than it predicts the exact timing of the next sell. First-time creators also sell frequently, so lack of history is not a safe classification.

## Gated entry cohort: concrete session-5 example

Only one of the six session-5 gated entry creators had prior launch history:
- Three prior launches.
- One prior launch with a creator sell (prior sell rate 33.3%).
- Current launch creator sold 4.374 SOL before the bot entry, across five sell events.
- First current sell was observed at 1.737 seconds; bot entry was at 4.298 seconds.
- The creator continued selling after entry; another 1.149 SOL was sold through the v3 trigger.
- The bot exit was -7.03%.

The other five gated session-5 entry creators were first-time creators in the observed history:
- Three resolved trades were profitable (+18.01%, +3.42%, +13.03%).
- One remained unresolved after the creator sold 12.21 SOL before entry.
- One remained unresolved with no observed creator sell.

This illustrates why the prior-seller history is useful as a risk prior, but why current sell volume and remaining inventory must also be tracked. It also shows that creator sells do not automatically imply a losing trade.

In session 4, only three of the 28 gated entry creators had prior launch history; all three were capacity-abstained, so the entry cohort provides no resolved PnL test of the prior-history feature.

## Strategy implications — hypotheses only

Build a creator-specific risk profile with separate fields:
1. Prior launch count.
2. Prior launches with confirmed creator sells.
3. Prior creator sell rate, with minimum-history confidence.
4. Prior median time-to-first-sell and sold-token fraction.
5. Current creator SOL/token sells before entry.
6. Creator remaining token inventory at entry.
7. Current creator sell rate and share of total sell flow after entry.

Use the history as a continuous prior, not a deterministic veto:
- A repeat creator with a high prior sell rate should increase caution, reduce initial risk or require stronger confirmation.
- A repeat creator with no prior sells can receive a lower creator-sell prior, but market/flow conditions still decide.
- A first-time creator should remain an uncertainty class, not be treated as safe.
- Current pre-entry creator selling must be assessed alongside the remaining creator token inventory; partial profit-taking alone did not consistently predict a loss in the six gated session-5 entries.

Keep creator flow separate from external-wallet flow. The creator's own sells are not external participant selling.

## Next experiments

1. Extend creator profiles across all available historical sessions, preserving point-in-time ordering and creator identity confidence.
2. Test prior creator-sell history plus current pre-entry creator selling as a continuous risk modifier on identical entry candidates.
3. Compare incremental value against external net-flow and market/curve baseline; report false alarms, missed winners, and unresolved exposure.
4. Freeze definitions before opening session 6 for independent confirmation.

## Limitations

- Only sessions 4 and 5; creator launch observations are clustered by address.
- Current creator sell means at least one sell observed during the capture window, not necessarily before the bot's entry or exit.
- Session 5's gated entry cohort has only one creator with prior history.
- Creator identity mismatches are excluded; session 4 had 14 and session 5 had 4.
- Event timestamps are local receipt-time; transaction_index is missing on many events.
- A creator sale can be profitable and need not imply adverse price movement.
- This is a behaviour association, not causal proof or realized strategy expectancy.
- No live signing or real-money trading.


## Creator-level recurrence check

The result is not only driven by repeated launches from a few addresses:
- Session 4: 9/15 creators with prior sell history sold at least one current launch (60.0%), versus 2/72 repeat creators with no prior sells (2.8%).
- Session 5: 16/17 prior-seller creators sold at least one current launch (94.1%), versus 2/47 repeat creators with no prior sells (4.3%).

These are creator-level incidence rates across the session capture, not independent launch-level observations. They reinforce the persistent-behaviour hypothesis but remain based on only 15 and 17 prior-seller creators in the two sessions.


## Ungated bot-entry cohort: prior creator sellers versus first-time creators

The prior-history feature was also joined to the **ungated** v3 entry attempts, avoiding the small gated cohort:

- Ungated creator-history workflow [51998047473](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998047473), artifact [17931775348](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998047473/artifacts/17931775348).
- Ungated creator sell-pressure workflow [51998169098](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998169098), artifact [17931218034](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998169098/artifacts/17931218034).

### Session 5 entry outcomes

| Creator cohort | Entry attempts | V3 resolved | V3 wins / losses | V3 mean / median | Fixed resolved | Fixed wins / losses | Fixed mean / median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Prior creator seller | 12 | 12 | 1 / 11 | -12.42% / -13.19% | 12 | 2 / 10 | -6.90% / -10.38% |
| First-time creator | 42 | 41 | 6 / 35 | -9.89% / -10.58% | 42 | 11 / 31 | -4.13% / -6.99% |

All 12 prior-seller creators sold their current launch during the capture window. Five had already sold before bot entry. Among first-time creators, 38/42 sold during the capture window and 12/42 had sold before entry. Current creator selling by itself is therefore not enough to classify a trade as bad.

Within the 12 prior-seller entries:
- Five with creator sells before entry: 1 win / 4 losses, mean -4.78%, median -7.95%.
- Seven without a creator sell before entry: 0 wins / 7 losses, mean -17.87%, median -16.29%.

This small split suggests that a prior seller who has already distributed some inventory before entry may be less dangerous than a prior seller who still holds inventory and begins selling only after entry. It is a hypothesis, not a validated rule.

### Session 4 entry limitation

Eight session-4 entries had prior creator-seller history, but only one resolved (a loss); seven were capacity-abstained. This is insufficient to assess PnL in session 4.

### Interpretation

The prior-seller feature is more promising than a generic "creator sold" flag:
- Prior seller history predicts a current creator sell strongly across all launches.
- In session 5's actual entry cohort, the prior-seller group performed worse than first-time creators under both fixed and v3 exits.
- The effect is not a 100% rule: one of the 12 prior-seller v3 trades won, and first-time creators also frequently sold.
- The current sell's timing and the creator's remaining inventory matter. Do not treat all creator sells as equivalent.

This is an incremental risk hypothesis, not proof of positive strategy expectancy. Both cohorts still lost on average, and session 6 remains untouched.


### Direct exit-return comparison is not statistically established

Although the session-5 prior-seller entry group had worse means than the first-time group, the resolved-return distributions did not show a statistically clear separation in this small sample:
- V3 prior-seller versus first-time returns: one-sided Mann–Whitney (p=0.232).
- Fixed-baseline prior-seller versus first-time returns: one-sided Mann–Whitney (p=0.147).

Therefore the strong sell-propensity association must not be presented as a proven PnL edge. It predicts that a creator is more likely to sell again; further evidence is needed to establish whether that selling is adverse before the bot can exit.
