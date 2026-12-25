# Three-session dynamic regime walk-forward — 2026-12-24

Status: completed research replay. This is not a profitable strategy finding. No live execution, signing, or new Helius collection was used.

## Run and reproducibility

- Workflow run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51617638163
- Artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51617638163/artifacts/17781716094
- Artifact ID: 17781716094
- Source commit: 165ba82721a2ac6781581170bf620528987e9eee
- Sessions, in chronological order:
  1. Dec 22 14:35 UTC — collection run 51083999841
  2. Dec 22 16:19 UTC — collection run 51107721959
  3. Dec 22 17:19 UTC — collection run 51121288970

The workflow downloaded the existing raw artifacts, reconstructed reserve transitions, generated causal first-10-second features, ran strict-chain replay at 50/100/200/300 bps adverse slippage per side, and then ran the chronological evaluator. It made no Helius requests.

## Cohort and feature coverage

| Session | Eligible launches | Feature-bearing launches | Coverage |
|---|---:|---:|---:|
| 14:35 | 432 | 349 | 80.8% |
| 16:19 | 368 | 238 | 64.7% |
| 17:19 | 543 | 367 | 67.6% |
| **Total** | **1,343** | **954** | **71.0%** |

The pipeline emitted 19,070 causal snapshots. A launch without a usable positive-amount, positive-reserve trade event in the first 10 seconds has no feature row; this is not automatically a bearish label.

### Regime composition at the 2-second attribution checkpoint

The attribution checkpoint is 2,000ms; if absent, the evaluator uses the first available snapshot at or after 1,500ms.

| Regime hypothesis | Launches | Share |
|---|---:|---:|
| Organic expansion | 294 | 30.8% |
| Unknown / abstain | 276 | 28.9% |
| Whale impulse | 193 | 20.2% |
| Exhaustion | 112 | 11.7% |
| Distribution | 41 | 4.3% |
| Coordinated accumulation | 29 | 3.0% |
| Second wave | 9 | 0.9% |

The mix changed by session. Organic expansion rose from 27.2% to 31.9% to 33.5%; unknown fell from 34.4% to 28.2% to 24.3%; exhaustion rose to 15.5% in the last session. These are outputs of transparent, hand-weighted structural hypotheses, not calibrated probabilities or verified market truths.

## Two replay cohorts: frozen screen versus all-mint labels

The frozen cohort preserves the previous five-condition 2-second early-flow screen. It produced 25 attempts across the three sessions (13, 5, 7).

The all-mint diagnostic cohort bypasses that early-flow screen. It includes every mint with at least one first-2-second observation, then uses the same conservative hypothetical entry: first external buy after the 2-second checkpoint and at least two slots after the maximum observed first-2-second slot. It produced 960 attempts (352, 240, 368). This is a label-generation benchmark, not a proposed strategy.

### Frozen-screen cohort

| Slippage per side | Attempts | TP | SL | Unresolved |
|---:|---:|---:|---:|---:|
| 0.5% | 25 | 0 | 0 | 25 |
| 1.0% | 25 | 0 | 0 | 25 |
| 2.0% | 25 | 0 | 5 | 20 |
| 3.0% | 25 | 0 | 5 | 20 |

The old screen still has no confirmed TP on a continuous later-slot reserve chain in these sessions.

### All-mint diagnostic cohort

| Slippage per side | Attempts | TP | SL | Unresolved | Mean resolved net | Median resolved net |
|---:|---:|---:|---:|---:|---:|---:|
| 0.5% | 960 | 1 | 23 | 936 | -13.71% | -8.49% |
| 1.0% | 960 | 1 | 24 | 935 | -14.22% | -9.03% |
| 2.0% | 960 | 0 | 61 | 899 | -8.76% | -6.55% |
| 3.0% | 960 | 0 | 62 | 898 | -10.56% | -8.45% |

The resolved subset is heavily negative. The worst resolved net returns were approximately -66% to -68%, confirming that a nominal -5% stop is not a hard maximum loss when reserve states gap or execution paths are incomplete.

The unresolved rate is very high, so resolved-only win rates and means are conditional on observing a continuous exit path. They are not unbiased estimates of all-launch expectancy.

### Why so many labels remain unresolved

Across the 960 all-mint attempts:

- 657 had no external buy after the two-slot wait.
- 279 had an entry but no continuous later-slot reserve-chain TP/SL at 0.5% slippage.
- 278 had no continuous later-slot TP/SL at 1.0%.
- 242 had no continuous later-slot TP/SL at 2.0%.
- 241 had no continuous later-slot TP/SL at 3.0%.

Higher slippage causes more observed paths to cross the -5% stop threshold. The resulting increase in resolved losses is not improved data quality or better performance.

## What the regime labels say about resolved outcomes

At 1.0% slippage, the 25 resolved all-mint outcomes were:

- Organic expansion: 7 resolved, all 7 SL.
- Exhaustion: 13 resolved, all 13 SL.
- Whale impulse: 1 TP and 1 SL.
- Unknown: 2 SL.
- Coordinated accumulation: 1 SL.
- Distribution and second wave: no resolved exits.

At 2.0% slippage, there were no TPs. Organic expansion had 34 resolved exits and all 34 were SL; exhaustion had 15 SL; the remaining regimes had only 1–7 resolved outcomes each, all SL.

The one whale-impulse TP at 0.5–1.0% slippage does not survive the 2.0% slippage replay. It is one observation, not evidence of a robust whale strategy.

## Why the adaptive policy abstained

The evaluator produced zero paper candidates across all 19,070 snapshots at every slippage setting.

This is the intended conservative behaviour:

- At 0.5–1.0% slippage, no expert accumulated 20 resolved TP/SL outcomes, so the estimates remained uncalibrated and could not claim a positive edge.
- At 2.0–3.0%, organic expansion crossed the 20-resolved-observation threshold, but its resolved outcomes were 34/34 SL and 35/35 SL respectively. Its estimated utility was therefore negative.
- Other regimes remained too sparse to establish a positive edge.
- Time and unresolved outcomes were not converted into TP or SL labels.

This is not a model failure. It is evidence that the current sample does not justify a positive expected-utility entry decision.

## Reserve reconstruction quality

Exact reserve-transition summaries (zero-tolerance edges):

| Session | TradeEvent rows | Exact edges | Linked events | Isolated events | Largest component | Same-slot cross-signature links |
|---|---:|---:|---:|---:|---:|---:|
| 14:35 | 2,757 | 1,304 | 1,726 | 900 | 73 | 555 |
| 16:19 | 1,981 | 742 | 1,055 | 700 | 41 | 362 |
| 17:19 | 2,895 | 1,231 | 1,718 | 1,014 | 92 | 588 |

The reserve graph recovers meaningful same-slot order, but many events remain isolated. Exact reserve continuity is still the bottleneck for trustworthy exit labels.

## Conclusions

1. No positive dynamic strategy has been established.
2. The frozen screen has zero continuous-chain TPs across these three sessions.
3. The all-mint first-buy-after-wait diagnostic is strongly negative on its resolved subset, with 0–1 TP and 23–62 SL depending on slippage.
4. Organic expansion and exhaustion account for most resolved losses; the single low-slippage whale TP is not robust to higher slippage.
5. The model abstains on every snapshot because the evidence does not support positive conservative utility.
6. The unresolved rate and reserve-chain fragmentation prevent strong claims about total expectancy. Do not count unresolved cases as wins, losses, or zero-return exits.

## Next research priority

Do not loosen the screen or tune weights against these same three sessions. The next step is to improve missing-event and reserve-transition recovery, then freeze the model and evaluate on a genuinely later untouched session. In parallel, compare fixed, session-adaptive, coin-regime and hierarchical policies on identical entry/exit labels. Keep the first-10-second boundary, exact reserve-chain exit requirement, fees, slippage sensitivity, and abstention rule intact.

No live trading or additional Helius collection is warranted from these results.


## Follow-on model correction after this run

The archived walk-forward above used the v0.5 expert utility, which kept unresolved outcomes separate but did not yet subtract an explicit unresolved-path risk cost. A follow-on code revision adds a Beta-smoothed unresolved/time-path probability and an explicit gap-risk penalty to expert utility. It does not relabel unresolved paths as losses. That correction was added after run 51617638163, so the numerical results above do not include it; a new walk-forward is required before comparing its effect.


## Gap-risk-aware utility rerun

A second run used the updated expert utility, which now estimates the probability of an unresolved/time path with a Beta-smoothed prior and subtracts an explicit gap-risk penalty (default equal to the nominal SL amount). Unresolved outcomes remain a separate state; they are not relabelled as losses.

- Workflow run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51618279231
- Artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51618279231/artifacts/17781636157
- Artifact ID: 17781636157
- Evaluator commit: 000f91b8dd83926f59f57de4174e0977b062b241
- Workflow summary commit: 7e55435ecc7bd526f9c2a93eb75319bea3410268

The rerun produced the same 19,070 snapshots and zero paper candidates at all four slippage levels. This is expected: the earlier utility was already non-positive or uncalibrated, and the explicit gap penalty can only make the unresolved-path treatment more conservative.

At 2.0% slippage, the Beta-smoothed unresolved-path estimates after all labels were observed were approximately:
- Organic expansion: 88.2% unresolved/time path probability (260 unresolved, 34 SL).
- Exhaustion: 86.0% (97 unresolved, 15 SL).
- Whale impulse: 98.5% (191 unresolved, 2 SL).
- Coordinated accumulation: 93.5% (28 unresolved, 1 SL).
- Distribution: 95.3% (40 unresolved, 1 SL).
- Second wave: 80.0% (7 unresolved, 1 SL).

These are small-sample, model-based uncertainty estimates, not calibrated real-world execution probabilities. They reinforce the central point: reserve-chain exit evidence is too sparse to support positive conservative utility.

Validation after the gap-risk implementation: [run 51618279232](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51618279232), 35 unit tests passed.


## Archived post-entry reserve recovery audit — 2026-12-24

This audit used only the three existing GitHub collection artifacts. No new Helius request or collection run was made. The three raw ZIPs were downloaded and inspected locally (about 622 MB extracted).

### What the raw artifacts can and cannot recover

The detailed raw transaction files contain decoded Pump.fun `TradeEvent` instructions, including virtual reserve values. However, they are not a complete transaction tape:

| Session | `raw_transactions` rows | Raw reserve events after launch age 10s | Distinct launches with raw post-10s events |
|---|---:|---:|---:|
| 14:35 | 2,118 | 2,065 | 23 |
| 16:19 | 2,955 | 3,631 | 15 |
| 17:19 | 3,394 | 2,796 | 17 |

The post-10s detailed rows are concentrated in the collector's 2-second filter-passing launches. They do not provide broad exit coverage for the all-mint diagnostic cohort.

As a completeness cross-check, the lightweight `events.jsonl` summaries were mapped to non-Mayhem launches using the mint account key. For successful buy/sell transaction summaries within the first 10 seconds, the unique signatures were 2,302, 1,812 and 2,650 across the three sessions. Every one of those signatures also appeared in `trade_events.jsonl`. This supports the conclusion that the missing first-10s reserve transitions are not recoverable by simply merging the summary stream: the first-10s transaction signatures are already represented in the compact tape. The summaries themselves do not contain reserve values.

### Strict extended-exit replay

I reconstructed exact reserve chains using the original first-10s tape plus only the detailed raw `TradeEvent` records observed after 10 seconds. Entry selection remained unchanged and restricted to the first 10 seconds; exits were allowed to use any later-slot state in the same exact linear reserve chain.

Across the 303 all-mint diagnostic entry attempts (110, 72, 121 by session), only three entry chains had any later raw post-10s continuation: zero in the first session, one in the second and two in the third. Only one continuation crossed a TP/SL threshold:

- Session 17:19, mint `9sZqecfJUT2gDhYogXEJmJACLQunv6RRcHW5mT5zpump`.
- Hypothetical entry: 2.630s after launch, slot 484682019.
- First qualifying later-slot reserve state: 12.414s, slot 484682066.
- Net result: -6.59% at 200bp adverse slippage per side and -8.50% at 300bp per side.
- It was an additional stop-loss, not a take-profit.

| Slippage per side | TP | SL | Unresolved |
|---:|---:|---:|---:|
| 0.5% | 1 | 23 | 936 |
| 1.0% | 1 | 24 | 935 |
| 2.0% | 0 | 62 | 898 |
| 3.0% | 0 | 63 | 897 |

Relative to the previous replay, only the 2% and 3% rows changed, each by one additional SL. No positive edge appeared. The detailed raw artifacts therefore do not solve the exit-label bottleneck for the broad cohort.

### A separate sell-arrival observation

The all-transaction summaries do permit a limited, non-price diagnostic. For each of the 303 hypothetical entries, I looked for the first successful Pump.fun sell transaction for the same mint in a strictly later slot. This is transaction-count/timing evidence only; it does not contain sell size, trader identity, reserve impact or realized P&L.

| Session | Entries | Entries with a later-slot sell | First later-slot sell within 5s | Within 10s | Median delay |
|---|---:|---:|---:|---:|---:|
| 14:35 | 110 | 106 | 73 | 85 | 2.24s |
| 16:19 | 72 | 66 | 50 | 56 | 2.24s |
| 17:19 | 121 | 120 | 80 | 94 | 2.56s |
| **Total** | **303** | **292** | **203** | **235** | — |

This is not evidence that the first sell is a profitable exit trigger: sell transactions are common very soon after entry. A useful exit overlay would need to distinguish harmless small sells absorbed by continuing demand from growing sell depth, multiple sellers, falling buy replenishment and failed price recovery. The summary stream alone cannot make that distinction.

### Collector and replay correction

The collector source confirmed the cause: it already receives the parsed transactions, but writes compact reserve-bearing `TradeEvent` rows only through 10 seconds. After that it writes a summary without reserves, except for launches passing the separate 2-second collector filter.

I changed the collector so the compact reserve-event capture window is configurable:

- `TRADE_EVENT_CAPTURE_SECONDS=10` preserves the old behavior.
- `TRADE_EVENT_CAPTURE_SECONDS=0` records compact reserve events through the end of the collection and its completion tail for all observed non-Mayhem launches.
- This is local extraction from the same Parsed Streams notifications already being received. It does not add Helius requests or delivered-event credits; it increases local artifact size.

The collection workflow now exposes this setting and defaults it to `0`. No collection was started.

The strict replay now separates the two clocks:
- Entry remains strictly within the first 10 seconds.
- Exit observation can use the full available reserve tape with `--exit-horizon-ms 0`.
- The dynamic walk-forward workflow uses the unbounded observed exit horizon. If the archive contains only first-10s events, the result remains unchanged; future full-session tapes can produce later-slot exits without changing the entry cohort.

Validation after these changes: [workflow run 51622049674](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51622049674) completed successfully; all 37 Python tests passed, including tests that prove post-10s exits are allowed while post-10s entries remain forbidden.

### Decision

Do not tune the entry experts against the current labels. The next valid experiment is a new collection only when explicitly approved, using full-session compact reserve-event capture, then replaying first-10s entries against complete later-slot reserve paths. This is the smallest change that directly addresses the observed failure mode without increasing Helius credit usage.


### Full-horizon workflow sanity check on the archived sessions

The updated walk-forward workflow was run against the same three archived artifacts with `--exit-horizon-ms 0`:

- Workflow run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51622049567
- Artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51622049567/artifacts/17782173851

It completed successfully with 19,070 snapshots and zero paper candidates at all four slippage settings. The replay counts are unchanged from the original first-10s results, as expected: the dynamic workflow consumes the archived `trade_events.jsonl` files, which still contain only the first-10s reserve tape. It does not merge the selected-launch `raw_transactions.jsonl` files; the separate raw-transaction extension audit above found only three entry chains with later continuations and one additional SL. This run validates the new replay/workflow path; it does not substitute for collecting a full-session reserve tape.


## Fourth collection — 2026-12-25 full-session reserve tape

Collection run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51750382583  
Raw artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51750382583/artifacts/17836143698

The 30-minute Parsed Streams run plus its 10-second completion tail completed successfully with `TRADE_EVENT_CAPTURE_SECONDS=0`. It retained compact Pump.fun reserve-bearing TradeEvents through the end of the session for non-Mayhem launches. No additional Helius requests were made.

| Metric | Result |
|---|---:|
| Delivered notifications / estimated credits | 59,764 |
| Unique signatures / duplicate notifications | 59,764 / 0 |
| Detected launches | 992 |
| Mayhem launches excluded | 685 |
| Non-Mayhem launches | 307 |
| Launches with retained reserve events | 278 |
| Compact reserve events / unique signatures | 6,220 / 6,001 |
| Events at launch age <=10s | 1,415 |
| Events after launch age 10s | 4,805 |
| Mints with post-10s reserve events | 158 |
| Maximum observed launch age | 1,671.407 seconds |
| 2s collection-filter decisions | 165 (19 pass, 146 reject) |
| Failed transactions / subscription errors | 0 / 0 |
| WebSocket connections / reconnects | 7 / 6 |

All retained reserve events map to detected non-Mayhem launches; 6,219 are associated with launches eligible for the main session cohort, with one completion-tail launch excluded. Of the 307 non-Mayhem launches, 29 had no retained Pump.fun reserve event.

The new tape contains 4,805 events after the first 10 seconds, with activity observed as late as 27.9 minutes after launch. Entry features and entries remain limited to the first 10 seconds; later events are available only for post-entry reconstruction and exit research.

### Four-session walk-forward integration

The four-session workflow now includes this session after the three December 22 sessions. The first integration attempt completed reserve reconstruction and strict replay but failed because two processing loops still omitted session four. The workflow has been corrected and relaunched:

- Corrected run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792214
- Validation: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792323

Do not interpret the first attempt's partial replay as the final four-session result. Wait for the corrected run before reporting dynamic-model performance.


### Four-session chronological walk-forward — completed 2026-12-25

Corrected workflow run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792214  
Artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792214/artifacts/17837081691  
Validation: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792323

The corrected run successfully reconstructed reserve transitions, generated first-10-second causal features, replayed all four sessions with full observed exit horizons, and completed the chronological expert walk-forward. It used existing GitHub artifacts only; no Helius requests were made.

#### New session reserve graph quality

At exact zero tolerance, the December 25 reserve graph contains:

| Measure | Result |
|---|---:|
| Input TradeEvent rows | 6,220 |
| Exact reserve-transition edges | 3,023 |
| Events in linked components | 4,146 (66.7%) |
| Isolated events | 2,023 (32.5%) |
| Multi-event components | 1,123 |
| Largest component | 135 events |
| Same-slot cross-signature edges | 1,411 |
| Branch nodes / cycle components | 0 / 0 |
| Invalid zero-amount or nonpositive-reserve events | 51 |

The full-session tape materially improves the amount of observed post-entry reserve evidence, but one-third of valid events remain isolated. A linked component is not automatically a complete chain; missing intermediate swaps still prevent a valid exit path.

#### Fourth-session strict replay

Entry remained restricted to the first 10 seconds. Exits used every available later-slot event in the same exact linear reserve chain.

| Slippage per side | Attempts | TP | SL | Unresolved |
|---:|---:|---:|---:|---:|
| 0.5% | 246 | 0 | 9 | 237 |
| 1.0% | 246 | 0 | 10 | 236 |
| 2.0% | 246 | 0 | 24 | 222 |
| 3.0% | 246 | 0 | 24 | 222 |

At 1% slippage, the 246 attempts split into:
- 173 with no qualifying external buy after the two-slot wait;
- 63 with an entry but no continuous later-slot reserve state crossing TP/SL;
- 10 continuous-chain stop-losses;
- zero take-profits.

Among the 63 post-entry unresolved cases, only 14 had any continuous later-slot marks; their last observed modeled net marks ranged from about -4.72% to -1.70% (median -4.47%). The other 49 had no later continuous state at all. At 2–3% slippage, 14 of those near-stop paths cross the modeled -5% threshold and become stop-losses. This is a useful distinction: the remaining gap is not only lack of collection duration; it is also reserve-chain fragmentation.

The frozen five-condition screen passed only one of the 306 eligible launches in this session, and that attempt remained unresolved. This is not a reason to loosen the screen on the same data.

#### Four-session aggregate all-mint diagnostic

The four-session all-mint diagnostic now contains 1,206 attempts. Aggregated strict replay:

| Slippage per side | Attempts | TP | SL | Unresolved |
|---:|---:|---:|---:|---:|
| 0.5% | 1,206 | 1 | 32 | 1,173 |
| 1.0% | 1,206 | 1 | 34 | 1,171 |
| 2.0% | 1,206 | 0 | 85 | 1,121 |
| 3.0% | 1,206 | 0 | 86 | 1,120 |

The new full-session dataset adds no TP at any slippage setting. At 1% it adds ten SLs and 236 unresolved cases. At 2–3% it adds 24 SLs per setting. The one 0.5–1% TP remains the single earlier December 22 observation; it does not recur in the new session and disappears at higher slippage.

#### Four-session dynamic policy

The four-session evaluator emitted 24,002 snapshots and still produced zero paper candidates at every slippage setting (50, 100, 200 and 300 bps per side). All 24,002 decisions were abstentions. The December 25 session contributed 4,932 snapshots across 247 feature-bearing launches (306 eligible launches; 59 without first-10-second features).

The adaptive model still does not have a validated positive edge. The new session is especially important because it supplies much longer exit observation, yet its resolved outcomes are all stop-losses. The full-session tape improved label availability, but it did not reverse the performance conclusion.

#### Decision after the fourth session

1. Do not relax the first-10s entry screen or lower the evidence threshold to force trades.
2. Do not claim the strategy is profitable from resolved-only statistics; most entries remain unresolved and selection into resolved paths is non-random.
3. Prioritize the next data-quality problem: missing intermediate reserve transitions and isolated events. The collector already retains the full-session compact tape, so further work should focus on decoding completeness, same-slot ordering evidence and transaction-level event coverage—not simply extending duration again.
4. Keep the expert weights labelled as structural priors, not learned or calibrated coefficients. The model's zero-candidate result is the correct conservative outcome for this evidence.


### Four-session results — full-session exit tape (2026-12-25)

The corrected four-session workflow completed successfully:
- Workflow: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792214
- Artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792214/artifacts/17837081691
- Validation: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51756792323

#### Four-session all-mint replay

Across 1,206 attempts (352, 240, 368 and 246 by session), the aggregate strict-chain outcomes were:

| Slippage per side | Attempts | TP | SL | Unresolved |
|---:|---:|---:|---:|---:|
| 0.5% | 1,206 | 1 | 32 | 1,173 |
| 1.0% | 1,206 | 1 | 34 | 1,171 |
| 2.0% | 1,206 | 0 | 85 | 1,121 |
| 3.0% | 1,206 | 0 | 86 | 1,120 |

The new December 25 session added no take-profit at any slippage setting. At 1% it added 10 stop-losses and 236 unresolved attempts. At 2–3% it added 24 stop-losses at each setting. The single low-slippage TP remains from the December 22 data and does not recur in the new session.

For the December 25 cohort alone, 246 attempts break down at 1% slippage into 173 with no qualifying external entry buy after the two-slot wait, 63 entered but lacking a continuous later-slot TP/SL state, and 10 stop-losses. The 63 post-entry unresolved cases are particularly informative: 14 had at least one later continuous reserve mark, all ending between -4.72% and -1.70% net (median -4.47%); the other 49 had no later continuous reserve state. At 2–3% slippage, those 14 near-stop paths cross the modeled -5% threshold and resolve as additional SLs. This shows why full capture duration alone cannot eliminate unresolved outcomes: reserve-chain fragmentation remains.

#### December 25 regime attribution

At the first available attribution snapshot at or after 1.5 seconds, the 247 feature-bearing launches were classified as:

| Structural regime | Launches | 1% slippage outcomes |
|---|---:|---|
| Unknown | 99 | 1 SL; 98 unresolved |
| Organic expansion | 81 | 3 SL; 78 unresolved |
| Whale impulse | 48 | 4 SL; 44 unresolved |
| Exhaustion | 9 | 2 SL; 6 unresolved; 1 no-entry |
| Distribution | 6 | All unresolved |
| Second wave | 3 | All unresolved |
| Coordinated accumulation | 1 | No entry |

No regime produced a TP. These are small-sample classifications under hand-authored structural expert weights; they are descriptive, not calibrated probabilities. The single coordinated-accumulation example is not evidence for or against that regime.

#### Four-session adaptive model

The walk-forward emitted 24,002 snapshots across four chronological sessions. At all four slippage settings (50/100/200/300 bps per side), the policy produced zero paper candidates and abstained on all 24,002 snapshots. The December 25 session contributed 4,932 snapshots across 247 feature-bearing launches (306 eligible launches, 59 without first-10s feature rows).

This is a stronger negative result than the earlier three-session test: the new dataset contains actual post-entry reserve events extending through the collection, yet the additional continuous paths are losses rather than take-profits. It does not prove no profitable strategy exists, because unresolved paths remain highly selected and incomplete, but it provides no evidence supporting a positive strategy under the current entry and exit protocol.

**Research decision:** do not loosen the frozen screen, tune expert weights, or force trades from this same sample. The next bottleneck is exact transaction/reserve-event coverage and missing intermediate transitions—not collection duration. Preserve the current abstention behavior.
