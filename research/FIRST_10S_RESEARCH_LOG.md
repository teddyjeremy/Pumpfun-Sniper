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
