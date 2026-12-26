# Four-session historical wallet intelligence test — 2026-12-26

## Question
Do historical wallet sell behaviour and repeat-participation patterns add risk context beyond the current launch's first-10-second net SOL flow?

## Recovered source sessions
The analysis used the archived raw TradeEvent artifacts from:
- Dec 22 14:35 UTC — collection run [51083999841](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51083999841), artifact 17560408172.
- Dec 22 16:19 UTC — collection run [51107721959](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51107721959), artifact 17570136244.
- Dec 22 17:19 UTC — collection run [51121288970](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51121288970), artifact 17576887354.
- Dec 25 07:51 UTC — collection run [51750382583](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51750382583).
- Dec 26 11:13 UTC — collection run [51939600353](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939600353).

The four earlier sessions form the historical profile. Dec 26 is the later evaluation tape, not the untouched sixth session. No new Helius collection calls were needed.

## Method
- Use only each prior session's first 10 seconds of successful, normal-mode, SOL-quoted TradeEvents.
- Aggregate wallet behaviour across the four prior sessions. A wallet requires at least one buy, two total events and nonzero observed token volume.
- Historical sell fraction = sold token amount / (bought + sold token amount).
- Additional descriptive features: median elapsed time from first observed buy to first sell; proportion of sell-containing mints with a later observed re-buy; number of prior mints.
- For Dec 26, calculate features from the first 10 seconds only. Later events are used solely to obtain the last available reserve mark after 10 seconds.
- Correlations are Spearman associations against receipt-time reserve-mark return. They are not execution labels.

## Results
| Measure | Result |
|---|---:|
| Prior first-10s TradeEvent rows | 9,? |
| Historical wallets with usable profiles | 1,387 |
| Dec 26 mints with a later mark | 86 |
| Dec 26 mints containing a profiled wallet | 52 |
| Spearman: early net SOL vs later mark return | -0.773 |
| Spearman: prior wallet sell fraction vs later mark return | -0.404 |
| Spearman: prior first-sell latency vs later mark return | -0.247 |
| Spearman: prior re-buy-after-sell share vs later mark return | -0.234 |
| Spearman: prior mint recurrence vs later mark return | +0.114 (descriptive only; not in the frozen compact output) |
| Spearman: high-prior-seller SOL share vs later mark return | -0.190 |

Fourteen mints had at least one early participant with prior sell fraction >=50%; their median later mark return was **-39.78%**. The other 72 mints had median later mark return **-7.19%**.

The prior sell-fraction association is weaker than the current early net-flow association. It remains a candidate risk-context feature, not a proven incremental predictive feature: this run did not compute a robust out-of-sample model comparison or significance test.

## Interpretation
The expanded sample retains the adverse direction seen in the initial two-session test, but the magnitude attenuates from the earlier -0.468 correlation to -0.404. The 50% grouping also remains adverse, but must not be converted into a hard veto. Keep the continuous score and unknown-wallet coverage explicit. Repeated participation frequency alone did not show a useful positive relationship in this sample.

## Limitations
- Historical profiles use only first-10-second events and prior sessions have different collection horizons.
- The outcome is the last receipt-time virtual-reserve mark, not a sellable quote, exact continuous reserve-chain return or executable PnL.
- TradeEvent transaction indexes are unavailable; receipt-time/elapsed ordering is not chain execution ordering.
- Wallet behaviour is not realised PnL, intent, wealth, skill or proof of common ownership.
- Wallets and mints recur, so observations are dependent. No p-values or confidence intervals are claimed.
- Dec 26 is not the untouched sixth session. Do not call this independent confirmation.

## Decision
Keep prior wallet distribution behaviour as a candidate participant-risk feature. Do not promote it to an entry veto, copy-trading signal, stop rule or live bot input. Next, compare market/flow-only, wallet-only and combined models on the same exact-chain executable cohort, retaining unresolved outcomes and coverage. Keep creator intelligence as a separate feature family.
