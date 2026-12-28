# Research log — Pump.fun first-10-second sniper

Status: exploratory research only. No live trading. Mayhem-mode launches are excluded from the normal-mode strategy cohort. Strategy experiments use a fixed $1 stake per entry.

## Objective and hard constraints
- Study only the first 10 seconds after launch.
- Select a small number of launches rather than trade every launch.
- Treat price-path returns as proxies until actual $1 swap execution, fees, slippage, priority fees, latency, failed transactions, taxes and sellability are modeled.
- Keep signals causal: only information received before simulated entry may be used.
- Use later launches/sessions as holdouts; do not promote in-sample patterns as profitability.

## Data and reconstruction baseline
Previously analyzed replay: 1,242 launches total; 1,061 with decoded trade prices; 943 with at least two decoded prices; 697 Mayhem; 181 with no trades; 364 normal-mode launches with trade data.
Trade reconstruction: 17,359 decoded events; 17,250 in longest reserve-continuity chains (99.372%); 1,042 fully linked launches; 19 launches with gaps; 137 ambiguous links.
Parsed Streams notifications are confirmed-only and lack exact execution timestamps and transaction indexes. Current sub-second timing uses local notification receipt time and is provisional.

## Prior work
The preceding sections of this research log contain the first-10s flow screens, repeated-wallet analysis, time-dependent pair study, latency tests, pair sell lead-lag, group sell cascade, and matched pair-sell controls. Key conclusion: repeated-wallet co-arrival alone is not a profitable entry signal; pair-specific first sells were not consistently more damaging than matched ordinary sells. The next hypothesis was that liquidation relative to bonding-curve depth may matter more than wallet identity.

## Follow-up: all-wallet sell pressure versus bonding-curve depth — 2026-12-21

### Method
Used the existing historical replay only; no new collection. Mayhem-mode launches were excluded. The cohort contains 364 normal-mode launches with decoded trades. Only successful decoded Pump.fun TradeEvents with local receipt-time elapsed_ms in the first 10 seconds were used.

For each sell, the pre-trade virtual reserves were reconstructed from the post-trade TradeEvent:
- pre virtual SOL reserve = post virtual SOL reserve + SOL out
- pre virtual token reserve = post virtual token reserve - tokens in
- sell pressure = SOL out / pre virtual SOL reserve
- reserve-implied immediate price impact = (post SOL/token reserve ratio ÷ pre SOL/token reserve ratio − 1) × 100

Sells in the same mint within 250ms of the first sell were grouped into non-overlapping bursts. Burst sell pressure is cumulative SOL out divided by the first sell's reconstructed pre-trade virtual SOL reserve. Burst impact is calculated from the first sell's pre-trade reserve price to the last sell's post-trade reserve price, so it includes the whole burst.

For the forward response, we measured independent external buy/sell SOL flow and the first observed reserve price within 250ms, 500ms and 1,000ms after the sell/burst. These are event-observation windows, not exact millisecond quotes. A price return is available only when a subsequent trade was observed within the window.

### Cohort and immediate impact
- 364 normal-mode launches.
- 2,638 successful sell TradeEvents.
- 1,354 non-overlapping 250ms sell bursts.
- Single-sell reserve-implied impact: median -2.17%, mean -3.68%.
- Full-burst reserve-implied impact: median -3.98%, mean -5.61%.

Single-sell depth bands:

| SOL sold / pre-sell virtual SOL reserves | Sell events | Median sell SOL | Median immediate reserve-price impact |
|---|---:|---:|---:|
| <0.5% | 691 | 0.0714 | -0.33% |
| 0.5–1% | 565 | 0.3143 | -1.51% |
| 1–2% | 589 | 0.5854 | -2.84% |
| 2–4% | 507 | 1.1482 | -5.62% |
| ≥4% | 286 | 2.3428 | -10.85% |

Full 250ms burst depth bands:

| Cumulative burst SOL / starting virtual SOL reserves | Bursts | Median sells per burst | Median cumulative immediate reserve-price impact |
|---|---:|---:|---:|
| <0.5% | 212 | 1 | -0.28% |
| 0.5–1% | 161 | 1 | -1.56% |
| 1–2% | 226 | 1 | -2.87% |
| 2–4% | 355 | 2 | -5.48% |
| ≥4% | 400 | 2 | -9.96% |

This validates the mechanical measure: the larger the SOL liquidation relative to virtual SOL depth, the larger the immediate curve-price reduction. This is a reserve-implied trade impact, not a forecast of what happens next.

### What happens after a sell burst?
The unconditional results initially looked counterintuitive: high-pressure events were followed by stronger observed price recovery. To check launch-age composition, bursts were stratified by elapsed time from launch. The 500ms forward price change is from the final post-sell price in the burst to the last observed trade price within the next 500ms.

| Launch age at burst | Burst depth | Bursts | Forward observations | Median 500ms price change | Positive net SOL flow in 500ms* |
|---|---|---:|---:|---:|---:|
| 0–1s | <0.5% | 29 | 16 | +0.75% | 81.2% |
| 0–1s | 0.5–1% | 12 | 10 | +0.14% | 60.0% |
| 0–1s | 1–2% | 8 | 2 | -3.89% | 0.0% |
| 0–1s | 2–4% | 14 | 8 | +2.40% | 75.0% |
| 0–1s | ≥4% | 34 | 27 | +3.52% | 66.7% |
| 1–2s | <0.5% | 47 | 15 | -0.02% | 40.0% |
| 1–2s | 0.5–1% | 24 | 15 | -1.55% | 40.0% |
| 1–2s | 1–2% | 20 | 16 | -0.76% | 50.0% |
| 1–2s | 2–4% | 42 | 29 | -0.01% | 48.3% |
| 1–2s | ≥4% | 54 | 44 | +2.43% | 56.8% |
| 2–5s | <0.5% | 64 | 23 | +0.21% | 52.2% |
| 2–5s | 0.5–1% | 50 | 26 | -0.19% | 46.2% |
| 2–5s | 1–2% | 83 | 45 | +1.44% | 55.6% |
| 2–5s | 2–4% | 141 | 89 | +2.01% | 59.6% |
| 2–5s | ≥4% | 153 | 124 | +2.13% | 66.9% |
| 5–10s | <0.5% | 72 | 27 | +0.06% | 55.6% |
| 5–10s | 0.5–1% | 75 | 43 | +0.17% | 51.2% |
| 5–10s | 1–2% | 115 | 62 | +0.15% | 58.1% |
| 5–10s | 2–4% | 158 | 93 | +1.17% | 59.1% |
| 5–10s | ≥4% | 159 | 127 | +3.36% | 70.1% |

*Positive-flow percentage is calculated over bursts with at least one subsequent event in the 500ms window. It is a ratio of burst observations, not unique launches; multiple bursts from the same mint are correlated.*

The pattern is not “large sell → guaranteed continued decline.” In the 2–5s and 5–10s bands, higher-depth bursts are followed by a positive median observed price response more often than smaller bursts. Possible explanations include buy-side absorption, active/high-volume launch selection, and a rebound after the mechanical reserve impact. This is not evidence that large sells are bullish; the result is observational and contains repeated events per mint.

### Single sell versus multiple sells in a 250ms burst
- Single-event bursts: 728; median burst depth 1.35%; median 500ms forward price change +1.23% (362 observed); positive net flow in 65.2% of bursts with a subsequent event.
- Multi-event bursts: 626; median burst depth 3.91%; median cumulative reserve-price impact -5.88%; median 500ms forward price change +0.54% (479 observed); positive net flow in 55.7% of bursts with a subsequent event.

Multi-sell bursts have larger depth pressure and a more negative immediate reserve impact, and their median 500ms recovery is weaker than single-sell bursts. However, they are not matched by launch age, reserve depth, or market state, so this is descriptive only. It suggests a useful feature candidate: **cumulative sell pressure over a short rolling window**, not just the largest individual sell.

### First causal entry screen after a sell burst
A deliberately simple screen was tested to see whether a sell shock followed by short-window buying could create an entry opportunity:
1. Detect a 250ms sell burst with cumulative sell pressure ≥2% or ≥4% of starting virtual SOL reserves.
2. Observe the next 250ms of external flow.
3. Require positive net SOL flow in that confirmation window.
4. Enter at the first observed trade after the confirmation window.
5. Keep only the earliest eligible signal per mint, so there is at most one candidate per coin.

Results are price-path proxies, not executable trades:

| Screen | Unique mints | Median return +250ms | Median +500ms | Median +1,000ms | Median to last observed price by 10s |
|---|---:|---:|---:|---:|---:|
| Burst pressure ≥2%, no flow filter | 150 | +0.34% | -0.08% | -0.19% | -4.16% |
| Burst pressure ≥4%, no flow filter | 129 | +1.12% | -0.36% | -0.04% | -4.74% |
| ≥2% pressure + positive net flow | 104 | +2.43% | +1.54% | +0.93% | -3.82% |
| ≥4% pressure + positive net flow | 91 | +1.19% | +0.99% | +0.86% | -3.92% |

For the ≥2% + positive-flow cohort, the number with an observed forward price was 70 at +250ms, 76 at +500ms, 91 at +1,000ms and 98 by the last 10s observation. The ≥4% + positive-flow cohort had 63, 70, 80 and 87 observations respectively. The changing denominators matter: a missing forward trade is not a zero return.

A simplified 2.5% round-trip fee haircut (1.25% each side, matching the prior exploratory proxy) would reduce the median of the ≥2% + positive-flow cohort to approximately -0.07% at +250ms, -0.96% at +500ms, -1.57% at +1,000ms and -6.32% by the last observed 10s price. This is before actual $1 price impact, priority fees, route latency, failed sells, and other execution costs. Thus, the apparent short bounce does not survive even the simplified fee haircut at the median, and the full remaining-window path is negative.

### Conclusions from this experiment
1. Sell pressure relative to pre-trade virtual SOL reserves strongly explains the immediate mechanical bonding-curve price impact.
2. Cumulative 250ms sell pressure captures more information than raw SOL sold or wallet identity alone.
3. Multiple sells in a short burst create greater immediate reserve impact and show weaker median 500ms recovery than single-sell bursts, but the groups are not matched.
4. Large sell events are sometimes followed by recovery, especially in the 2–10s age bands. Do not treat every large sell as a bearish continuation signal.
5. A simple “large sell + positive 250ms net flow” rebound entry screen does not demonstrate profitability. The short-horizon median advantage is smaller than the simplified 2.5% round-trip fee haircut, and the remaining-window median return is negative.
6. This remains one historical collection session with receipt-time ordering, sparse price marks and correlated repeated events. No live strategy is validated.

### Next experiment
The next useful step is a **matched, per-mint event study**: compare high-pressure bursts with lower-pressure sell bursts on the same mint at similar launch age and similar starting virtual SOL depth. Then test whether buy flow after the burst is sufficient to absorb the sell in SOL terms and whether the price holds above the post-burst low. Keep one candidate per mint for any $1 simulation. Do not select thresholds on the same sample and call them validated; use a later independent collection session as holdout.


### Same-mint matched pressure comparison

To reduce launch-age and reserve-depth confounding, a second pass matched each higher-pressure 250ms sell burst to a lower-pressure burst on the **same mint**, within ±500ms, and with starting virtual SOL reserve depth within 20%. Each lower-pressure control was used at most once. Controls were 0.5–2% of starting depth; the high-pressure group was tested at ≥2% and ≥4%. Forward return was measured from each burst's post-sell reserve price to the last observed trade price within the next 500ms.

- For ≥2% high-pressure bursts: 94 matches from 541 eligible high-pressure bursts. High-pressure median forward return +1.62%, control median +0.02%, paired median difference +0.96%. High bursts had positive net SOL flow in 60.6% of matches versus 50.0% for controls.
- For ≥4% bursts: 48 matches from 322 eligible high-pressure bursts. High-pressure median forward return +2.59%, control median -0.22%, paired median difference +1.17%. Positive net flow: 68.8% versus 47.9%.
- The match coverage is low (17.4% of ≥2% candidates; 14.9% of ≥4% candidates). The matched bursts are not independent: the 94 ≥2% pairs represent fewer unique mints than pairs, with some launches contributing multiple events.
- By age, the 2–5s subgroup did **not** show a stable high-pressure advantage: for ≥2% pressure, 38 matched events across 31 mints had high median +3.18% versus control +0.88%, but paired median difference -0.58% and only 47.4% positive paired differences. For ≥4%, 20 matches across 17 mints had paired median difference -1.13%.
- The 5–10s subgroup showed larger positive paired differences (+2.07% for ≥2%, +5.60% for ≥4%), but only 42 and 21 matched events respectively, representing 30 and 20 unique mints. The remaining time to the 10s cutoff is extremely short, so this does not establish an executable sniper opportunity.

This matched comparison suggests the observed rebound after high-pressure sells is partly associated with the same-mint, same-time market state and stronger subsequent net buying. However, the result is not consistent across age bands, especially in the 2–5s interval. The price is marked from the post-burst low, so a rebound is not the same as a profitable entry: a real entry must wait for the burst and confirmation, then pay fees and survive latency. The earlier one-entry-per-mint confirmation screen remains negative after a simplified 2.5% round-trip fee haircut. Do not call the rebound a strategy edge.

The next test should focus on whether the buy flow after the sell burst is **large enough to absorb the liquidation** (subsequent buy SOL versus burst sell SOL), and whether the price makes a higher low after the burst. This must be tested with one earliest signal per mint and an explicit entry delay, not with overlapping event-level returns.


### Does subsequent buying actually absorb the sell burst?

A further pass measured external buy SOL during the 250ms, 500ms and 1,000ms after each burst, divided by the SOL sold in the burst. This is an event-level absorption ratio, not a wallet-level inventory measure. It is calculated only where at least one subsequent event was observed.

Across all bursts:
- Within 250ms, median subsequent buy SOL was 40.8% of burst sell SOL; 25.8% of bursts had buy SOL at least equal to the burst's sell SOL.
- Within 500ms, median ratio was 43.9%; 30.2% reached or exceeded full SOL absorption.
- Within 1,000ms, median ratio was 73.0%; 42.6% reached or exceeded full SOL absorption.

For high-pressure bursts (≥2% of starting depth):
- Full SOL absorption occurred in 17.9% of observed 250ms windows, 24.0% of 500ms windows and 37.8% of 1,000ms windows.
- Median buy/burst ratio was 33.9% at 250ms, 37.6% at 500ms and 62.7% at 1,000ms.

For very high-pressure bursts (≥4%):
- Full SOL absorption occurred in 12.5% of observed 250ms windows, 18.0% of 500ms windows and 29.8% of 1,000ms windows.
- Median buy/burst ratio was 30.7%, 33.3% and 49.9%, respectively.

This suggests that most high-pressure sell bursts are **not fully replenished by an equal amount of external buy SOL in the first 250ms**. Yet some show a positive reserve-price response despite buy SOL being smaller than sell SOL. That is possible because the bonding curve is nonlinear and the price responds to the net reserve change, not a one-for-one SOL replacement rule.

Do not use the condition “buy SOL ≥ burst sell SOL” as a standalone entry signal. When that condition is imposed, positive price response over the same window is partly mechanical: the price is calculated from the same reserve changes generated by those buys and sells. This would be circular confirmation, not independent predictive evidence.

The next valid confirmation test must separate:
1. **Absorption measurement:** how much external buy SOL arrives relative to burst sell SOL.
2. **Independent price structure:** after the confirmation window, does price remain above the post-burst low and establish a higher low on subsequent trades?
3. **Trade simulation:** enter only after the confirmation window, apply a fixed delay, include the 1.25% per-side fee proxy, $1 size impact and remaining time to the 10s cutoff.

No profitability claim follows from the absorption ratios.


### One-position-per-mint $1 proxy simulation after sell-pressure confirmation

The screen was carried into a TP/SL simulation to avoid judging it only by short-horizon rebound marks.

Causal rule:
1. Normal-mode only.
2. Detect a 250ms sell burst with cumulative SOL sold at least 2% (or 4%) of the first sell's reconstructed pre-burst virtual SOL reserve.
3. Observe the next 250ms; require external buy SOL to exceed external sell SOL.
4. Enter at the first observed trade after that confirmation window.
5. Keep only the earliest eligible signal per mint.
6. Exit at the first observed trade crossing TP or SL; otherwise exit at the final observed trade by 10s. Stop/target overshoots are retained.
7. Apply 1.25% fee haircut on entry and 1.25% on exit.

Results:

| Minimum burst pressure | TP / SL | Trades | Net-positive | Mean net | Median net | Fixed-$1 aggregate | Worst net |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≥2% | +5% / -3% | 98 | 38.8% | -3.49% | -5.82% | -$3.417 | -39.48% |
| ≥2% | +8% / -5% | 98 | 35.7% | -3.89% | -7.61% | -$3.812 | -39.48% |
| ≥2% | +10% / -5% | 98 | 32.7% | -3.97% | -7.79% | -$3.894 | -39.48% |
| ≥2% | +15% / -8% | 98 | 33.7% | -3.15% | -8.48% | -$3.086 | -39.48% |
| ≥2% | +20% / -10% | 98 | 34.7% | -2.49% | -6.60% | -$2.444 | -39.48% |
| ≥4% | +5% / -3% | 87 | 36.8% | -3.58% | -5.89% | -$3.117 | -39.48% |
| ≥4% | +8% / -5% | 87 | 34.5% | -3.63% | -7.71% | -$3.154 | -39.48% |
| ≥4% | +10% / -5% | 87 | 31.0% | -3.81% | -7.88% | -$3.316 | -39.48% |
| ≥4% | +15% / -8% | 87 | 33.3% | -2.62% | -8.16% | -$2.279 | -39.48% |
| ≥4% | +20% / -10% | 87 | 32.2% | -2.80% | -8.04% | -$2.435 | -39.48% |

The exit counts for the ≥2% pressure cohort were:
- TP +5 / SL -3: 37 target, 52 stop, 9 time exits.
- TP +10 / SL -5: 28 target, 54 stop, 16 time exits.
- TP +15 / SL -8: 26 target, 48 stop, 24 time exits.

For the ≥4% cohort:
- TP +5 / SL -3: 32 target, 47 stop, 8 time exits.
- TP +10 / SL -5: 25 target, 49 stop, 13 time exits.
- TP +15 / SL -8: 24 target, 42 stop, 21 time exits.

This fails as an entry strategy in the current sample. Even though the event-level matched study found short-term rebound after some large sell bursts, waiting for positive 250ms net flow and then entering did not produce positive $1 proxy results. The result is negative across all tested TP/SL pairs, with a severe stop overshoot. The fee proxy is simplified and there is still no actual swap impact, priority fee, failed transaction or sellability model; those omissions do not rescue this negative result.

**Decision:** do not promote the sell-pressure rebound screen as a candidate strategy. Retain sell pressure as a descriptive market-state/risk feature, not a buy signal. The next useful research direction is to test whether the *absence* of absorption or a lower low after a burst predicts continuation risk, and whether avoiding those states improves an independent baseline entry strategy. Use one earliest signal per mint and a later collection session as holdout.


### Does weak absorption predict continuation risk? One-first-burst-per-mint check

To avoid counting many overlapping bursts from the same coin, this test selected only the **earliest ≥2%-of-depth sell burst per mint**. It measured external buy SOL during the next 250ms divided by burst sell SOL, then entered the descriptive price-path analysis at the first observed trade after that confirmation window. It tracked terminal return to the last observed trade by 10s, the minimum price after the entry mark, and the maximum price after the entry mark. These are spot-path statistics, not executable trade results.

| 250ms buy SOL / burst sell SOL | Unique mints | Median terminal return to 10s | Median worst move after entry | Median best move after entry |
|---|---:|---:|---:|---:|
| <0.5x | 117 | -4.06% | -10.14% | +3.19% |
| 0.5–1.0x | 10 | -5.13% | -9.39% | +1.04% |
| ≥1.0x | 14 | -3.09% | -14.87% | +17.11% |

This does **not** establish weak absorption as a reliable continuation-risk filter. The full-absorption group has only 14 mints and is more volatile: larger upside excursions but also a worse median minimum drawdown. The weak-absorption group has 117 mints and still ends with a negative median path, but its terminal median is not materially worse than the small full-absorption group. The 10-mint middle group is too small to interpret.

The key issue is that 250ms buy-SOL absorption alone does not tell us whether price has formed a higher low or whether the buy flow is sustainable. A higher-low confirmation must be based on subsequent price observations after the 250ms window, not on the same trades used to compute the absorption ratio. In this single session, this feature does not rescue the sell-pressure idea. Keep it as a descriptive risk variable only; do not add it to the entry filter.


## Follow-up: sell-pressure filters on the 500ms baseline candidates — 2026-12-22

### Reconstructing the baseline cohort and coverage

Reconstructed the earlier broad 500ms baseline directly from the historical replay, using normal-mode launches only, excluding the create transaction and creator's trades. At 500ms the rule is:
- at least 5 successful external buys;
- at least 4 distinct external buyers;
- no more than 1 successful external sell.

The entry proxy is the first later external buy after 500ms. This independent reconstruction found 67 launches passing the 500ms rule and 62 with a later external buy. The previous research note recorded 68 passes and 62 later buys; the one-launch pass-count discrepancy has not yet been reconciled, so the exact candidate-generation count should be treated as provisional. Of the 62 with a later buy, 4 did not have a usable normal-mode price profile in this replay. The price-path cross-check therefore uses 58 candidates. This is an explicit coverage limitation, not a claim that the other four were losses or skipped by the strategy.

### Strictly pre-entry sell-pressure features

For each of the 58 price-simulatable candidates, sell features use only external sell events with receipt time **strictly earlier** than the first later external buy used as the entry proxy. Events with the same receipt timestamp as entry are excluded because same-slot ordering is unavailable. This avoids using a same-time sell that may have occurred after entry.

- Pre-entry sell count = number of successful external sells from launch through strictly before entry.
- Cumulative sell pressure = total external SOL sold before entry divided by the first pre-entry sell's reconstructed pre-sell virtual SOL reserve. It is zero when there are no pre-entry sells.
- Maximum single-sell pressure = largest individual external sell divided by its own reconstructed pre-sell virtual SOL reserve.
- The baseline rule already allows at most one external sell in the first 500ms; additional sells may occur between the 500ms signal and the later entry.

### Full 58-candidate comparison

All results below use one $1 stake per candidate, a 1.25% entry fee and 1.25% exit fee proxy, entry at the first observed trade associated with the first later external buy, and exits at the first subsequent observed price crossing TP or SL, otherwise the last observed price by 10 seconds. Stop/target overshoots are retained. No $1 market impact, priority fee, route latency, failed transaction, or sellability model is included.

For the +15% / -8% TP/SL diagnostic:

| Pre-entry filter | Candidates | Mean net | Median net | Net-positive | Fixed-$1 aggregate |
|---|---:|---:|---:|---:|---:|
| No extra filter (baseline) | 58 | +0.78% | -2.01% | 44.8% | +$0.454 |
| No external sells before entry | 26 | +3.34% | -0.50% | 50.0% | +$0.868 |
| Cumulative sell pressure <1% | 33 | +2.89% | -1.83% | 48.5% | +$0.953 |
| Cumulative sell pressure <2% | 36 | +2.67% | -1.90% | 47.2% | +$0.960 |
| Cumulative sell pressure <4% | 44 | +1.12% | -2.01% | 43.2% | +$0.493 |
| Maximum single-sell pressure <2% | 38 | +3.24% | -0.50% | 50.0% | +$1.233 |

These filters improve the full-sample mean in this particular TP/SL diagnostic, but median returns remain negative for every group. The mean is influenced by a small number of large winners. Thresholds were examined after seeing the data and are therefore exploratory, not pre-registered.

### Chronological split

The 58 price-simulatable candidates were sorted by launch time and split into the first 40 (earlier 70%) and last 18 (later 30%). This is a within-session split, not an independent-session holdout.

| Segment and filter | N | Mean net at +15/-8 | Median | Positive | Fixed-$1 aggregate |
|---|---:|---:|---:|---:|---:|
| Earlier 40: baseline | 40 | -0.76% | -2.01% | 45.0% | -$0.302 |
| Earlier 40: no pre-entry sells | 17 | +0.65% | -1.83% | 47.1% | +$0.110 |
| Earlier 40: cumulative pressure <2% | 23 | -1.24% | -2.05% | 39.1% | -$0.284 |
| Earlier 40: max single pressure <2% | 25 | -0.04% | -1.97% | 44.0% | -$0.011 |
| Later 18: baseline | 18 | +4.20% | -2.10% | 44.4% | +$0.757 |
| Later 18: no pre-entry sells | 9 | +8.42% | +12.34% | 55.6% | +$0.758 |
| Later 18: cumulative pressure <2% | 13 | +9.57% | +15.31% | 61.5% | +$1.244 |
| Later 18: max single pressure <2% | 13 | +9.57% | +15.31% | 61.5% | +$1.244 |

The later segment is much stronger than the earlier segment even without a filter. The no-sell filter's fixed-$1 aggregate in the later segment is essentially identical to the unfiltered baseline (+$0.758 versus +$0.757), despite reducing the candidate count from 18 to 9. The pressure filters have better later-segment results, but this may be a regime effect and the thresholds were selected after inspecting the sample. The early segment does not show a consistent improvement for cumulative pressure <2%.

### Interpretation

1. Sell pressure may help describe risk among the baseline candidates, but the present sample does not establish a robust exclusion rule.
2. No pre-entry external sells is the clearest simple filter in the full sample, but its later-segment aggregate does not improve over the unfiltered baseline; it mostly halves the number of trades.
3. Cumulative pressure <2% and max individual pressure <2% appear stronger in the later segment, but the late-session performance uplift is also present in the unfiltered baseline. The filter result is not independent validation.
4. The negative median despite positive mean shows that the apparent aggregate result is skewed by large winners. A strategy assessment must include tail losses, actual execution, and the distribution of outcomes, not just mean return.
5. The prior +15/-8 stop/target combination is held fixed here as a comparison setting; it is not reselected or validated by this test.
6. The 500ms pass-count discrepancy (68 in the prior note versus 67 in this reconstruction) must be reconciled before freezing the baseline cohort.

### Decision and next test

Do not promote a sell-pressure filter to the strategy yet. The next pass should:
- reconcile the 67-versus-68 baseline pass count and identify the exact differing mint;
- preserve the 62 later-entry candidates and explicitly report all 4 without usable price paths;
- run a per-candidate audit of the 500ms buy/sell counts, entry timestamp, pre-entry sell pressure and exit path;
- test the filter on a new collection session without changing thresholds;
- add a conservative $1 curve-impact model and realistic route latency before any paper-trading promotion.

Added reproducible script: `analysis/baseline-sell-pressure-crosscheck.py`. It accepts the replay's `coin_windows_10s.jsonl` and `price_movement_profile.json`, reports the full candidate coverage, strict pre-entry sell features, fixed-$1 fee-proxy results, and chronological split.


### Added entry-delay stress test — 2026-12-22

A separate delay pass tested the baseline, no-pre-entry-sell filter, and cumulative pressure <2% filter at 0ms, 100ms, 250ms and 500ms after the first qualifying external buy. For each delay, entry is the first observed price mark at or after entry-event receipt time plus delay. TP +15% / SL -8% and 1.25% fees per side were held fixed. Candidates with no price mark after the delay were excluded and the executable count is reported.

| Delay | Baseline N / mean net | No-pre-entry-sell N / mean net | Pressure <2% N / mean net |
|---:|---:|---:|---:|
| 0ms | 58 / +0.78% | 26 / +3.34% | 36 / +2.67% |
| 100ms | 56 / -2.34% | 25 / -4.05% | 34 / -3.07% |
| 250ms | 55 / -1.08% | 25 / -2.72% | 34 / -1.96% |
| 500ms | 55 / -5.30% | 25 / -12.09% | 34 / -8.85% |

The filters' apparent zero-delay advantage disappears under even a 100ms delay. At 500ms, both filters underperform the unfiltered baseline. This is a stress test on local receipt timestamps, not a measurement of actual route latency; the price mark after the delay can occur later than the nominal delay. Nevertheless, the result strongly cautions against promoting a filter whose apparent advantage depends on immediate entry.

The chronological split is even less encouraging:
- Earlier 40 candidates: baseline mean -0.76% at zero delay, versus -3.53% at 100ms and -6.01% at 500ms. No-sell filter: +0.65% at zero delay, -7.04% at 100ms and -14.49% at 500ms.
- Later 18 candidates: baseline +4.20% at zero delay, +0.65% at 100ms and -3.58% at 500ms. No-sell filter: +8.42% at zero delay, +2.31% at 100ms and -6.97% at 500ms.
- Pressure <2% later segment: +9.57% at zero delay, +5.73% at 100ms, +6.77% at 250ms and -1.15% at 500ms. This remains a tiny 13-candidate, post-hoc subgroup and does not validate the threshold.

**Decision:** the no-sell and low-pressure filters are rejected as strategy improvements for now. At most, they are descriptive candidate-quality variables for a future, pre-registered test on a new session. The current first-10s sniper baseline itself is highly sensitive to entry delay.

Added reproducible script: `analysis/baseline-sell-pressure-latency.py`.


### Sell-count breakdown among the baseline candidates

The 58 price-simulatable baseline candidates had the following number of external sells strictly before entry:
- Zero sells: 26 candidates; +15%/-8% mean net +3.34%, median -0.50%, 50.0% net-positive, fixed-$1 aggregate +$0.868.
- One sell: 17 candidates; mean net -2.32%, median -3.55%, 29.4% net-positive, aggregate -$0.395.
- Two or more sells: 15 candidates; mean net -0.12%, median +1.88%, 53.3% net-positive, aggregate -$0.018.

Cumulative pressure buckets were non-monotonic:
- 0 pressure (no sell): 26 candidates, mean +3.34%.
- 0–1%: 7 candidates, mean +1.22%.
- 1–2%: 3 candidates, mean +0.22%.
- 2–4%: 8 candidates, mean -5.84%.
- ≥4%: 14 candidates, mean -0.27%.

The 2–4% bucket is the weakest, but each pressure bucket is small and the ≥4% bucket includes both strong winners and losses. This does not justify a universal monotonic pressure threshold. The one-sell subgroup is notably weak, but the two-or-more-sell subgroup is not worse on mean; this may reflect different entry timing, launch activity and survivorship. Keep the bucket analysis descriptive only.

The baseline cross-check scripts were amended to explicitly require `mayhem_mode == false` on every decoded TradeEvent, in addition to using normal-mode price profiles. A separate count check found the 67 baseline passes were all normal-mode under this event flag, so the previously reported 67-versus-68 discrepancy is not explained by Mayhem inclusion. The one-launch discrepancy with the earlier 68-pass note remains unresolved.


### Entry-time confounding check for the no-sell filter

The no-pre-entry-sell group enters earlier than the group with sells:
- All 58 candidates: median entry time 994ms after launch.
- No pre-entry sells (26): median 692ms.
- Exactly one pre-entry sell (17): median 1,040ms.
- Two or more pre-entry sells (15): median 1,679ms.
- Cumulative pressure <2% (36): median 803.5ms.

Thus, the no-sell filter is not isolating sell pressure alone; it also selects candidates whose first later external buy arrives earlier, leaving more time for the 10-second price path to develop. This is a confounder for the apparent zero-delay improvement.

Within entry-time bands, the no-sell vs any-sell comparison is mixed and several cells are tiny:
- 500–750ms: no-sell 15 candidates, mean +5.93%; any-sell 4, mean -10.31%.
- 750–1,000ms: no-sell 2, mean +1.92%; any-sell 8, mean +1.36%.
- 1,000–1,500ms: no-sell 3, mean +9.72%; any-sell 6, mean -5.02%.
- 1,500–2,000ms: no-sell 4, mean -0.80%; any-sell 7, mean -3.77%.
- 2,000–3,000ms: no-sell 1, mean -7.46%; any-sell 4, mean +2.55%.
- 3,000–10,000ms: no-sell 1, mean -24.48%; any-sell 3, mean +11.80%.

The apparent benefit is concentrated in early-entry subgroups and reverses in later, very small subgroups. This is not enough to establish an independent sell-pressure effect. The next model would need to compare candidates at similar entry times and reserve depth, preferably with more launches and a separate session. Do not interpret no-sell as causal evidence of better demand.


### Entry-time and reserve-depth matched no-sell comparison

To reduce the entry-time confound, the 26 no-pre-entry-sell candidates were matched one-to-one against candidates with at least one pre-entry sell. Matching required:
- entry receipt times within ±250ms;
- entry virtual SOL reserve depth within 20%;
- each control used at most once.

A greedy nearest match produced 21 pairs. At zero added delay, the matched no-sell group had mean net +0.34% and median -1.97%; controls had mean -1.80% and median -5.97%. The mean paired difference was +2.14 percentage points, median paired difference +1.33 points, with 61.9% of pairs favouring no-sell. This is a modest relative difference in a small sample; the no-sell group's own mean was near zero and its median remained negative.

Delay sensitivity on the same matched pairs:
- +100ms: 20 usable pairs; no-sell mean -2.37%, control -3.17%, mean paired difference +0.80 points; 70% of pairs favoured no-sell.
- +250ms: 20 pairs; no-sell -0.61%, control -1.35%, mean paired difference +0.74 points; 70% favoured no-sell.
- +500ms: 20 pairs; no-sell -4.83%, control -1.16%, mean paired difference -3.66 points; only 45% favoured no-sell.

This is the strongest evidence so far that absence of pre-entry selling may contain some relative information after controlling approximately for entry time and reserve depth. But the matched no-sell cohort is still not profitable on average after 100–250ms delay, and the relative advantage reverses at 500ms. Matching is across different launches in the same collection session, not a randomized comparison; there are only 21 pairs, and reserve depth/time do not control for buyer concentration, price acceleration, launch regime or hidden wallet relationships.

**Decision:** keep “no pre-entry sell” as a candidate feature for a future pre-registered test, not as an active filter. Its value is currently a small relative difference in a small sample, and it does not overcome the latency problem. Added reproducible script: `analysis/match-baseline-no-sell.py`.


## Follow-up: early buyer concentration and second-wave persistence — 2026-12-22

### Method and coverage

Used the existing replay only; no new collection and no live trading. Mayhem-mode launches were excluded. The historical windows contain 466 normal-mode launches used to build prior-wallet appearance history; 364 have usable normal-mode price profiles. Reconstructed the 500ms baseline using successful external buys/sells, excluding the create transaction and creator:
- at least 5 external buys by 500ms;
- at least 4 distinct external buyers;
- no more than 1 external sell;
- entry proxy = first later external buy after 500ms.

There are 58 candidates with a later external buy and a usable 10-second price path. The unresolved 67-versus-68 baseline-pass discrepancy remains. Results below use a fixed +15% / -8% TP/SL diagnostic, $1 per trade, 1.25% fee proxy on entry and exit, and the first observed spot-price mark after the entry event plus the stated delay. This is not an actual $1 swap simulation.

Buyer features:
- first-window buyers: successful external buyers from 0–250ms;
- second-window fresh buyers: distinct external buyers from 250–500ms who were not already buyers in the 0–250ms window;
- early concentration: largest first-500ms buyer's SOL volume divided by total first-500ms external buy volume;
- prior-wallet share: fraction of first-500ms buyers who had already appeared as an external first-500ms buyer in at least one earlier normal-mode launch in this replay. The history is chronological and includes normal-mode launches without usable price paths.

### Simple concentration did not explain outcomes

The positive-return and negative-return candidate groups had similar first-500ms buyer counts and concentration:
- Positive outcomes (26): mean 6.85 distinct buyers, mean largest-buyer share 38.4%, mean first-500ms external buy volume 7.73 SOL.
- Non-positive outcomes (32): mean 6.56 distinct buyers, mean largest-buyer share 40.0%, mean first-500ms external buy volume 5.28 SOL.

A largest-buyer share ceiling of 40% retained 37 candidates, but the zero-delay mean was only +0.31%, median -2.27%, and 45.9% net-positive. At 100ms the mean was -1.36%. There is no evidence here for a simple “more buyers” or “no dominant buyer” rule. Early buy volume was somewhat higher among winners, but it was not a stable standalone discriminator.

The prior-wallet share screen (at most half of first-500ms buyers previously seen in earlier normal launches) retained 32 candidates. Its mean/median net results were:
- 0ms: +5.48% / +13.67%;
- 100ms: +1.40% / +2.55%;
- 250ms: +2.69% / +12.56%;
- 500ms: -3.84% / -2.82%.

This is a post-hoc threshold and a same-session analysis. Its apparent advantage weakens with delay and becomes negative at 500ms. Do not use prior-wallet share as an active rule.

### Second 250ms window: exactly one fresh buyer

A more interesting pattern appeared when the first 500ms was split into two 250ms windows. Among the 58 candidates:
- No fresh buyer in 250–500ms: 35 candidates.
- Exactly one fresh buyer in 250–500ms: 10 candidates.
- Two or more fresh buyers in 250–500ms: 13 candidates.

With TP +15% / SL -8% and the 1.25%-per-side fee proxy:

| Fresh buyers in 250–500ms | N | Mean net at 0ms | Median | Net-positive | Mean at 100ms | Mean at 250ms | Mean at 500ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| None | 35 | -2.62% | -5.84% | 37.1% | -4.06% | -3.36% | -4.36% |
| Exactly one | 10 | +6.34% | +14.67% | 60.0% | +5.27% | +8.59% | +3.11% |
| Two or more | 13 | +5.67% | +2.29% | 53.8% | -3.82% | -2.90% | -14.10% |

The exactly-one group had 6 target exits, 2 stop exits and 2 time exits at zero delay. At 500ms it had 5 target, 3 stop and 2 time exits; only half the trades were net-positive, although the group mean remained +3.11% and median +5.77%.

The direction of the result appeared in both parts of the same-session chronological split:
- Earlier 40: exactly-one group N=8; mean +6.14% at zero delay, +4.88% at 100ms, +9.04% at 250ms and +2.37% at 500ms.
- Later 18: exactly-one group N=2; mean +7.14% at zero delay and +6.08% at 500ms. This is far too small to count as a holdout.

The exact-one group had a median entry time of about 902ms, earlier than the no-second-window-buyer group (about 1,416ms). Entry timing could therefore explain part of the difference. The second-window price change itself was modest in the exact-one group (median approximately +0.30% from the last observed 0–250ms price to the last observed 250–500ms price), so the result is not obviously just a large immediate price chase. Price marks are sparse, however, and this comparison is still receipt-time based.

### Matched control check

To reduce entry-time and liquidity-depth confounding, each exact-one candidate was greedily matched to one no-second-window-buyer candidate:
- entry receipt times within ±250ms;
- pre-entry virtual SOL reserve depth within 20%;
- each control used at most once.

All 10 exact-one candidates found a match. The matched $1 proxy results were:

| Added entry delay | Exact-one group mean / median | Matched controls mean / median | Mean paired difference | Median paired difference | Pairs favouring exact-one |
|---:|---:|---:|---:|---:|---:|
| 0ms | +6.34% / +14.67% | -0.37% / -6.22% | +6.71 pp | +0.95 pp | 70% |
| 100ms | +5.27% / +12.66% | -2.00% / -6.53% | +7.27 pp | +1.72 pp | 90% |
| 250ms | +8.59% / +13.75% | -2.25% / -6.53% | +10.84 pp | +3.16 pp | 90% |
| 500ms | +3.11% / +5.77% | -4.39% / -10.36% | +7.51 pp | +1.85 pp | 60% |

This is the strongest buyer-behaviour hypothesis from the current baseline cohort. Matching makes it less likely that the whole difference is simply earlier entry or deeper reserves. It does not control for launch regime, buyer wallet quality, creator behaviour, price path before entry, or other hidden differences. The matching is greedy and only 10 pairs; the median paired advantage is much smaller than the mean.

The one second-window buyer was not a repeat co-arrival cluster: across the 10 cases, that wallet had appeared in zero or one earlier normal-mode launch's first-500ms buyer set. This suggests the candidate feature is a fresh follow-on buyer arriving after the initial burst, not a known recurring wallet group.

### Interpretation and decision

1. First-500ms buyer count and top-buyer concentration alone do not provide a useful simple filter in this sample.
2. Prior-wallet recurrence share is not stable enough to promote; the apparent improvement weakens under delay and turns negative at 500ms.
3. Exactly one fresh buyer in the 250–500ms interval is a promising **hypothesis**. It outperformed a small matched control group through the tested delay stresses, but the sample is only 10 pairs and the condition was discovered after examining the data.
4. The two-or-more-buyer group did not behave like a stronger version of the one-buyer group. Its 100–500ms results deteriorated sharply. Do not collapse the feature into “more second-window buyers is better.”
5. No active strategy filter is approved. Do not tune this further on the same 58 candidates and call it validation.

Important limitations remain: Parsed Streams timestamps are local confirmed-notification receipt times, not exact chain execution times; transaction index is unavailable for same-slot ordering; price marks are sparse; and the proxy still omits actual $1 curve impact, priority fees, route latency, failed transactions and sellability. Even the positive matched result is not evidence of executable profitability.

**Next research step:** preserve the exact condition as a pre-registered candidate—one fresh external buyer in 250–500ms, after the existing 500ms baseline has been satisfied—and test it unchanged on a later independent collection session. Do not start that collection until explicitly requested. Added reproducible script: `analysis/buyer-persistence-analysis.py`.


### Audit of the 10 exact-one cases: wallet novelty and buyer size

The 10 candidates each had exactly one external TradeEvent from one fresh wallet in the 250–500ms window; none of these 10 had multiple buy instructions from that second-window wallet in the interval. The second-window buy size was small in most cases (median 0.0865 SOL; observed range approximately 0 to 1.98 SOL). Thus, the pattern is not simply a large second-wave capital injection.

A notable post-hoc split appeared in the first-500ms buyer history: all 6 target-hit cases had prior-wallet share at or below 20%, while all 4 non-positive cases had prior-wallet share above 20%. This may mean the exact-one second-window feature is partly proxying for a broader launch whose initial buyers are less recycled. It is a 10-case separation discovered after looking at outcomes, not a validated threshold. The earlier time/depth matched comparison did not match prior-wallet share, so it does not isolate the second-window arrival from this possible confound.

A sensitivity match adding a prior-wallet-share tolerance of 0.20 to the entry-time and reserve-depth matching retained 9 pairs. The exact-one group remained stronger on average at the tested delays, but the tolerance was chosen after seeing the data and the match remains greedy and tiny. This is only a robustness note, not independent confirmation. Do not add a 20% prior-wallet-share cutoff to the strategy.


## Transaction-level audit correction: second-window buyer size and price timing

The detailed audit is recorded in `research/BUYER_PERSISTENCE_TRANSACTION_AUDIT.md`. It confirms that the original 10-candidate exact-one group has 6 TP, 2 SL and 2 time exits in the zero-delay proxy, but exposes two material weaknesses: one qualifying second-window buy was only 0.000000962 SOL, and the median first-observed-price change had already reached +27.62% by 250ms. The median 250–500ms price change was only +0.30%. Thus, most of the first repricing preceded the additional buyer; this is at most a continuation-confirmation hypothesis, not an early launch signal.

A minimum-contribution sensitivity sweep was non-monotonic and highly sample-sensitive. The 0.05 SOL variant retained six candidates, all in the earlier chronological segment, with no later-segment observations. The earlier matched comparison did not control for prior-wallet share or pre-500ms price movement. No buyer-count threshold or minimum SOL contribution is approved as an active strategy rule. Keep the condition as a pre-registered candidate for a future independent session only. All results remain spot-path proxies, not executable $1 trade results.


## Fresh second-window buyer exit follow-through

The transaction-level audit was extended to trace the qualifying 250–500ms buyer through the remainder of the first 10 seconds. Seven of the ten qualifying wallets later sold 100% of their reconstructed qualifying-buy token amount; median first-sell delay was 2,625ms. All six TP cases had a later full exit by that wallet. The seven post-sell price observations had median changes of -0.09%, -0.48% and -0.16% at +250ms, +500ms and +1,000ms. The buyer therefore should not be assumed to be a durable holder or an independent dump predictor. It may be a short-horizon momentum participant. See `research/BUYER_PERSISTENCE_TRANSACTION_AUDIT.md` for the complete audit and limitations.


## Fresh-buyer exit vs ordinary sell matched audit

A same-mint matched comparison was run on the seven exact-one-fresh-buyer launches where that wallet later sold within the first 10 seconds. Controls were ordinary external sells by other wallets on the same mint, with SOL sell size within 0.5x–2x, pre-sell virtual SOL reserve depth within 20%, and nearest event within a symmetric ±250ms, ±500ms or ±1,000ms window.

The ±500ms window produced only three matched pairs; ±1,000ms produced five. At ±500ms, median paired forward-price differences (fresh-buyer sell minus ordinary control) were +4.21pp at +250ms, +2.08pp at +500ms, and -0.15pp at +1,000ms. The target sell was better in 3/3, 2/3 and 1/3 pairs respectively. At ±1,000ms, the median paired differences were +5.71pp, +2.08pp and +0.72pp, but the longer symmetric window is less temporally precise and can select a control before the target.

Reserve-implied instantaneous curve impact was similar between target and control sells: at ±500ms, target median -1.19% versus control -1.51% (n=3); at ±1,000ms, the same medians (n=5). Across all seven target sells, median reserve-implied impact was -0.331%. One 2.3383 SOL target sell represented 4.95% of pre-sell virtual SOL reserves and implied -9.65% instantaneous curve impact, yet observed spot price rose 18.74% over the following 500ms. The wallet-specific exit is therefore not a reliable unique dump signal; sell size relative to curve depth is a more general descriptive variable.

Only 2–5 matched pairs are available, the symmetric matching permits controls before target events, forward paths overlap, and price marks are sparse. Do not create a fresh-buyer-specific exit alarm or claim an execution edge. Full details: `research/FRESH_BUYER_EXIT_MATCHED_CONTROL.md`.


## Cross-sectional sell size vs curve depth (normal mode, first 10s)

The historical replay contains 2,376 successful external sell TradeEvents across 217 normal-mode mints (Mayhem, creator and create transactions excluded). Sell size divided by pre-sell virtual SOL reserve has a clear monotonic relationship with reserve-implied instantaneous curve impact: median impact progresses from -0.008% for 0–0.1% sell/depth to -12.64% for sells above 5% of reserve depth. However, subsequent observed spot movement is not monotonic: the 5%+ bucket's median forward move is +0.59% at +250ms, +0.24% at +500ms and +0.11% at +1,000ms. Smaller buckets often have more negative forward medians. These event-level observations are correlated within mints and irregularly sampled; this does not mean large sells are bullish. The distinction is that sell/depth estimates immediate mechanical impact but is not a reliable standalone directional predictor. Do not make it a threshold exit rule. Full table and limitations: `research/SELL_SIZE_VS_CURVE_DEPTH_FIRST_10S.md`.

Next research question: test whether independent buy absorption and price recovery after a sell distinguish temporary curve impact from sustained selling pressure, strictly within the first 10 seconds.


## Post-sell buy absorption test (first 10s)

A follow-up-flow test was run on normal-mode mints with a first external sell in the first 10 seconds. In the 177 mints with a usable +500ms-to-+1,000ms price interval, 62 had positive net SOL flow in the first 500ms after the sell (mean subsequent move +1.07%, median 0.00%, positive 25.8%); 115 had zero/negative net flow (mean -0.25%, median 0.00%, positive 26.1%). At least one follow-up buy was associated with mean +1.64% and 31.2% positive returns (n=77), versus -0.89% and 22.0% without a follow-up buy (n=100). The median was 0.00% in every group. All-sell event-level cross-check (1,879 observations) had positive net flow mean +0.47% and 35.0% positive vs -0.61% and 28.3% for non-positive flow, but observations are correlated. This is a weak, outlier-sensitive association, not a validated signal. Do not activate an absorption rule. Full methods and caveats: `research/POST_SELL_ABSORPTION_FIRST_10S.md`.


The post-sell absorption report was extended with a multiple-buyer sensitivity. At least two distinct external buyers in the first 500ms after a sell occurred in 49 of 177 first-sell mints; the mean next-500ms move was +3.12%, median 0.00%, and positive-return rate 32.7%, versus -0.51%, median 0.00%, and 25.2% for all other cases. The stricter condition of at least two buyers plus positive net flow had n=38, mean +2.86%, median 0.00%, positive 28.9%. These are weak, outlier-sensitive differences, not a rule. Do not select a two-buyer threshold from this one session.


## Sell absorption and recovery sequence — 2026-12-22

A per-mint event study tested whether a qualifying external sell (at least 1% of pre-sell virtual SOL depth and at least a 1% reserve-implied price decline) was absorbed by independent buyers in the next 500ms and then recovered in the following interval. Only the first qualifying sell per mint was used. Of 153 mints, 149 had the two required later price marks. In 38 cases, at least two distinct buyers and positive net SOL flow appeared in the first 500ms; the median immediate move to the first observed mark at/after +500ms was +5.39%. But the strictly later move from the first mark at/after +500ms to the first mark at/after +1,000ms had mean -1.72%, median 0.00%, and only 11/38 positive. The no-follow-up-buyer group (N=77) had mean -0.95%, median 0.00%, and 16/77 positive in that later interval. The immediate rebound is not independent confirmation because flow and price are measured over the same window. The multi-buyer group also experienced larger sell shocks (median immediate impact -7.59% vs -4.04% for no-buyers), so this is not a matched comparison. Do not promote this as an entry rule. Full method and caveats: `research/SELL_ABSORPTION_RECOVERY_SEQUENCE_FIRST_10S.md`.


The same first-sell cohort was also checked from the first observed +1,000ms mark out to +2,000ms, +3,000ms and +5,000ms. The 2+ buyer / positive-net group had median returns -0.62% (N=38), -1.74% (N=37) and -2.42% (N=34), respectively; only 11/34 were positive at the +5,000ms mark. The any-positive-flow group had median -0.12% (N=51), -1.96% (N=49) and -3.64% (N=43). This does not show a durable absorption edge; mean results were outlier-sensitive and observed marks were sparse. Full horizon table is in `research/SELL_ABSORPTION_RECOVERY_SEQUENCE_FIRST_10S.md`.

## Matched sell-absorption controls and price-hold check — 2026-12-22

An independent rerun from the existing replay artifact's `price_movement_profile.json` tested whether the multi-buyer positive-net-flow group held a price floor better than comparable sells with no follow-up buyers. The first qualifying sell per mint required at least 1% of pre-sell virtual SOL depth and at least a 1% reserve-implied decline. The independent extraction produced 170 qualifying sells and 148 mints with both later marks; this differs from the earlier sell-absorption report's 153 qualifying / 149 usable cases and group counts 38 / 51 / 77 / 21. This cohort discrepancy is unresolved, so the two analyses must not be combined as if they were exact replications.

In the independent 148-mint cohort, 42 cases had at least two distinct buyers and positive net SOL flow in the first 500ms, while 77 had no follow-up buyers. The multi-buyer group held above its post-sell price mark through the observed +500ms-to-+1,000ms interval in 29/42 cases (69.0%), versus 13/77 (16.9%) for no-buyer cases. But the multi-buyer group also had a larger median sell shock (-8.81% versus -5.30%).

A greedy one-to-one match controlled for launch age (±500ms), reserve-implied sell impact (±3pp) and pre-sell virtual SOL depth (±20%), yielding 26 pairs. Price hold occurred in 16/26 multi-buyer cases and 5/26 controls (14 multi-buyer-only versus 3 control-only). However, subsequent returns did not show a stable advantage: the matched median paired difference was +0.37pp from +500ms to +1,000ms, 0.00pp from +1,000ms to +2,000ms, +4.81pp to +3,000ms and +2.24pp to +5,000ms; paired means were highly outlier-sensitive and often negative. Match-sensitivity checks retained the price-hold association but did not establish consistent forward returns.

Decision: multi-buyer positive flow may describe short-term defence of a sell shock, but it is not an entry trigger. Do not activate a sell-absorption strategy. First reconcile the 153/149 versus 170/148 extraction difference. Reproducible script: `analysis/sell-absorption-matched-audit.py`; full report: `research/SELL_ABSORPTION_MATCHED_CONTROLS_FIRST_10S.md`.

### Sell-absorption cohort reconciliation — 2026-12-22

The 153-candidate count in the earlier sell-absorption report is now explained: in the independent `price_movement_profile.json` rerun, there are 170 first qualifying sells when all ages are allowed; excluding mints whose first qualifying sell occurred before 500ms leaves exactly 153. The cutoff is now explicit in `analysis/sell-absorption-matched-audit.py` (optional second CLI argument; default 500ms). Under the strict requirement for first observed price marks at/after +500ms and +1,000ms within the 10s launch window, only 133 of those 153 have both marks, not the earlier report's 149. The 16-case usability discrepancy remains unresolved; the old 149 result should not be merged with the new cohort.

On the 133-mark age-restricted cohort, the multi-buyer positive-net group is N=37 and the no-follow-up-buyer group is N=72. The former held above its post-sell price mark through the observed +500ms-to-+1,000ms interval in 25/37 cases (67.6%), versus 11/72 (15.3%) for no-buyer cases. A greedy match on sell age ±500ms, reserve-implied sell impact ±3pp and pre-sell virtual SOL depth ±20% produced 25 pairs. Price hold occurred in 16/25 multi-buyer cases versus 5/25 controls (14 multi-buyer-only, 3 control-only). Matched median paired forward-return differences were 0.00pp (+500→+1,000ms), +2.55pp (+1,000→+2,000ms), +5.63pp (+1,000→+3,000ms), and +7.12pp (+1,000→+5,000ms), but absolute multi-buyer median returns were -1.79%, -0.06% and -2.29% at the latter three horizons. A simple 2.5% round-trip fee haircut leaves those absolute medians negative. The tightest matching sensitivity (17 pairs) was mixed, and later horizons have small samples. This is a descriptive price-hold association, not an entry edge. Do not activate a strategy rule. Full report: `research/SELL_ABSORPTION_MATCHED_CONTROLS_FIRST_10S.md`.

### Creator attribution data-quality finding — 2026-12-22

A separate audit found that `TradeEvent.args.creator` is not stable throughout every launch window: 74 normal-mode mints had at least two distinct values in that field during the first 10 seconds. A parser that accumulates every observed `args.creator` and excludes any matching trader would wrongly remove 238 otherwise external trade events across 66 mints and 35 wallets. Creator exclusion should use the stable launch creator identity (`creator_wallet` / `is_creator_trade`), not the union of all per-event `args.creator` values. The matched sell-absorption rerun uses `is_creator_trade`. The committed wallet and baseline scripts inspected in this audit generally initialize creator identity once from the first available value, so this finding does not by itself show that those scripts share the same false-exclusion issue. Details are in `research/SELL_ABSORPTION_MATCHED_CONTROLS_FIRST_10S.md`.

### Correction: sell-absorption cohort discrepancy remains unresolved — 2026-12-22

The previous log entry overstated the reconciliation. The 500ms first-sell age cutoff explains the candidate count (170 all-age first qualifying sells; 153 with first qualifying sell at/after 500ms), but the corresponding usable cohorts are 148 and 133 respectively. Fifteen pre-500ms first-sell launches have both later marks. The earlier report's 153 candidates / 149 usable observations is therefore not explained by the cutoff alone.

The earlier flow-group partition (38 multi-buyer positive-net, 77 no-buyer, 21 buyer/non-positive-net, 13 single-buyer positive-net; N=149) differs from the current all-age profile extraction (42, 77, 18 and 11; N=148). The no-buyer count matches but the remaining groups do not. The original script that produced the earlier table is not present in the repository, so the difference in event inclusion / wallet classification / mark handling is unresolved. Do not call the earlier 149 cohort reproduced. The age-restricted matched analysis (N=133) is a separately defined sample. Corrected report: `research/SELL_ABSORPTION_MATCHED_CONTROLS_FIRST_10S.md`.

### Sell-absorption price-mark coverage — 2026-12-22

The current profile's exact coverage stages are now recorded in the reproducible script. All-age first qualifying sells: 170 candidates, 162 with any later trade, 152 with a first mark at/after +500ms, 148 with a first mark at/after +1,000ms. With the first qualifying sell restricted to ≥500ms: 153 candidates, 145 with any later trade, 136 with a +500ms mark and 133 with a +1,000ms mark. For the 153 age-eligible candidates, 8 have no later trade, 9 have a later trade but none at/after +500ms, and 3 have a +500ms mark but no +1,000ms mark before the 10s cutoff. In the 133 usable cases, median observed mark delays are 812ms and 1,285ms after the sell, respectively. The +500ms / +1,000ms labels are threshold-crossing marks, not exact-time quotes.

The prior report's N=149 cannot be explained by the age cutoff alone. The old flow partition (38/77/21/13) also differs from current all-age profile extraction (42/77/18/11, N=148). The exact source remains unresolved because the original script is unavailable. The report and script now explicitly show these coverage stages and caveats.



## Strict early-impulse price-path audit — 2026-12-22

Completed the pending first-10-second price-path investigation using existing replay artifact `17475553911`; no new collection. Independent reconstruction of the strict first-500ms screen found 9 screen passes, but one had no subsequent external buy in the retained 10-second tape, leaving 8 entry-eligible launches. Under the first-subsequent-external-buy entry proxy and +15% / -8% first-crossing exits, 7/8 hit TP first and 1/8 hit SL first. With a 2.5 percentage-point round-trip fee proxy, mean net return was +17.96%, median +17.81%, and aggregate fixed-$1 proxy P&L +$1.437. This closely reproduces the earlier 8-trade result (+17.90% mean / +$1.432 aggregate); it is not an independent sample.

Seven of eight entry-eligible launches had an observed 8% post-entry drawdown before the 10s window ended; only 3 of those 7 reclaimed the prior high. Several winners hit the +15% target before later sharp reversals. This supports retaining a fast exit as a diagnostic, not adding a general pullback/recovery entry rule.

Delay sensitivity, moving entry to the first external buy at/after 500ms plus the stated delay: 0ms N8, 7 TP/1 SL, mean +17.96%; 100ms N8, 7/1, +15.95%; 250ms N8, 6/2, +2.65%; 500ms N7, 6/1, +12.22%. The 250ms result includes one delayed-entry collapse of approximately -56.58% net. The 500ms sample excludes one launch without a later buy, so the rows are not a smooth latency curve. On the same seven launches available at all four delays, mean net proxy returns were +17.99%, +15.69%, +11.11%, +12.22%. These are reserve-derived spot-price diagnostics, not executable $1 fills; receipt-time order is provisional, price marks are sparse, and the session is not an independent holdout.

Decision: keep the strict early-impulse screen frozen; do not add pullback/recovery or wallet-cluster rules from this sample; retain +15%/-8% only as the existing diagnostic exit pair, not as an established optimum. Record no-entry when a screen pass has no subsequent buy. The decisive next test is an unchanged independent collection session plus realistic $1 curve fills, latency, costs, failed transactions and sellability. Full report: `research/STRICT_EARLY_IMPULSE_PRICE_PATH_FIRST_10S.md`; reproducible script: `analysis/strict-impulse-price-path-audit.py`.


## Coordinated-buy timing audit — 2026-12-22

Used existing replay artifact `17475553911`, no new collection. In the reconstructed tape there were 5,679 successful external normal-mode buy TradeEvents across 466 mint keys; 351 mints had at least one external buyer after launch-creator exclusion. Among those 351, 279 had at least two distinct external buyers in the 10s window. First-to-second distinct-wallet receipt-time gap: median 4ms (p25 1ms, p75 185ms, p90 602ms); 59.9% ≤10ms, 67.0% ≤50ms, 83.5% ≤250ms, 88.9% ≤500ms, 92.8% ≤1s. Measured from the first buyer, at least two buyers appeared within 50ms in 187/351 launches (53.3%), within 250ms in 233/351 (66.4%), within 500ms in 248/351 (70.7%), and within 1s in 259/351 (73.8%).

Adjacent first-buy arrivals: 2,550/4,340 (58.8%) shared the same slot; 84.6% of same-slot adjacent pairs had receipt gaps ≤10ms (median 1ms). Different-slot adjacent pairs had median receipt gap 395ms. This supports a same-slot burst description, but transaction index and bundle metadata are unavailable, so exact order / Jito bundle / shared control cannot be inferred.

Wallet pairs that both bought the same mint within 10s on at least two launches: 9,636 pairs and 28,415 pair-launch observations; 3,628 pairs appeared on at least three launches. For pair-launch observations among pairs seen at least twice, median first-buy separation was 1,779ms; 6.9% ≤10ms, 9.7% ≤50ms, 15.8% ≤250ms, 22.2% ≤500ms, 35.1% ≤1s. Among 3,628 pairs seen at least three times, only 99 (2.7%) had at least 80% of co-buy appearances within 100ms and 185 (5.1%) within 500ms. Repeated co-buying is not the same as consistently synchronized buying.

Same-wallet rebuys: 436 wallet-mint cases had repeat buys, with 691 later buy events. Delay from that wallet's first buy: median 1,744ms; 22.0% within 500ms, 33.0% within 1s, 53.5% within 2s and 84.1% within 5s.

Decision: distinguish same-slot arrival bursts, fast new-wallet follow-through, and later same-wallet rebuys. Do not treat any as proof of coordination or add a cluster entry rule. The prior known-pair simulation lost money on its 119-mint cohort. Future independent collection should preserve slot, transaction index, reliable chain ordering, wallet funding and inventory trajectory if available. Full report: `research/COORDINATED_BUY_TIMING_FIRST_10S.md`; script: `analysis/coordinated-buy-timing-first-10s.py`.


## Coordinated wallet relationship and buy-sequence audit — 2026-12-22

Used existing replay artifact `17475553911`; no new collection. The first-10s normal-mode tape contains 3,628 recurring wallet pairs that both bought the same mint on at least three launches, representing 16,399 pair-launch observations. Several pairs show strong repeated synchrony: one pair appeared together on 10 launches with a median first-buy receipt gap of 1ms, same-slot arrivals in all 10 appearances, and a median smaller/larger first-buy size ratio of 0.89. Two other pairs involving the same three-wallet cluster appeared on 9 launches each, with median gaps of 1–2ms, all same-slot, and median size ratios of 0.86–0.91. These are candidates for deeper history checks, not proof of common ownership; same-slot order is unknown because transaction indexes and bundle metadata are unavailable.

Across 4,691 observed first buys, median size was 0.209 SOL and p90 1.412 SOL. There were 694 later buy events by already-seen wallets; median add-on size was 0.247 SOL and p90 0.893 SOL. There were 439 wallet-mint cases with repeated buys, most with exactly two buys (312). This confirms some same-wallet scaling but does not establish a universal add-on pattern.

Native transfers inside the recorded launch windows showed zero direct transfers between observed external buyers and zero source wallets funding two or more distinct observed buyers in the same mint window. There were 1,605 distinct source wallets and 1,605 distinct source-to-buyer wallet pairs, spanning 1,901 source-wallet/mint edges. This is only a narrow negative result: the artifact does not contain pre-launch funding ancestry, exchange withdrawals, or full wallet histories. It cannot establish that wallets are unrelated. Funding relationships remain unresolved.

Decision: retain the strongest synchronised pairs/trio as candidates for a separate pre-launch funding-history investigation. Do not label them insiders or commonly owned and do not add a wallet-cluster entry rule. A proper relationship test needs 1/3/7-day pre-launch SOL funding ancestry, upstream common-funder checks, fee-payer/token-account overlap, transaction indexes, and full token-account balance deltas. Full report: `research/COORDINATED_WALLET_RELATIONSHIPS_FIRST_10S.md`; reproducible script: `analysis/coordinated-wallet-relationships-first-10s.py`.


## Pre-launch wallet funding-history backfill prepared — 2026-12-22

The first-10s artifact cannot answer common-funder questions because it begins at launch. A manual-only GitHub Actions workflow was added to query the three strongest synchronised wallet candidates' pre-launch history using Helius `getTransactionsForAddress`. The query window is the seven days ending immediately before the first repeated co-buy appearance (2026-12-21 17:09:50Z); the raw transaction results retain slot, transactionIndex, fee payer, parsed native transfers and signatures. The result can be segmented into 1-, 3- and 7-day windows. This uses historical RPC backfill only: it does not start a live collector, submit transactions, or trade.

Workflow: `.github/workflows/trace-wallet-funding.yml`; script: `analysis/trace-coordinated-wallet-funding.mjs`; candidates: `research/coordinated-wallet-candidates.json`. The workflow has been committed but not dispatched, so no pre-launch funding result is available yet. After it is run from GitHub Actions, inspect the `coordinated-wallet-funding-history` artifact and compare common direct funders, transfer timing/amounts, fee-payer overlap, and upstream wallet relationships. Helius documents full transaction history, time filters, token-account inclusion and transaction indexes for this RPC method; see its `getTransactionsForAddress` documentation.


## Wallet intelligence predictive-value audit — 2026-12-22

Tested whether a wallet's earlier first-10-second launch outcomes predict its next first-buy signal. Using the existing replay artifact, 3,565 first-buy observations had a later price mark, across 237 mints and 1,421 wallets. A chronological walk-forward score used only prior wallet outcomes. Among 1,642 signals with at least two prior wallet observations, wallets with prior win rate ≥60% had a 48.4% positive next-outcome rate versus 39.4% for wallets below 60%, but mean next outcome was only +1.70% versus +2.50%; medians were -0.31% and -3.88%. Prior mean return >0 did not materially improve next outcomes.

A one-entry-per-mint fixed-$1 exit-proxy test, requiring at least three prior wallet observations and subtracting a simplified 2.5pp round-trip fee haircut, remained negative for every tested prior-wallet filter. For prior win rate ≥60%, mean net was -2.31% (TP5/SL5), -1.31% (TP10/SL5), and -0.44% (TP15/SL8) across 96 unique mints. No wallet-performance ranking is approved as an entry rule. Wallet intelligence may still help as a risk/veto feature when combined with current sell pressure, buyer breadth and net flow, but it needs independent-session validation and executable $1 curve fills. Full report: `research/WALLET_INTELLIGENCE_PREDICTIVE_VALUE_FIRST_10S.md`.


## Wallet sell behaviour audit — 2026-12-22

Analysed 3,559 wallet/mint first-buy observations across 1,420 wallets and 237 mints. Wallets with a sell in the first 10s had mean final reserve-mark return +0.30%, median -6.40%, and 35.5% positive; wallets with no sell had mean +6.41%, median +0.05%, and 50.8% positive. This raw contrast is confounded. In 3,249 same-mint pairs whose first buys were within 250ms, sold-wallet mean return was +10.42%, no-sell-wallet mean +10.90%, median paired difference 0.00pp, and no-sell was better in 50.1% of pairs: no useful matched separation. Estimated partial first sells (<80% of estimated holdings) were only 232 observations and had mean final mark +20.29%, median +3.90%, 58.2% positive; full/near-full first sells (≥80%) were 1,550 observations with mean -2.69%, median -8.34%, 32.1% positive. These are descriptive price marks, not wallet realised P&L or executable fills. Walk-forward prior sell-style groups were weak: prior median first-sell delay ≤1s produced 99 earliest-per-mint signals with mean +1.17%, median -0.43%, 38.4% positive; prior median first-sell fraction ≥80% produced 183 signals with mean -0.30%, median -3.41%, 37.7% positive. No wallet sell-style entry rule is approved. Full report: `research/WALLET_SELL_BEHAVIOUR_FIRST_10S.md`; script: `analysis/wallet-sell-behaviour-first-10s.py`.


## Realised wallet P&L predictive-value audit — 2026-12-22

Estimated within-window realised wallet P&L using decoded buy/sell SOL and token amounts with weighted-average cost basis. There were 1,782 wallet/mint positions with at least one observed sell, across 694 wallets and 217 mints. 924 positions were estimated profitable (mean realised return +22.32%, median +10.96%); 858 were non-positive (mean -11.77%, median -6.66%). This is incomplete 10-second P&L, not full wallet accounting. Walk-forward prediction of next first-buy spot outcomes was weak: wallets with prior mean realised return >0 had 737 next signals, mean next spot return -0.62%, median -6.86%, positive 34.7%; prior mean >10% had 188 signals, mean -2.99%, median -8.60%, positive 35.1%; prior profitable-position rate ≥60% had 459 signals, mean +0.19%, median -5.82%, positive 36.4%. Prior realised profitability did not predict a better next entry. Do not copy wallets based on past realised profits. Full report: `research/WALLET_REALIZED_PNL_PREDICTIVE_VALUE_FIRST_10S.md`; script: `analysis/wallet-realized-pnl-predictive-first-10s.py`.



## Reserve-relative sell pressure and post-sell net flow — 2026-12-22

Audited 2,650 normal-mode sell events across 382 mints in the first 10 seconds of the historical replay. Sell size relative to pre-sell virtual SOL reserve strongly predicts the *mechanical immediate curve impact*: median impact ranged from -0.008% for sells below 0.1% of reserve to -13.762% for sells above 5%. Later response was non-monotonic: the >5% group had a +5.637% median post-sell 500ms mark, which is not evidence that large sells are bullish and may reflect selection/recovery effects.

To avoid a same-window tautology, measured 250ms net flow after a sell and then evaluated only later marks. In the 0.1–2% pressure cohort, positive 250ms net SOL flow had 45.9% positive forward 250ms marks (283 marks; mean +3.418%, median -0.318%) versus 33.7% (368 marks; mean +0.519%, median -1.577%) for non-positive flow. At 500ms forward, the positive-flow group was 40.9% positive with median -1.083%; the non-positive group was 39.9% positive with median -1.423%. Adding at least two distinct buyers did not reliably improve this. Both medians remained negative; the mean differences are sensitive to outliers.

Decision: reserve-relative sell size is retained as a mechanical depth descriptor, not a profitable entry filter. 250ms net flow is a weak hypothesis only; no absorption rule is promoted. This is one historical session, event receipt-time order is provisional, same-slot transaction order is unavailable, and outcomes are spot reserve marks rather than executable $1 fills. Full report: `research/SELL_PRESSURE_NET_FLOW_FIRST_10S.md`; script: `analysis/sell-pressure-netflow-first-10s.py`. Scorecard updated in `research/STRATEGY_MODULE_SCORECARD_FIRST_10S.md`.



## Strict-impulse reserve-relative sell exit overlay — 2026-12-22

Replayed the frozen strict early-impulse cohort (9 screen passes, 8 entry-eligible, 1 no-entry) with an exit overlay triggered by the first post-entry sell whose SOL amount reached a chosen percentage of reconstructed pre-sell virtual SOL reserve. The base +15%/-8% exit proxy and simplified 2.5pp round-trip fee haircut were unchanged.

Baseline across 8 entries: 7 positive, mean +17.96%, median +17.81%, worst -12.07%, fixed-$1 proxy P&L +$1.4365. A 0.5% reserve sell trigger yielded mean +13.09%, 5 positive, worst -4.35%, P&L +$1.0472. A 1% trigger yielded mean +15.65%, 6 positive, worst -4.35%, P&L +$1.2522. A 2% trigger yielded mean +17.33%, 7 positive, worst -1.88%, P&L +$1.3867. A 5% trigger did not change the baseline. The 2% threshold avoided the baseline stop-loss in one launch but also exited one later winner early. This suggests a risk-control trade-off, not an improved expectancy or a validated exit.

Decision: do not promote any sell-trigger exit yet. Keep 2% reserve-relative pressure as a hypothesis for independent-session testing with delayed execution and realistic $1 curve fills. Full report: `research/STRICT_IMPULSE_SELL_EXIT_OVERLAY_FIRST_10S.md`; script: `analysis/strict-impulse-sell-exit-audit.py`.


Benchmarking the same eight entries against fixed price stops showed -3%/-4%/-5%/-6% stops all exited at the same observed losing-launch mark: mean +18.40%, median +17.81%, worst -8.52%, 7/8 positive and +$1.472 fixed-$1 proxy P&L. The baseline -8% stop gave +17.96% mean and -12.07% worst; -10%/-12% gave +17.58% mean and -15.09% worst. The nominal -3% to -6% levels were crossed between sparse observed marks, so actual fills could be worse. The 2% reserve-relative sell exit had a better worst mark (-1.88%) but slightly lower mean/P&L than the tighter fixed stops. No exit policy is selected from this eight-launch sample. The comparison is included in `research/STRICT_IMPULSE_SELL_EXIT_OVERLAY_FIRST_10S.md`; the replay script now reports fixed-stop sensitivity too.


## Independent session replication — 2026-12-22

The credit-budgeted 30-minute Parsed Streams session completed with 35,025 delivered events (estimated 35,025 credits), 854 launches, 528 Mayhem exclusions, 323 explicit normal-mode launches, and 3 unknown-mode launches excluded. It retained 1,436 successful normal-mode compact TradeEvents; 245 normal launches had at least one retained event and 78 had no compact TradeEvent coverage. Six reconnects occurred; exact gap impact remains to be audited.

The frozen Strict Early Impulse v0.3 screen (first 500ms; >=5 external buys, >=4 buyers, zero sells, >=8 SOL external volume, largest buyer >=4 SOL and >=40% of volume, creator buy <=1 SOL) passed 0/323 launches. Component counts: >=5 buys 10; >=4 buyers 17; zero sells 320; >=8 SOL external volume 3; largest buyer >=4 SOL 2; largest share >=40% 59; creator buy <=1 SOL 208. No strict entries were available. This is a failed independent replication of the previous 8-entry in-sample result; do not relax thresholds against this holdout.

The collector's separate 2-second v0.2 shortlist passed 7 launches; 5 had an external-buy entry proxy at/after 2s. With +15%/-8% reserve-mark exits and a simplified 2.5pp cost proxy, 1/5 was positive, mean -1.01%, median -2.50%, positive rate 20%, fixed-$1 sum about -$0.05. Two had no entry. This shortlist is not Strict v0.3 and should not be promoted. Full audit: `research/INDEPENDENT_SESSION_AUDIT_2026-12-22_FIRST_10S.md`; reproducible script: `analysis/independent-session-audit.py`.

Timing remains receipt-time provisional; transaction_index is null. Reserve-ratio marks are not executable $1 fills and the 2.5pp fee proxy is simplified. No live transactions or signing.

The transaction-level audit of the seven v0.2 passes found material creator flow: one launch had 12.346 SOL creator buying against 2.100 SOL external buys; another had 1.473 SOL creator selling in the first 2s and about 6.395 SOL creator sells over the first 10s before a later external buying wave produced the only positive proxy. A separate launch had 7.390 SOL external buying in the first 2s but no post-2s external-buy entry. This supports tracking creator buy/sell flow and post-screen follow-through separately; it does not justify a creator-sell veto from one session. Three wallets appeared in two shortlisted mints each, which is repeated participation only, not proof of common ownership. Details are in the independent-session audit report.


## Creator-flow cohort audit — 2026-12-22

Extended the creator-flow investigation from the seven collector-shortlist launches to all 323 explicit normal-mode launches. The retained compact TradeEvents provide creator/external trade coverage for 246 launches; 77 launches have no retained TradeEvent coverage and are not treated as zero-activity observations. Among the 246 covered launches, 56 had at least one creator sell in the first 2s and 86 had a creator sell in the first 10s. Across 141 creator sell transactions in the first 10s, the median sell size was 3.303% of the pre-sell virtual SOL reserve and the 90th percentile was 11.017%.

For the exploratory entry proxy (first external buy at/after 2s, then final available reserve-ratio mark within 10s), 62 launches had both an entry and a later mark: 11 with creator selling in the first 2s and 51 without. The creator-sell subgroup had median forward mark +12.49%, mean +12.09%, 63.6% positive; the no-creator-sell subgroup had median -0.80%, mean +2.18%, 47.1% positive. This is not evidence that creator selling is bullish: the groups are small, unmatched, selected on having a later entry/mark, and strongly exposed to activity/selection confounding. Coarse external-buy-volume strata were too small to resolve the effect (e.g. only 3 creator-sell and 3 no-creator-sell cases in the >=6 SOL band).

Decision: reject a simple creator-sell veto as unsupported. Keep creator buys/sells as separate descriptive flow fields; do not interpret creator sells as a positive signal either. The strict v0.3 failure remains unchanged. Full audit and reproducible script: `research/CREATOR_FLOW_COHORT_AUDIT_FIRST_10S_2026-12-22.md` and `analysis/creator-flow-cohort-audit.py`.


## Deep first-10s structure audit — 2026-12-22

Investigated price-breakout, pullback/reclaim, sell-absorption, accelerating-flow, wallet repeat-buy, slot concentration, reserve-depth and creator-flow interactions across the Dec 21 and Dec 22 artifacts. The analysis remained strictly inside each launch's first 10 seconds and excluded Mayhem.

A stricter breakout replay requires the entry buy to have a strictly later receipt timestamp than the signal. The prior exploratory breakout result that allowed same-timestamp events was not safe to interpret. Under the strict replay, the 1s-high breakout + 500ms external flow rule (>=2 buys, >=2 distinct buyers, net >=0.15 SOL) returned:
- Dec 21: 69 trades, mean -1.36%, median +0.90%, 50.7% positive.
- Dec 22: 19 trades, mean -0.94%, median -1.07%, 47.4% positive.

A quiet-start / second-wave variant (first-2s return <=5%, breakout +0.5% above prior 1s high, >=2 external buys from >=2 wallets and >=0.50 SOL net external buying in the trailing 500ms) had a positive zero-additional-delay spot proxy:
- Dec 21: 19 trades, mean +0.91%, median +5.75%, 68.4% positive, worst -36.14%.
- Dec 22: 8 trades, mean +3.37%, median +5.37%, 62.5% positive, worst -9.43%.

It is not a validated edge. At +100ms additional delay, Dec 21 mean fell to -4.78% while Dec 22 remained +3.37%; at +500ms the signs reversed (+2.74% / -1.45%). Eleven of 19 Dec 21 signal-to-entry pairs were in the same slot; transaction index is unavailable. The result is too small and too timing-sensitive to promote.

A corrected reserve-band check rejected an earlier 40–47 SOL idea: its first calculation used post-entry reserves (look-ahead). Using signal-time reserves removes the apparent result. Do not use that band as a rule.

Reserve-relative external sell size has a repeatable immediate mechanical effect in both sessions: median immediate price impact moves from about -0.01% for sells <0.1% of pre-sell virtual SOL reserve to about -5.9% / -5.25% for 2–5% reserve sells, and about -12.6% / -10.3% for sells >=5%. Keep this as a depth/risk descriptor, not a forward-return predictor.

Wallet repeat-buy and slot concentration features were not stable standalone predictors. Shallow cross-session regression models had negative out-of-session R² in both directions; logistic classification AUC was 0.48 Dec21→Dec22 and 0.59 Dec22→Dec21. No stable predictive transfer was established.

**Decision: no approved edge yet.** The quiet-start / second-wave pattern is retained only as a hypothesis for a future dataset with exact transaction index and lower-latency ordering. The next step is better chain ordering and realistic fixed-$1 curve execution, not another threshold tweak. Full audit: `research/DEEP_STRUCTURE_AUDIT_FIRST_10S_2026-12-22.md`.


## Post-large-sell recovery-entry replay — 2026-12-22

Tested a causal post-shock entry rule on the existing Dec 21 and Dec 22 datasets. For each mint, selected its first sell >=1% of reconstructed pre-sell virtual SOL reserve by second 8, required a later event, waited for a strictly later price mark to recover to the pre-sell price within two seconds, then entered on the first strictly later external buy. Exits were +8% TP / -5% SL or the final mark by second 10; a simplified 2.5pp round-trip cost proxy was deducted.

Dec 21: 199 eligible mints, 82 recovered, 70 entries after recovery; 35 TP, 27 SL, 7 time exits, and 1 same-receipt-time TP/SL ambiguity excluded. Non-ambiguous mean net proxy -0.43%, median +5.50%, 50.7% positive. Dec 22: 56 eligible, 17 recovered, 15 entries; 4 TP, 9 SL, 2 time exits; mean -3.27%, median -7.50%, 26.7% positive. Mean cost sensitivity: Dec 21 +0.57% at 1.5pp cost, -0.43% at 2.5pp, -1.93% at 4pp; Dec 22 -2.27%, -3.27%, -4.77%.

Decision: reject as a strategy module. The Dec 21 result is near flat at the 2.5pp proxy and flips negative with higher costs; Dec 22 is negative at every tested cost. Reserve-ratio marks, receipt-time ordering, unavailable transaction indices and lack of actual $1 curve execution remain important limitations. Full report: `research/FIRST_10S_POST_LARGE_SELL_RECOVERY_ENTRY_REPLAY_2026-12-22.md`. Supporting sell-shock audits: `research/FIRST_10S_SELL_SHOCK_RECOVERY_AUDIT_2026-12-22.md` and `research/FIRST_10S_LARGE_SELL_PER_MINT_FOLLOWTHROUGH_2026-12-22.md`.


## Atomic multi-wallet transaction and wallet-choreography audit — 2026-12-22

A transaction-level wallet audit found 23 signatures per session (Dec 21 and Dec 22) with at least two distinct external TradeEvent users trading the same mint inside one Solana transaction. In each session, 22/23 were all-buy groups. Within the first 500ms, 15 Dec 21 launches and 14 Dec 22 launches had an atomic multi-wallet buy signal. Dec 22 raw transactions verified six repeated three-wallet batch signatures: all three Pump buy instructions in each signature had distinct `user` accounts marked as signers.

Post-signal reserve-mark returns looked stronger for atomic than dispersed early buying:
- Dec 21 atomic n=15: median +23.42%, mean +37.98%, 73.3% positive; dispersed n=120: median +0.05%, mean +17.73%, 50.8% positive.
- Dec 22 atomic n=14: median +10.53%, mean +19.87%, 92.9% positive; dispersed n=32: median +2.95%, mean +10.99%, 59.4% positive.

This is descriptive and not volume-matched. A delayed-entry simulation using +8% TP / -5% SL and a 2.5pp round-trip cost proxy failed: at 100ms extra delay, Dec 21 mean net was -2.3% (40% positive) and Dec 22 -4.9% (7.7% positive). The next-observed-mark case is not an executable zero-latency fill. Do not promote batch-copying.

Dec 22 showed repeated wallet choreography:
- One three-wallet group repeated the same per-wallet buy sizes (0.782396, 0.782396, 0.584841 SOL; total 2.149633 SOL) on the same three launches.
- A second three-wallet group repeated 0.963325, 0.682641, 0.743276 SOL (total 2.389242 SOL) on those same three launches, within 0–14ms.
- A third three-wallet group repeated 0.079012, 0.059259, 0.059259 SOL (total 0.197531 SOL) on six launches.
These patterns establish repeatable transaction templates and co-participation, not common ownership. The groups had no observed sells in the first 10 seconds of the listed launches.

Across sessions, 71 Dec 22 external wallets had appeared in Dec 21; their 206 Dec 22 appearances had later median first-buy time (2,455ms vs 896ms for new-to-sample wallets), higher first-10s sell incidence (34.0% vs 21.9%), and lower buy-to-last-mark results. Prior wallet performance did not become a better entry when directly simulated: first known-wallet buys gave 31 entries, mean -0.87%, median -2.36%, 48.4% positive; baseline first external buy strictly after 0ms gave 67 entries, mean -0.43%, median +2.22%, 50.7% positive.

Decision: retain atomic multi-wallet transactions and repeated buy-size fingerprints as wallet-intelligence features for research/watchlist classification only. Do not copy the wallets or promote the feature as an entry. The apparent post-batch movement is consumed too quickly under even a 100ms delay. Funding ancestry remains unproven because pre-launch funding history is absent from the current 10-second windows. Full audit: `research/FIRST_10S_ATOMIC_MULTI_WALLET_CHOREOGRAPHY_AUDIT_2026-12-22.md`.


## 2026-12-22 — On-chain fee reconciliation

Joined Mayhem-excluded first-10s TradeEvents with raw transaction records. External trades show 95-bps protocol + ~30-bps creator (~1.25% combined) and 195-bps protocol + 30-bps creator (2.25% combined). Dec21 decoded 195-bps events expose a 1% Block0 component inside the protocol fee. Dec22 compact events show 133 external 195-bps events, all in the launch slot, but do not expose a separate block0_fee field. Some same-slot external events still carry 95 bps, so fee fields—not slot inference—must drive replay costs. buyback_fee is ~50% of protocol fee and is a subset, not additive.

Repriced the Dec21 Strict Early Impulse 8-entry in-sample replay using proportional observed fees: mean +17.48%, median +17.34%, 7/8 positive, compared with +17.96% under the flat 2.5pp proxy. All eight entry/exit events were 95+30 bps. This does not change the 0/323 independent Dec22 holdout result.

Dec22 raw subset: 412 matched external-trade transactions; 398 single-user transactions median network fee 0.000065 SOL; 14 multi-user transactions median 0.000915 SOL, with the fee payer among external buyers in all 14. Network fees belong to the transaction fee payer; do not allocate to every buyer. No strategy module is promoted. See `FIRST_10S_ONCHAIN_FEE_RECONCILIATION_2026-12-22.md` and `analysis/fee-reconciliation-first-10s.py`.


## 2026-12-22 — Fixed-$1 curve quote replay

Replaced spot-return-only proxies with a fixed-$1 hypothetical Pump buyExactSolIn quote and exact token sell quotes. Mayhem excluded; first 10 seconds only. The official Pump IDL buy quote formula matched all 441 Dec21 and 158 Dec22 matched buyExactSolIn records exactly. The constant-product sell formula matched all 2,637 Dec21 and 495 Dec22 sell records exactly. Reserve deltas matched all 7,065 Dec21 and 1,436 Dec22 first-10s events.

One first atomic multi-wallet buy batch per mint:
- Next strictly later unambiguous state: Dec21 n=15, mean +13.38%, median +10.06%, 80.0% positive; Dec22 n=13, mean +8.84%, median -2.20%, 38.5% positive.
- At +100ms: Dec21 mean -2.94%, median -7.06%, 33.3% positive; Dec22 mean -7.62%, median -8.19%, 0% positive.
- At +250ms: Dec21 mean -4.76%; Dec22 mean -7.64%.
- At +500ms: Dec21 mean -4.14%; Dec22 mean -6.43%.

Every unambiguous external buy as a diagnostic signal was negative: next-state mean -3.21% (Dec21, n=2,594) and -3.93% (Dec22, n=476); at +100ms, -4.32% and -5.22%. These are overlapping per-signal trials, not portfolio results.

Network cost scenario: 65,000 lamports per entry/exit transaction, based on the Dec22 single-external-user transaction median. A 915,000-lamport high-priority stress case makes the atomic next-state mean +3.52% / -1.02% (Dec21 / Dec22), and +100ms mean -12.80% / -17.48%.

**Decision:** atomic batches remain context/alert metadata, not a copy or entry signal. The attractive next-state spot/curve returns disappear under +100ms delay. No strategy is approved; do not tune these thresholds on the same samples. Full report and reproducible script: research/FIRST_10S_FIXED_DOLLAR_CURVE_REPLAY_2026-12-22.md and analysis/fixed-dollar-curve-replay.py.


Receipt-gap check: at a configured +100ms minimum delay, the median actual signal-to-entry receipt gap was 392ms (Dec21) and 655ms (Dec22), with p90 1,195ms and 993ms. The next-state median gaps were 2ms and 11ms, but those are observed notification gaps—not proof a bot could execute at those times. The script now reports median and p90 signal-to-entry receipt gaps.


## 2026-12-22 — Frozen Strict Early Impulse v0.3 fixed-$1 replay

Replayed the unchanged v0.3 first-500ms screen using a $1 buyExactSolIn quote and exact curve sell quote. The Dec21 screen produced 8 entry-eligible launches; Dec22 still produced 0/323 passes. Entry was modeled at the first unambiguous state strictly after the first external buy at/after 500ms.

Dec21 results: next state n=8, mean +15.31%, median +16.11%, 75.0% positive; +100ms mean +18.21%, median +15.73%, 87.5% positive; +250ms mean +1.82%, median +12.82%, 62.5% positive; +500ms mean -12.14%, median +3.59%, 50.0% positive. At 250–500ms, some delayed entries suffered stop overshoots of roughly -58% to -64%, because the model sells at the next observed curve state after crossing the theoretical -5% stop.

Decision remains unchanged: tiny in-sample sample, failed independent holdout, and strong execution timing sensitivity. Do not promote or retune. The fixed-dollar replay script includes the frozen v0.3 module.


## 2026-12-22 — Frozen holdout workflow prepared (not run)

Added a dedicated manual collection workflow with a 15-minute default and 25,000 delivered-event hard cap, bounded input ranges, confirmed Pump.fun-only Parsed Streams, Mayhem and unknown-mode exclusion, and no automatic RPC gap recovery. Added a second workflow that downloads the baseline replay artifact and a new holdout artifact, reconstructs the first-10s window, and applies the existing fixed-$1 curve replay. This second stage makes no Helius calls.

No collection was started. The existing rules remain frozen and the next session is reserved for independent validation. Full protocol: research/FROZEN_FIRST_10S_HOLDOUT_PROTOCOL_2026-12-22.md.


## 2026-12-22 — Repeated wallet cohort fingerprint and replay integrity correction

Recovered the Dec21 replay and Dec22 raw-session artifacts. Verified that replay artifact 17532273141 is a duplicate Dec21 replay, not a Dec22 independent replay: its coin-window and reconstructed-tape hashes match artifact 17475553911.

Audited the Dec21 reconstructed tape. It contains 613/20,283 decoded TradeEvent instructions (3.02%) whose decoded mint differs from the outer launch-window mint, because transactions can match multiple launch windows. Replayed analyses must filter on decoded `args.mint`. The replay builder was patched to attach only mint-matching TradeEvents and to record all matched launch mints. The recurring-wallet transfer audit was patched to avoid assigning transaction-wide native transfers to ambiguous multi-mint windows.

A repeated three-wallet cohort completed synchronized buys on nine launches: same slot 9/9, receipt-time span <=10ms 9/9, median gap 2ms, no observed sells in the first 10 seconds. Four of five SOL-quoted launches had aggregate first-buy size ~4.88888889 SOL; the fifth was 2.933333331 SOL. The first strictly later reserve-price mark through 10 seconds was lower on all nine launches (mean -19.68%, median -14.88%). This is a selected in-sample spot-path result, not a strategy. The cohort usually arrived after another synchronized buyer group and had no appearances in the retained Dec22 normal-mode compact TradeEvent sample.

The generic >=3-buyer same-slot/within-10ms cluster at or after 2s had 109 usable Dec21 paths (mean +1.62%, median -3.24%, 36.7% positive) and only four Dec22 paths (mean +5.91%, median +2.99%, 50% positive). This is not robust validation.

Corrected the candidate wallet funding-history config: the old global end time preceded the first candidate launch and missed later candidate launch windows. The new script computes 1/3/7-day windows separately for each candidate launch, uses direct-address successful transactions only, defaults to one page per wallet (maximum 3,000 full transactions / approximately 300 Helius credits), and flags truncation. It has **not** been run; no Helius credits were spent.

Full report: research/REPEATED_WALLET_COHORT_FINGERPRINT_AUDIT_FIRST_10S_2026-12-22.md. Status remains zero approved strategies.


---

## 2026-12-26 — Project status checkpoint and event-fee comparison

The four-session chronological walk-forward remains negative/inconclusive: 1,206 all-mint diagnostic attempts produced 1 TP at 0.5–1% per-side slippage, 0 TPs at 2–3%, 32–86 SLs and 1,120–1,173 unresolved attempts. The adaptive policy abstained on all 24,002 snapshots at all tested slippage settings. No strategy is approved.

The December 25 full-session reserve audit found 6,169 valid SOL-reserve events, 3,023 exact edges, 2,023 isolated events and 2,895 discontinuous adjacent pairs. Median absolute implied gap movement was 172.05 bps and p90 was 979.30 bps. Do not interpolate or treat the next observed event as a continuous executable path. Fifty-one rows across 27 mints are non-SOL quote candidates and remain outside the SOL replay; only three could be directly checked in retained raw payloads.

The Parsed Streams allowlist was updated for the current Pump curve trade and migration variants, and compact TradeEvents now retain instruction-name, quote-mint, quote-reserve and additional fee metadata. This improves future capture but does not repair old sessions.

A new archived-data workflow compares fixed 95-bps and per-event protocol-plus-creator fee modes over the same four sessions and 50/100/200/300-bps slippage settings. Run 51933795662 was in progress at this checkpoint; its result must be verified before any conclusion is added. The first event-fee test run failed because the fixture omitted fee fields from its reserve-chain event objects; the fixture was corrected in commit a068f41 and validation was queued. This was a fixture defect, not a strategy result.

**Next:** finish the fee comparison, then diagnose reserve-chain fragmentation by instruction variant, quote denomination and slot interval. Keep first-10s entries, strict-chain exits, no live execution, no threshold tuning on these four sessions, and no promotion of any current candidate. Full checkpoint: `research/PROJECT_STATUS_AND_NEXT_STEPS_2026-12-26.md`.


## 2026-12-26 — Corrected event-specific fee walk-forward

The first fee-mode run (#12) exposed a real data-join defect: reserve-chain event records contain source `input_line` but do not copy fee fields. The replay was incorrectly looking for exit fee fields on the chain record, so all event-fee exits were skipped. Fixed by joining the chain event's source line back to the original TradeEvent row. Added a regression test where the chain fixture intentionally has no fee metadata. Validation #456 passed.

Corrected four-session run #13 completed successfully: [workflow 51934093250](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51934093250), artifact [17906449102](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51934093250/artifacts/17906449102). It re-used the same four archived sessions and made no Helius requests.

All-mint strict-chain replay (1,206 attempts):
- Fixed 95 bps per side: 1 TP / 32 SL / 1,173 unresolved at 0.5%; 1 / 34 / 1,171 at 1%; 0 / 85 / 1,121 at 2%; 0 / 86 / 1,120 at 3%.
- Event-specific protocol + creator fee: 1 / 33 / 1,172 at 0.5%; 1 / 67 / 1,138 at 1%; 0 / 85 / 1,121 at 2%; 0 / 87 / 1,119 at 3%.
- At 1% slippage, event mode resolves 68 attempts (1 TP, 67 SL) versus 35 (1 TP, 34 SL) under fixed 95 bps. The extra 30 bps creator fee per side moves 33 more paths through the modeled stop threshold; it creates no additional TP.
- All 68 event-mode resolved attempts at 1% used 125 bps on both entry and exit (95 protocol + 30 creator). The single TP is still from the earliest Dec 22 session.
- Frozen screen: 26 attempts; no TP at any setting; at 2–3% five SL and 21 unresolved.
- Adaptive model: zero candidates and 24,002 abstentions in every configuration.

The less-negative mean among the event-mode resolved subset is not an improvement; the set contains 33 additional near-stop cases that remain unresolved under the lower fixed fee. Most attempts remain unresolved and cannot be treated as neutral outcomes.

**Decision:** no approved strategy; preserve frozen rules and abstention. Next: add explicit missing-exit-fee diagnostics, then analyze reserve-chain fragmentation by instruction variant, quote mint and slot distance. Full report: `research/EVENT_FEE_MODE_COMPARISON_2026-12-26.md`.


## 2026-12-26 — Archived TradeEvent metadata coverage audit

Audited the four original collection artifacts offline; no Helius calls. Across 13,853 TradeEvent rows, protocol/creator/buyback fee bps and quote_transfer_fee fields were populated on every row, but transaction_index was null on every row. The generic instruction_name was always TradeEvent; trade_instruction_name, quote_mint, virtual/real quote reserves, block0_fee, cashback and holder_rewards were absent from all historical rows.

Fee schedules were heterogeneous: 12,853 rows at 125 combined bps, 701 at 225, 238 at 195, 4 at 295, and a small remainder at 30/50/95/100 bps. Thus 943 events (6.8%) exceeded 125 combined bps; fixed 125 bps is not a valid substitute for per-event fees. buyback_fee is an allocation subset, not additive.

Found 570 quote-only candidates across 246 session-mint appearances (130, 226, 163, 51 by session). Every candidate mint had no valid SOL-reserve event in that session, but quote_mint is absent, so they remain unconfirmed non-SOL candidates and stay out of SOL replay.

The raw transaction subset matches only 5,109/13,853 TradeEvent rows (36.9%); variant counts in that subset are selected, not representative. It shows examples of buy/sell v2/v3 and exact quote-in variants, but cannot establish full-session prevalence.

Added reproducible audit script `analysis/archived_tradeevent_metadata_audit.py` and report `research/ARCHIVED_TRADEEVENT_METADATA_COVERAGE_2026-12-26.md`. The current collector already attempts to preserve transaction_index (when supplied), trade_instruction_name, quote_mint, quote reserves and additional fee fields. Old artifacts cannot be retroactively repaired.

**Next:** use a bounded future parsed-stream session specifically to validate those new metadata fields and the instruction allowlist; if transaction_index remains null, preserve that provider limitation rather than infer order. No new collection was started in this audit.


## 2026-12-26 — Reserve-chain gap breakdown by slot distance

A further offline pass reconstructed valid SOL pre/post reserve states across the same four archived tapes and compared chronological adjacent events per mint. It found 13,282 valid SOL-reserve events, 12,070 adjacent pairs, 6,149 exact transitions (50.9%) and 5,921 mismatches (49.1%).

Only 751 mismatches (12.7%) were same-slot; 5,170 (87.3%) crossed slot boundaries. Cross-slot gap sizes: 968 one-slot, 1,803 two-to-five slots, 1,504 six-to-twenty slots, and 895 over twenty slots. The median receipt-time gap for cross-slot mismatches was 1,037ms. The median absolute implied gap movement was 205.3 bps (p90 1,440.2 bps). These are diagnostics, not executable price paths.

Conclusion: missing intermediate reserve changes are the main continuity problem; null transaction indexes explain same-slot ordering uncertainty but not the majority of gaps. Possible causes include historical instruction filtering, unsupported variants, delivery gaps, quote-asset transitions and decode limitations. The old artifacts lack metadata to isolate these causes. Keep exact-chain exits and never interpolate.

Full report: `research/RESERVE_GAP_SLOT_BREAKDOWN_2026-12-26.md`. No new collection was started.


## 2026-12-26 — Uncapped full-capture collection and dynamic policy research

The Helius delivered-event cap was removed from the Parsed Streams collector and collection workflow at the user's direction. The workflow is manual-only again. A single 15-minute Parsed Streams collection was started with `trade_event_capture_seconds=0`, retaining compact TradeEvents for each admitted launch through the end of the collection session; there is no delivered-event cap. Configuration and syntax passed, and post-removal validation #493 succeeded.

Collection run: [51939600353](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939600353). At the time of this log entry, the collector was still running. The run must complete and upload its raw artifact before any new-session results are claimed.

A dynamic entry/exit research specification was added at `research/DYNAMIC_BOT_RULES_RESEARCH_SPEC_2026-12-26.md`. It turns the prior findings into testable hypotheses: demand acceleration and breadth; sell pressure relative to virtual SOL depth; buy-side absorption of sell bursts; higher-low confirmation; creator/early-wallet distribution; causal regime normalization; and exits driven by structural invalidation, flow reversal and dynamic trailing protection. No thresholds were promoted. The existing dynamic walk-forward's zero-candidate result remains a warning that the current expert priors are not yet a usable strategy.

The next analysis must use the new session to audit quote-asset and fee metadata, reserve-chain continuity, and launch coverage; then extend the dynamic replay beyond the first 10 seconds using the longer compact tape. Use actual fixed-stake curve quotes, per-event fees, network costs and signal-to-entry delays. Preserve unresolved paths separately. No live execution.


## 2026-12-26 — Run #12 completed: participant intelligence coverage audit

The uncapped 15-minute Parsed Streams run #12 completed successfully and uploaded `pumpfun-raw-51939600353-1`. The offline audit found 45,564 delivered notifications, 532 launches, 10,569 compact TradeEvent rows, 1,967 participant wallets, 135 traded mints, 133 creator values in TradeEvents, 155 launch creator values and 3,372 detailed raw transaction records. The raw subset intersects 3,312 / 10,444 unique TradeEvent signatures (31.7%) and contains 8,808 native-transfer edges plus 4,402 token-transfer edges.

Wallet recurrence is measurable at session scale: 681 wallets appeared on multiple mints, 151 on at least five, and 50 on at least ten. 59 creator values appeared on multiple launch records; one appeared on 32 launches in this short sample. These are descriptive recurrence observations, not proof of wallet skill or creator quality.

Critical audit findings: transaction_index is null on all 10,569 TradeEvent rows; block_time is null and event timestamps are local confirmed-notification receipt times; raw transaction details are selective; and TradeEvent creator matches launch creator on only 6,345 / 10,569 rows (60.0%). Resolve creator-field semantics before creator attribution. 359 Mayhem launches were excluded by collector policy.

Full coverage, caveats and next participant-intelligence tasks: `research/PARTICIPANT_INTELLIGENCE_COVERAGE_AUDIT_RUN12_2026-12-26.md`. Next: creator mismatch investigation; per-wallet event histories; cross-session point-in-time wallet profiles; creator/deployer histories; typed funding/transfer graph; then out-of-sample ablations of wallet, creator and graph intelligence versus market-flow-only baselines. No strategy promoted and no live execution.


## 2026-12-27 — Run 13 matched multi-timepoint entry-context replay

A reproducible replay was added at `analysis/run13_multitime_entry_context_audit.py` and executed against the existing Run #13 artifact by GitHub Actions run [52163918428](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52163918428). Results are documented in `research/RUN13_MULTITIME_ENTRY_CONTEXT_REPLAY_2026-12-27.md`.

The audit used the same 281-launch full-ten-minute cohort and the first five minutes of reserve history. It found 188 single linear five-minute chains, 17 fragmented/ambiguous mints, and zero conflicting duplicate transition keys. Full reserve chains are reconstructed before collapsing same-signature events to final executable states; full TradeEvent rows remain available for flow features.

The frozen comparison evaluates 500ms, 1s, 1.5s and 2s snapshots, waits two slots, and enters on the next external buy strictly before 10 seconds. It applies a $1/$58-SOL hypothetical position, 100 bps adverse slippage per side, per-event protocol/creator fees, transaction network-fee observations, +8%/-5% exits and a 60-second hard hold. Missing 60-second marks remain unresolved rather than receiving a fabricated time exit.

Only 72 mints had resolved outcomes at all four snapshots. Their mean net results were -7.44%, -10.68%, -7.11% and -8.22%, respectively. All were negative. The 1.5s point was least negative in this small matched sample but is not promoted as a rule. Across 32 pre-entry feature associations on this matched set, the strongest nominal result was 2s sell volume (rho -0.281, p 0.0169), but it failed Benjamini-Hochberg correction (q 0.542). No feature was significant after correction.

Conclusion: snapshot timing and simple early flow/price features have not produced a validated ENTER rule. This is one collection and the matched subset is selected for having both an entry trigger and resolved outcomes at every snapshot. Keep all 281 launches as controls, do not tune thresholds, and keep Session 6 sealed until the protocol and feature families are frozen. No new collection or RPC backfill was performed.


## Creator-aware strict-chain entry attribution correction — 2026-12-27

A review of the actual five-session workflow found that the strict-chain replay used for entry triggers and outcome labels did not receive `launches.jsonl`. Although the feature builder already excluded both the declared launch creator and the per-TradeEvent creator, `strict-chain-curve-replay.py` excluded only the per-TradeEvent creator. If that field changed, the declared launch creator could be counted as an external buyer and selected as an entry trigger.

The earlier S1–S5 feature-family association report and dynamic walk-forward outcomes are therefore provisional pending a corrected replay. The new strict-chain path accepts launch metadata, uses `creator_arg` (legacy `creator` fallback), excludes both identities, and fails closed for unknown launch creators when a launch file is supplied. The existing five-session workflow now passes each session's launch file. Regression tests cover changed creator roles and unknown creator identity.

The feature-family evaluator also now supports a final-session-only evaluation mode: prior sessions train the normalizer, while inferential statistics are computed only for the final holdout session. The preregistered Session 6 procedure is in [SESSION6_FEATURE_FAMILY_CONFIRMATION_PROTOCOL_2026-12-27.md](SESSION6_FEATURE_FAMILY_CONFIRMATION_PROTOCOL_2026-12-27.md).

**Next:** validate and merge this correction; rerun S1–S5 from their existing GitHub Actions artifacts only; audit creator identity coverage, no-entry abstentions, entered-unresolved outcomes and revised family statistics. Keep Session 6 sealed until that corrected development replay is complete. No new collection, RPC backfill, Session 6 access, wallet signing or live trading.


## Creator-aware replay and 60-second outcome horizon — 2026-12-27

The creator-aware strict-chain correction was merged and the archived S1–S5 walk-forward completed successfully (GitHub Actions run `52165342426`). It used no new collection or RPC calls. The corrected 100 bps all-candidate replay covered 1,318 rows with 100% declared launch-creator identity coverage: 889 no-entry abstentions, 429 entry attempts, 121 resolved (16 TP / 105 SL), and 308 entered-unresolved. Resolved-only mean was -6.20% and median -5.29%.

The creator feature family retained a positive within-session rank association across S2–S5 (rho 0.270, permutation p 0.0035, BH q 0.0175), but winner AUC was only 0.522 on the one session with both outcome classes. This is a continuous-return association, not a useful winner classifier or an ENTER rule. The other four families did not survive multiple-testing correction. Dynamic walk-forward paper candidate count remained zero across all tested slippage levels.

The unbounded TP/SL replay still does not match the short-hold sniper. A separate 60-second hard-hold replay is being added: TP/SL before the deadline, otherwise the first observed later-slot mark at/after entry + 60s is a TIME exit; missing deadline marks/fees remain unresolved. This short-hold replay will be used for the final S1–S5 feature-family audit and the preregistered Session 6 confirmation. Session 6 remains sealed until that development replay is validated. No new collection or RPC backfill.


## S1–S5 60-second deadline coverage audit — 2026-12-28

Workflow run `52235176495` completed the 60-second replay and the new exact-component coverage audit. Across 429 actual entry attempts there were 16 TP, 105 SL and 308 unresolved entries; no TIME exits occurred. The 308 unresolved entries all lacked a valid 60-second mark in the entry's exact linear reserve component.

S1/S2/S3: 99/62/95 unresolved entries respectively; none had a same-mint raw event at/after the 60-second deadline. S4: 51 unresolved, of which 41 had later same-mint raw events disconnected from the entry component and 10 had no same-mint raw event at the deadline. S5: one unresolved entry and no same-mint raw event at the deadline.

The short-hold family report therefore remained unchanged from TP/SL-only labels: 110 resolved outcomes (15 positive, 95 non-positive) and 308 entered-unresolved. The creator family had rho 0.270 (BH q 0.0175) but winner AUC 0.522; this is not a winner classifier and is not promoted as an entry signal. Do not substitute disconnected components or stale prices.

Run 13's existing approved 30-minute archive is now being tested separately with fully observed 60-second and 5-minute launch cohorts. No new collection or RPC calls. Session 6 remains sealed.


## Run 13 short-hold, multi-timepoint and 1.7x target tests — 2026-12-28

All analyses below reuse the already-collected Run 13 artifact `52148521337`; no new Helius/RPC calls.

**Fixed +8% / -5% replay with hard time exit**
- 60-second eligible cohort: 423 non-Mayhem launches; 152 actual entries; 27 TP, 122 SL, 3 TIME; mean net -4.28%, median -5.60%.
- 5-minute eligible cohort: 346 non-Mayhem launches; 120 actual entries; 19 TP, 100 SL, 1 TIME; mean net -5.05%, median -5.59%.
- Frozen early-flow screen: 21 entries at 60s (4 TP / 17 SL; mean -4.36%) and 14 entries at 5m (1 TP / 13 SL; mean -6.34%).
All actual entries in these two cohorts have resolved exits; the remaining rows in replay summaries are no-entry abstentions, not entered-unresolved positions. Model: event protocol/creator fees, 100 bps adverse slippage each side, $1 stake at $58/SOL, fixed 65,000-lamport network fee per side. Constant-product approximation only.

**Matched entry snapshots**
The first-five-minute exact-chain audit used the 281 launches with full 10-minute observation; 205 mints had trade rows, 188 had one linear chain and 17 were fragmented/ambiguous. The same 72 mints resolved at all four entry snapshots:
- 500ms: 7 TP / 64 SL / 1 TIME; mean -7.44%.
- 1,000ms: 7 TP / 64 SL / 1 TIME; mean -10.68%.
- 1,500ms: 9 TP / 62 SL / 1 TIME; mean -7.11%.
- 2,000ms: 5 TP / 66 SL / 1 TIME; mean -8.22%.
No snapshot was profitable. The least-negative 1,500ms result is not a validated timing improvement.

**1.7x net target reachability**
A separate target-touch audit used the same 281-launch complete-10-minute cohort, 6-minute trade windows, 187 single linear chains and 18 fragmented/ambiguous mints. The target is net sell proceeds >=1.70x stake after event protocol/creator fees, transaction fees and 100 bps adverse slippage on both sides. It uses the first external buy after each fixed snapshot plus two slots, before 10 seconds.

| Snapshot | Entries | 1.7x touches <=60s | 60s confirmed non-touch | 60s unknown | 1.7x touches <=5m | 5m confirmed non-touch | 5m unknown |
|---|---:|---:|---:|---:|---:|---:|---:|
| 500ms | 95 | 4 | 65 | 26 | 6 | 22 | 67 |
| 1,000ms | 85 | 4 | 61 | 20 | 6 | 22 | 57 |
| 1,500ms | 75 | 2 | 56 | 17 | 4 | 19 | 52 |
| 2,000ms | 74 | 2 | 56 | 16 | 4 | 19 | 51 |

Confirmed non-touch requires a valid first observed deadline mark in the entry's exact linear component. Unknowns are not counted as misses. Among the 73 mints with entries at all four snapshots, confirmed target touches were 4/4/2/2 at 60s and 6/6/4/4 at 5m. This is a small one-session diagnostic with substantial unknown coverage; it does not establish the true target hit rate or an entry rule.

**Conclusion:** current entry timing and the frozen early-flow screen remain unprofitable under the fixed +8/-5 replay. Confirmed 1.7x touches exist, but they are few and many paths are incomplete. No thresholds are promoted. Session 6 remains sealed.


## Run 13 target-before-stop audit — 2026-12-28

The stop-order replay (workflow run `52237426114`) compared the first net 1.70x target mark with the first net 0.95x (-5%) stop mark on each entry's exact linear reserve path.

- 500ms/1s: 4 confirmed target touches within 60s, but only 1 preceded the -5% stop; 3 were stop-first. Within 5m: 6 touches, 1 target-first, 5 stop-first.
- 1.5s: 2 touches within 60s and 4 within 5m; all were stop-first.
- 2s: 2 touches within 60s and 4 within 5m; all were stop-first.
- Among the 73 mints with entries at all four snapshots, only one mint (`44PsPxs3...`) reached approximately 1.719x net before the -5% stop, and only at 500ms/1s (same entry transaction).

A later 1.70x touch after the -5% stop is not a viable target-first trade under that risk limit. This one outlier does not establish an entry signal. No feature thresholds are promoted; Session 6 remains sealed.


## 2026-12-28 — Run 13 exact-chain hard-loss sell-event audit

Audited the 29 `adaptive_combined_v6_launch_creator_aware` hard-loss exits from the archived Run 13 100bps replay. The audit rematched every `entry_source_line` and `trigger_index` to the original complete-ten-minute cohort's exact linear reserve chains and verified the recorded previous slot/time against the chain.

- 29/29 trigger events were sells, each with a distinct transaction signature.
- Each previous executable mark-to-trigger interval contained exactly one same-mint reserve event: the triggering sell.
- 14/29 triggers occurred within 250ms of the previous executable mark; 22/29 within 1s; 8/29 were in the same slot.
- 19/29 had at least a 5 percentage-point net-mark deterioration; 9/29 had at least 10 points. Mean deterioration was -8.80pp; median -6.28pp.
- Trigger sell size averaged 2.08 SOL (median 1.65; range 0.43–6.54 SOL). It averaged 4.73% of the pre-trade virtual SOL reserve (median 3.36%; maximum 12.17%).

**Interpretation:** these losses are consistent with single, curve-moving sell transactions rather than a timed exit defect. Exact reserve continuity makes a missed intermediate reserve-changing TradeEvent unlikely between the two adjacent observed states, but does not prove every off-chain or non-reserve notification was delivered. A dynamic exit can only react after the triggering sell is observed.

**Do not repeat:** the research log already covers sell pressure versus bonding-curve depth, single sells versus 250ms bursts, same-mint matched pressure, buy absorption/recovery, pre-entry sell-pressure filters, buyer concentration/second-wave tests, creator behaviour and wallet intelligence. None established a robust standalone entry rule. Do not introduce a fixed sell-size or reserve-pressure gate from these 29 exits.

**Next question, not yet a strategy rule:** test whether already-collected, strictly pre-entry features distinguish single-sell-vulnerable launches after controlling for launch age and reserve depth. Treat this as a small-sample adverse-outcome diagnostic only; no thresholds may be selected or promoted from this same Run 13 sample. If the feature coverage or sample is inadequate, record the result as inconclusive rather than manufacturing a gate.

Reproducible audit: `analysis/run13_hard_loss_sell_event_audit.py`; CI [run 52261111840](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52261111840). Research-only; no new collection, RPC, backfill, wallet signing, or live trading. Session 6 remains sealed.


## 2026-12-28 — Run 13 pre-entry features versus single-sell hard-loss outcomes

A matched adverse-outcome diagnostic was run on the same 90 entries used by the Run 13 adaptive-v6 dynamic-exit replay.

- Outcome labels: 29 hard-loss-cap exits, 52 other resolved exits, and 9 unresolved positions. Unresolved entries remained a separate group, not safe controls.
- One-to-one matching without replacement used fixed tolerances of ±500ms entry age and 20% relative post-entry virtual SOL reserve. 28/29 hard-loss cases matched; median age gap 63ms and median reserve-depth gap 3.01%.
- Compared eight already-defined pre-entry features at 500ms and 2,000ms: external buy/sell/net SOL, unique/effective buyers, top-buyer share, buy-flow decay and reserve-price multiple.
- Paired sign-flip permutation tests with BH correction across 16 comparisons found no surviving feature; minimum q=0.344.
- At 500ms, hard-loss cases actually had higher median external buy volume (5.486 vs 3.727 SOL) and buyer count (6 vs 4), while top-buyer share was lower (32.9% vs 36.7%). These are not robust differences after correction.
- Strong early buying did not protect these entries from a later single-sell shock. Do not turn the nominal 500ms buy-volume result into a filter (p=0.048, BH q=0.344).

**Decision:** no pre-entry feature gate or exit rule is promoted. Do not repeat the simple sell-pressure, buyer concentration, creator or wallet thresholds already tested. Keep the nine unresolved entries distinct.

**Next distinct research direction:** the prior Run 13 matched entry replay only considered entries before 10 seconds. The user's broader intended entry window extends to five minutes. Research event-driven entry opportunities from 10 seconds through 5 minutes on the existing complete-ten-minute Run 13 exact reserve chains, with causal pre-entry features, no fixed holding timer, realistic fees/slippage, next-executable fills, and unresolved coverage. Pre-register variants and do not tune to maximize trade count.

Reproducible script: `analysis/run13_preentry_hardloss_vulnerability.py`; validation [run 52262346960](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52262346960). No new collection, RPC, backfill, wallet signing, live trading, or Session 6 access.


## 2026-12-28 — Run 13 first external buy from 10 seconds to 5 minutes

Extended the existing event-driven dynamic replay entry window without changing its default 2s–10s behaviour. The diagnostic selected the first external buy strictly after 10,000ms and before 300,000ms, one entry per mint, preserving the first-2s slot screen and two-slot delay.

- 281 complete-ten-minute non-Mayhem launches; 205 with usable positive reserve transitions; 126 later-entry candidates; 79 abstentions.
- 126/126 entries had declared launch-creator identity; no creator was selected as external.
- Compared existing dynamic policies with no timed max hold and full observed chain, at 50/100/200bps adverse slippage.
- The first transaction-fee replay was discarded for profitability claims because it used the exact fee paid by the observed trader supplying a mark/fill (one signature carried 1.611005 SOL). A hypothetical bot would not necessarily pay that exact fee.
- Corrected replay used prior-slot p50 and p90 estimates from the latest 32 strictly prior slots, cached without changing nearest-rank semantics.
- Adaptive combined v6 p50 resolved-only mean: +1.55% at 50bps, +0.74% at 100bps, -1.04% at 200bps; medians were negative at all three.
- The four largest winners drove the positive p50 mean. Removing them made the mean -3.13% at 50bps and -3.88% at 100bps.
- Adaptive combined v6 p90 resolved-only mean was negative at every slippage: -5.84%, -6.75%, -8.55%; medians were -10.59%, -11.39%, -12.68%.
- 29–30% of positions remained unresolved. Pure trailing/flow-exhaustion policies had still higher unresolved rates and are not promoted.
- Most entries (86/126) occurred in 10–30s; only 3 occurred in 3–5 minutes.

**Decision:** the simple first-external-buy 10s–5m rule is not a robust positive-expectancy candidate. Do not promote it, do not tune a sub-window from these same outcomes, and do not repeat old early sell-pressure, pullback/reclaim, creator, concentration or wallet studies. There is no Run 13 candidate that meets the promotion standard. Keep Session 6 sealed and live trading disabled until a genuinely new selective hypothesis and evaluation protocol are pre-registered.

Report: `research/RUN13_LATE_ENTRY_10S_TO_5M_2026-12-28.md`; validation [run 52265086529](https://github.com/teddyjeremy/Pumpfun-Sniper). No new collection, RPC, backfill, signing or live trading.
