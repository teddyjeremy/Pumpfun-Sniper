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

## Initial strategy screens (in-sample)
### Broad 500ms flow rule
At 500ms: at least 5 external buys, at least 4 distinct buyers, no more than 1 external sell. Entry proxy: first subsequent external buy. Sample: 62 candidates.
- TP +5% / SL -3%: 48.4% net-positive; mean net -1.01%; fixed-$1 aggregate -$0.627.
- TP +10% / SL -5%: 43.5%; mean net -1.59%; aggregate -$0.984.
- TP +15% / SL -3%: 37.1%; mean net +0.80%; aggregate +$0.495.
- TP +15% / SL -5%: 38.7%; mean net -0.27%; aggregate -$0.166.
- TP +20% / SL -8%: 43.5%; mean net +1.12%; aggregate +$0.692.
Assumed fees were 1.25% each side. Stop overshoot occurred; worst baseline loss was -38.43%. These are not executable P&L.

### Strict v0.3 screen
Normal mode; first 500ms: at least 5 external buys, 4 distinct buyers, zero external sells, external buy volume at least 8 SOL, largest external buyer at least 4 SOL and at least 40% of volume, creator buy no more than 1 SOL.
Selected 8/364; 7/8 positive; mean net spot proxy +17.90%; median +17.32%; fixed-$1 aggregate +$1.432; worst -8.36%.
Tiny in-sample subset; repeated wallets likely make outcomes correlated. Not a strategy recommendation.

## Repeated-wallet / coordination findings
The initial wallet study measured only the first 500ms. This is too narrow: coordinated wallets may arrive as a second wave later in the first 10 seconds. The relevant signal is the time when the later wallet arrives, then the price/flow response after that point.

Earlier strict normal-only analysis:
- 364 normal-mode launches and 393 unique early external buyer wallets.
- 126 wallets appeared in at least two launches.
- 41 wallet pairs co-occurred in at least three launches.
- Six maximal repeated-wallet cliques with at least three members.
- Co-occurrence is not proof of common ownership or coordination.
- A previous broad scan's 14 creator/early-buyer crossovers was corrected: strict normal-only cohort, excluding create transaction, had zero verified crossovers.
- Six launches had creator buys after create in first 500ms; five had creator sells. Creator sells were negative in 4/5, too small for a rule.

### Most interesting repeated three-wallet group
The same three wallets bought roughly 1.0, 1.0 and 1.1 SOL each on four launches, with local receipt times within roughly 0–2ms:
- 3SAjs8XB4vwBQWjZ5j1sboBgS8k5PMWPHii9QtEQpump: +14.56% post-quorum spot proxy; no group sells in 10s.
- At9DdjACTMiRjhbzgyM9F1jgi54wE9DefzUDmKWrpump: +25.19%; no group sells in 10s.
- EDEWWciMqGug2pqfhdji8GsNu761gAiE68tc9oxbpump: -36.95%; all three sold around 8.9–9.3s, after substantial deterioration.
- 778c7R5GC4UStmpkXFcEiatqp1kGRPe2KisKaULBpump: +54.87%.
First three outcomes: two winners and one large loser. Fourth launch is the only chronological holdout after the group had appeared three times. This is a repeated co-buyer pattern, not proof of insiders.

The losing example had only one other external buyer and one external sell in the first 500ms; first-2s spot rise was +11.7%, versus +32.5%, +59.2% and +42.9% in the three winners. A >20% 2-second confirmation would have rejected that one loser in this four-launch sample, but is highly overfit and must be tested broadly.

## Revised coordination hypothesis
A group may arrive after launch, not at launch:
1. Initial organic buyers establish a market.
2. A known or newly discovered wallet group arrives together later.
3. Their buys create a flow impulse or absorb sell pressure.
4. Price confirms with a fresh high / higher low, or fails to respond (possible distribution or exit liquidity).
Measure arrival bands 0–500ms, 500–1,000ms, 1–2s, 2–5s and 5–10s. Late signals leave less time to enter and exit; report remaining tradable time, not just the 10s final price.

## New analysis
analysis/time-dependent-wallet-strategy.mjs evaluates pairs of distinct external buyers whose first buy receipt times are within one second. It places each signal into a time band, measures post-signal spot return/MFE/MAE through 10 seconds, and reports pair-level chronological observations after at least two earlier appearances. Output: time_dependent_wallet_strategy.json.
This first pass still needs proximity sensitivity tests at 250ms, 500ms, 2s and 3s; rolling net-flow acceleration; buy/sell synchronization; concentration; absorption; creator activity; and pre-launch funding ancestry.

## Simulation rules for next stage
- Fixed $1 stake per trade; one position per mint; never enter the same mint twice.
- Entry proxy: first observed price strictly after signal; later add latency haircut and $1 impact model.
- Test TP/SL grids and time exits only within the remaining first 10 seconds. Model gap-through and stop overshoot; never assume guaranteed threshold fills.
- Use current fee schedule and transaction costs; test sensitivity ranges.
- Track gross/net return, win rate, median, p10/p90, max loss, drawdown, total fixed-$1 P&L, trade count, candidate rate, unique launches and skip reasons.
- Compare baseline, delayed-cluster, flow-acceleration, absorption, low-concentration, synchronized-sell avoidance and combined filters.
- Run ablations and chronological splits. A single collection session is not independent-session validation.

## Data integrity gate
The updated replay workflow is still reconstructing the original raw artifact. It must finish before claiming compact TradeEvent merge success. Inspect counts, raw/compact deduplication, rerun wallet analysis and run the time-dependent analysis. No new collection is started by this research update.


## Full-window time-dependent wallet analysis — 2026-12-21 replay

The original collection artifact replay completed successfully (run 50887821489). It contains 1,242 eligible launches, 991,765 raw transaction records, 124,289 transactions matched to launch windows, and 17,359 decoded TradeEvents in the price profile. Reserve-chain coverage is 99.372% across 17,250 events in longest chains; 1,042 launches are fully linked, 19 have gaps and 137 links are ambiguous.

Important artifact caveat: replay audit reports compact_trade_events_read=0. The source collection artifact predates the collector change that writes trade_events.jsonl. The 17,359 TradeEvents in this replay came from the retained raw transactions. The new compact tape is therefore not backfilled into this historical artifact; it will be present only in a collection made after the collector change. Do not claim this old artifact validated compact-tape merging.

### Time-dependent pair study
Expanded from first 500ms to the full first 10 seconds. For each normal-mode launch, record each external wallet's first buy receipt time. A pair is considered a provisional co-arrival if its two first buys are within 1,000ms. Signal time is the later wallet's first buy. Pair outcomes use the first observed spot price strictly after signal through the final observed price by 10,000ms.

- 364 normal-mode launches; 1,396 distinct external buyers observed over the full 10s (versus 393 in the old first-500ms view).
- 21,251 pair-signal observations, 17,691 distinct wallet pairs.
- 701 pairs co-occurred in at least three launches.
- Requiring two prior pair appearances before scoring a later occurrence produced 1,568 pair-signal observations across 119 launches. These are overlapping pairs, not independent trades.
- Among all pair observations (including repeated and non-repeated pairs), signal timing and gross post-signal spot path:
  - 0–500ms: 2,006 observations / 161 launches; median -4.06%; 41.1% positive.
  - 500–1,000ms: 2,701 / 92 launches; median -8.34%; 21.5% positive.
  - 1–2s: 2,991 / 87 launches; median -8.34%; 29.9% positive.
  - 2–5s: 7,945 / 97 launches; median -7.37%; 38.5% positive.
  - 5–10s: 5,608 / 82 launches; median +0.41%; 51.1% positive.
- For repeated pairs only, after the two-prior-occurrence walk-forward gate, pair-level signal observations showed median gross returns:
  - 0–500ms: 117 observations / 44 launches; median -6.86%; 24.8% positive.
  - 500–1,000ms: 141 / 51 launches; median -14.32%; 39.7% positive.
  - 1–2s: 337 / 45 launches; median -5.80%; 40.1% positive.
  - 2–5s: 632 / 48 launches; median -5.35%; 41.5% positive.
  - 5–10s: 341 / 43 launches; median +1.79%; 54.3% positive.
The pair-level counts are inflated by multiple pairs on the same launch. Do not interpret them as independent samples or a direct trade count. Late pair signals have a more positive *remaining spot path* in this cohort, but often leave very little time before the 10s cutoff.

### One-position-per-mint simulation
To avoid pretending that several pair signals on one coin are several independent trades, keep only the earliest eligible known-pair signal per mint. This yields 119 unique mint entries. The pair must have appeared on at least two earlier launches before the scored occurrence. For this exploratory replay:
- Entry proxy: first observed spot price strictly after signal.
- Exit: first later observed price that crosses TP or SL; if neither crosses, use the last observed price through 10s.
- Stop/target fills occur at the next observed trade price, so overshoots are retained.
- Fees: simplified 1.25% entry and 1.25% exit haircut. No actual $1 impact, priority fee, transaction latency, failed sell or sellability model.

Across all 119 unique entries:
- TP +15% / SL -8%: 35.3% net-positive, mean net -1.67%, fixed-$1 aggregate -$1.984.
- TP +10% / SL -5%: 37.8% net-positive, mean net -1.85%, aggregate -$2.201.
- TP +8% / SL -5%: 39.5% net-positive, mean net -2.26%, aggregate -$2.689.
No overall known-pair strategy is profitable in this simulation.

The 2–5s signal band is a lead worth testing, not a conclusion:
- 23 unique mint entries (earliest known-pair signal per mint).
- TP +15% / SL -8%: 12 target exits, 10 stop exits, 1 time exit.
- 52.2% net-positive, mean net +2.86%, median net +12.21%, fixed-$1 aggregate +$0.657.
- This is a small post-hoc subgroup in one session. It may be luck, repeated wallet overlap, or regime-specific. It is not validated.
The 5–10s band had only 6 unique mint entries after enforcing one position per mint; TP +15% / SL -8% showed 50% positive and mean +4.88%, too small to be meaningful. Late signals can also leave almost no time for a real entry and exit.

### Interpretation
The evidence supports the user's correction: wallet co-arrivals do occur later in the first 10 seconds, and a first-500ms-only detector misses much of that activity. But simple "two wallets bought within one second" is not a sufficient entry signal. Most of the full-cohort pair observations and the overall one-position-per-mint known-pair simulation lose after the fee proxy. The 2–5s band with a wider TP/SL is a research candidate only.

Next tests should combine delayed cluster arrival with independent confirmation:
1. Net external SOL flow over trailing 250ms/500ms/1s must be positive and accelerating.
2. Price must hold a higher low or break a local high after the cluster signal; avoid buying if the cluster buys but price does not respond.
3. Reject synchronized group selling or creator sells before entry.
4. Measure wallet concentration (largest buyer share, top-3 share, entropy) and compare both high-concentration and distributed buying.
5. Test pair-arrival tolerances 250ms, 500ms, 1s, 2s and 3s.
6. For each candidate, report remaining time to 10s and minimum time required for a realistic buy/sell route.
7. Run ablations and later-session holdouts; do not tune thresholds on the same session and then call them out-of-sample.



### Exact repeated co-arrival groups (additional full-window check)

A stricter test formed maximal sets of at least three wallets whose first buys all occurred within the same one-second interval on a launch, then looked for the exact same wallet set on multiple launches. This is stricter than pair co-occurrence and reduces the combinatorial inflation from counting every pair.

- 719 distinct maximal co-arrival sets were observed.
- Only 8 exact wallet sets repeated on two or more launches; only one repeated on three launches.
- The three-wallet set below appeared on three launches, with quorum signals at 851ms, 975ms and 926ms:
  - 5RvyGVXhBdqyrrMSZoGJa5SYEqPuA1nfq2BwuegMo4k4
  - E1iZvjAkwUAxTVgc2iV1MF7h1mSP3PAUxdXtrbXtm4e3
  - Efpip1emmkhvWYst6FZUThEMUHkLfgJsiPFKm8CKV1nk
- Their post-quorum 10-second spot-path returns were +14.33%, +72.32% and +36.98%. However, this does **not** mean the group made money: their observed first-wave buy prices were around 4.08–4.18e-8 SOL/token and their early sell prices were around 3.32–3.66e-8. Each wallet's first sell occurred between roughly 1.4s and 3.6s. The first-wave sell price was approximately 11–20% below its buy price, before the later 10-second spot path recovered.
- On one of the three launches, one wallet made an additional buy around 9.24s, so the group's activity was not simply a single buy-and-exit sequence.
- Another exact four-wallet set repeated twice and both 10-second paths were deeply negative (about -59.75% and -52.53%). A repeated five-wallet set appeared twice around 1.4–1.6s but had almost flat post-quorum paths (-0.18% and +0.43%).

This is an important distinction: repeated co-arrival can identify a recognizable trading cohort, but their buys may be followed by rapid selling at a loss, while the broader market price later recovers. Therefore, the group's own sell timing and token balance changes matter more than treating their buys as a bullish vote. The next version should track per-wallet buy/sell token quantities, partial exits, and net token inventory, and should not infer wallet profitability from the post-signal spot chart.



## Follow-up: group inventory, selling pressure and latency sensitivity — 2026-12-21

Replay run 50889905667 completed successfully. Artifact 17475553911 contains the updated analysis:
- 1,242 launch windows, 991,765 raw transaction records, 124,289 transactions matched to launch windows.
- 364 normal-mode launches used in the time-dependent wallet study.
- 21,225 pair-signal observations.
- Compact TradeEvent counts remain zero in this historical replay because the source collection predates the compact tape collector change. The historical raw transaction data still supplied 17,359 decoded TradeEvents in the price profile.

### Critical refinement: pair sell activity must be measured against inventory held at signal
A first exploratory pass compared post-signal sells with post-signal buys. That is not a correct measure of selling pressure because the two wallets may have accumulated tokens before the later wallet's arrival. The corrected measure reconstructs each pair member's token inventory up to the signal, then measures subsequent sold tokens as a fraction of pair inventory at signal. Token quantities are reconstructed from decoded TradeEvents and remain subject to receipt-time ordering limitations.

For the 1,568 walk-forward known-pair observations, pair members sold some of their signal-time token inventory later in the 10-second window in:
- 0–500ms signals: 84/117 observations (71.8%).
- 500–1,000ms: 125/141 (88.7%).
- 1–2s: 270/337 (80.1%).
- 2–5s: 514/632 (81.3%).
- 5–10s: 212/341 (62.2%).

These are full-remaining-window observations, useful for characterizing behaviour but not entry filters because they include future selling after the signal. They show why the strategy needs to track group inventory and exits rather than simply count coordinated buys.

### Confirmation delay / execution sensitivity
For each of the 119 unique mints selected by the causal known-pair rule, entry was delayed by a fixed amount after the pair signal. Entry price was the first observed spot price after signal + delay. TP/SL simulation then used subsequent observed prices through 10 seconds, 1.25% assumed fee on each side, and next-observation fills with overshoot. The 15% TP / 8% SL results:

| Pair signal band | Delay | Entries | Mean net | Fixed-$1 aggregate | Positive |
|---|---:|---:|---:|---:|---:|
| 0–500ms | 0ms | 44 | -4.37% | -$1.924 | 29.5% |
| 500–1,000ms | 0ms | 28 | -0.67% | -$0.188 | 32.1% |
| 1–2s | 0ms | 18 | -0.48% | -$0.087 | 33.3% |
| 1–2s | 500ms | 18 | +3.66% | +$0.658 | 50.0% |
| 1–2s | 750ms | 18 | +2.34% | +$0.422 | 44.4% |
| 1–2s | 1,000ms | 18 | -2.03% | -$0.365 | 27.8% |
| 2–5s | 0ms | 23 | +2.86% | +$0.657 | 52.2% |
| 2–5s | 250ms | 23 | +2.00% | +$0.460 | 52.2% |
| 2–5s | 400ms | 23 | -0.03% | -$0.007 | 43.5% |
| 2–5s | 500ms | 23 | -2.68% | -$0.616 | 34.8% |
| 2–5s | 750ms | 23 | -5.66% | -$1.302 | 26.1% |
| 2–5s | 1,000ms | 23 | -7.27% | -$1.672 | 17.4% |

This is one of the most important findings so far: the 2–5s cluster subgroup's apparent edge decays rapidly with added delay. At 400ms it is approximately break-even before realistic $1 impact, priority fees and execution failures; at 500ms it is clearly negative. Current receipt timestamps are not exact execution timestamps, so this is not a real latency benchmark, but it warns that this subgroup may not survive the actual route.

The 1–2s band looks more promising in the full sample at a 500ms delay (+3.66% mean with 18 entries), but its chronological holdout fails (see below). It should not be promoted.

### Short post-signal sell/flow confirmation
A causal 500ms observation window was tested after the pair signal:
- Pair selling fraction = pair tokens sold in the next 500ms divided by pair token inventory at signal.
- Market net SOL flow = external buy SOL minus external sell SOL during that same 500ms.
- Price confirmation = first observed price after the 500ms window relative to the last observed price at/before the pair signal.
- Entry = first observed price after the 500ms window.

For the 1–2s band (18 mints), TP +15% / SL -8%:
- All entries after 500ms: mean +3.66%, aggregate +$0.658, 50.0% positive.
- No pair sells during the 500ms window: 16 entries, mean +5.79%, aggregate +$0.927, 56.2% positive.
- Positive market net flow: 9 entries, mean +5.59%, aggregate +$0.503, 55.6% positive.
These filters overlap. Small, in-sample results; no statistical significance or independent session.

For the 2–5s band (23 mints), at a 500ms confirmation delay:
- All entries: mean -2.68%, aggregate -$0.616, 34.8% positive.
- No pair sells: 19 entries, mean -3.26%, aggregate -$0.619, 31.6% positive.
- Positive market net flow: 14 entries, mean -3.30%, aggregate -$0.462, 35.7% positive.
- Price confirmation positive: 11 entries, mean -2.98%, aggregate -$0.327, 36.4% positive.
Thus, a simple "wait for no group selling" or "positive net flow" did not rescue the 2–5s cohort at 500ms.

### Chronological split: the apparent edge does not hold
The 119 unique-mint entries were split chronologically: first 83 entries as an earlier segment, last 36 as a holdout segment. This is a within-session temporal split, not independent-session validation. TP +15% / SL -8%, 500ms post-signal delay:
- All bands, earlier 82 executable entries: mean -2.69%, aggregate -$2.206, 35.4% positive.
- All bands, holdout 35 executable entries: mean -3.92%, aggregate -$1.371, 22.9% positive.
- 1–2s earlier segment: 14 entries, mean +6.19%, 64.3% positive; no-group-sell subset 12 entries, mean +9.46%.
- 1–2s holdout: only 4 entries, mean -5.21%, zero positive.
- 2–5s earlier segment: 18 entries, mean -5.04%.
- 2–5s holdout: only 5 entries, mean +5.82%, 60% positive.

This reverses the in-sample pattern between time bands. It demonstrates regime sensitivity and small-sample instability. No strategy is validated. The chronological holdout must remain untouched while thresholds are being selected; subsequent sessions are needed.

### Conclusions from this pass
1. Wallet coordination does occur at different points throughout the first 10 seconds. A detector limited to the first 500ms is inadequate.
2. Repeated-wallet co-arrival alone is not a useful bullish entry signal; the overall known-pair $1 simulations lose.
3. Group inventory and sell timing are essential. Future selling over the rest of the window must not be used as a feature at entry.
4. A 500ms "no group sell" confirmation looked promising only in the 1–2s in-sample subgroup; its tiny chronological holdout was negative.
5. The 2–5s subgroup's positive zero-delay result collapses with realistic additional delay. This is particularly concerning for a sniper strategy.
6. All current event timing is local confirmed-notification receipt time. Same-slot ordering, chain execution timing, actual $1 impact, route latency, failed sells, priority fees, and sellability are not modeled.
7. Do not select TP/SL based on the best result among many tested combinations in this same small sample. Thresholds require pre-registration and new-session holdout.



## Follow-up: first group seller lead–lag — 2026-12-21

Added `analysis/wallet-sell-lead-lag.py`. It reconstructs the first sell by either member of the earliest eligible known pair on each mint, the pair's event-derived token inventory at signal, the price immediately before the first sell, subsequent observed price changes, and independent external SOL flow after that sell. It also reports a broad ordinary-wallet first-sell comparator. The comparator is descriptive, not a matched control.

Cohort definition: normal-mode launches only; Mayhem, creator and create transactions excluded. A known pair must have co-arrived (first buys within 1,000ms) on at least two earlier launches. Keep only the earliest eligible pair signal per mint and require at least two post-signal price observations. This reproduces the 119 unique-mint cohort from the prior latency study.

### First group sell timing and subsequent price path

- 119 unique mints; 98 had at least one known-pair member sell after the signal.
- Median delay from pair signal to first group sell: 1,631.5ms.
- At the first group sell, median price change from the first post-signal observed price was -0.193%; mean +2.971%. Only 46.9% of sells occurred while price was above the signal reference. So the group does not consistently sell into strength.
- Across all 98 group-sell launches, the median price move from the last observed price at/before first sell to the first observed price at/after sell +250ms was -1.551%; at +500ms -1.818%; at +1,000ms -1.923%. Means were -0.599%, -0.910% and -2.277%, respectively.
- Broad ordinary-wallet comparator: 1,666 first-sell observations. Median post-sell price changes were -1.513% at +250ms, -1.979% at +500ms and -2.435% at +1,000ms. This is not matched by mint/time/sell size, so it cannot establish that group sells have a stronger effect than ordinary sells.

### Signal-band detail

| Pair signal band | Mints | Group first sells | Median signal-to-sell price change | Median price after sell +250ms | Median after +500ms | Median after +1,000ms |
|---|---:|---:|---:|---:|---:|---:|
| 0–500ms | 44 | 36 | -1.31% | -0.59% | -0.79% | -0.99% |
| 500–1,000ms | 28 | 25 | -0.53% | -0.27% | -2.48% | -1.43% |
| 1–2s | 18 | 15 | +3.74% | -1.63% | -2.44% | -1.82% |
| 2–5s | 23 | 20 | +4.09% | -2.78% | -4.25% | -5.46% |
| 5–10s | 6 | 2 | +6.84% | +1.89% | +1.89% | n=1, +8.32% |

The 2–5s subgroup is the clearest descriptive pattern in this pass: in 15/20 cases the first group sell occurred before price had fallen 5% below the signal reference; median price was still +4.09% versus signal at the sell. The subsequent median price path was -2.78% over the next 250ms, -4.25% by 500ms and -5.46% by 1,000ms. This is consistent with some group members distributing before the next leg down, but the sample is only 20 launches and timestamps are receipt-time estimates. It does not establish causality or a profitable exit signal.

The 1–2s band shows a weaker version: median price was +3.74% versus signal at first group sell, followed by median -1.63%, -2.44% and -1.82% at the same horizons. Early bands are mixed: the first group sell often occurs after price has already softened.

### Is independent demand absorbing the sales?

Independent external SOL flow in the 2–5s cohort after the first group sell had median net flow of 0 SOL in each measured window (250/500/1,000ms); the mean was positive but the median was zero. Only 20.0%, 25.0% and 40.0% of launches had positive independent net SOL flow in those respective windows. This does not show reliable absorption. The 1–2s cohort had positive median independent net flow only in the 1,000ms window (+0.146 SOL), with 53.3% of launches positive; this is a small sample.

### Important measurement limitations

- The first-seller token fraction is based on decoded TradeEvent amounts and event-derived wallet inventory. It can exceed 100% when prior inventory is incomplete or receipt-time ordering is ambiguous; treat it as a diagnostic, not a verified wallet balance.
- A first price at/after a horizon is not an exact mark at that millisecond. Sparse trade observations can stretch the effective horizon.
- Events are ordered by local confirmed-notification receipt time. Same-slot transaction ordering is unavailable, so apparent sell/price ordering can be wrong at sub-second resolution.
- The ordinary-wallet comparison is not matched for mint, signal time, token amount, or market state.
- SOL flow excludes the two pair wallets but does not identify all possible related wallets. Positive net flow is not proof that the sell was fully absorbed.
- This is still one collection session. The 2–5s pattern is descriptive and cannot be promoted to a live filter.

### Updated interpretation and next experiment

The 2–5s repeated-pair cohort often sells while its signal-relative price is still positive, and the next observed price path is materially weaker. This supports investigating **first-seller exits as a warning feature**, rather than treating the group buy as an entry vote. However, the group sell does not outperform ordinary first sells clearly enough in the unmatched comparison, and independent demand does not reliably absorb the selling.

Next, perform an event-level matched comparison within each mint: for every group first sell, find ordinary external sells in the same launch and nearby time window, matched by SOL sell size where possible. Compare subsequent 250/500/1,000ms price changes and net independent flow. Then test a strictly causal exit rule using only information available at the sell notification, with realistic route delay and remaining time inside the first 10 seconds. Do not tune a live strategy from this sample.


### Same-mint, nearby-time ordinary-sell comparison

A follow-up matched group first-sells to independent external sells on the same mint. Controls had to occur within a chosen time window and have SOL sell size within a 2x ratio of the group sell. Each ordinary sell was used at most once per matching window. The closest sell-size match was selected first, then time proximity. Price response was measured from the last observed price at/before each sell to the first observed price at/after +250ms, +500ms and +1,000ms.

For the strict ±250ms match:
- 31 of 98 group first-sells found a control; usable price observations were 28 at +250ms, 25 at +500ms and 23 at +1,000ms.
- Across all matched bands, group vs ordinary-control mean returns were -2.10% vs -1.77% at +250ms, -3.04% vs -3.10% at +500ms, and -2.88% vs -3.70% at +1,000ms. The paired median difference was 0.00% at all three horizons because many nearby events share the same sparse observed price marks.
- In the 2–5s signal subgroup, only 10 group sells matched; usable observations were 8 at +250ms and 7 at +500ms/+1,000ms. Group vs control median returns were -3.28% vs -5.69% at +250ms, -5.37% vs -2.58% at +500ms, and -5.91% vs -3.82% at +1,000ms. The matched paired median difference was +3.68%, +3.74% and +3.74%, respectively, but the sample is extremely small and these medians are affected by repeated/sparse price marks.
- Expanding the matching window to ±500ms gave 37 matches; ±1,000ms gave 46. Wider windows increase sample size but weaken temporal matching. The results do not show a stable, consistent group-sell disadvantage versus ordinary sells.

Interpretation: the unconditioned group-sell cohort often has a falling price path after the first sell, but nearby ordinary sells on the same mint show broadly similar price deterioration. The matched 2–5s subset does not show group sells producing a worse decline than ordinary sells. This weakens the claim that a known pair's first sell is a uniquely predictive crash signal. It may still be a useful state/risk feature, but must be combined with broader market sell pressure and price structure.

Limitations: the matched sample is selected, small, and not a causal impact estimate. Same-mint price path is shared by both sell types; sparse price observations make paired returns identical in many cases. Matching is based on SOL amount, not token amount, reserve impact, or exact transaction execution time. Same-slot ordering remains unknown. Do not use this as a live exit rule.


## Follow-up: pair sell cascade and individual full exits — 2026-12-21

A further replay pass reconstructed each known pair member's token inventory at the pair signal and then measured the first member's sell, the other member's first subsequent sell, cumulative pair sales, and independent market flow after the first sell. Output from the local run is `group_sell_cascade.json`; the analysis used the same 119-mint, one-earliest-known-pair-per-mint cohort as the latency study.

### Main result

The first seller often exits their own measured position, but the other wallet usually does not sell immediately. This is materially different from a coordinated two-wallet dump.

| Pair signal band | Launches with first group sell | First seller median fraction of own signal-time inventory sold | Other wallet sells within 500ms | Other wallet sells within 1,000ms | Median delay to other wallet's first sell |
|---|---:|---:|---:|---:|---:|
| 0–500ms | 36 | 100% | 10/36 | 15/36 | 850ms |
| 500–1,000ms | 25 | 100% | 10/25 | 14/25 | 414ms |
| 1–2s | 15 | 100% | 1/15 | 2/15 | 2,304ms |
| 2–5s | 20 | 100% (19 valid inventory estimates) | 4/20 | 5/20 | 1,194ms |
| 5–10s | 2 | 100% | 0/2 | 0/2 | unavailable; n=2 |

The first seller's sell represented a median 45% of the pair's combined reconstructed signal-time inventory in the 2–5s band. The other member therefore often retained a substantial position after the first seller exited.

### How much of the pair sells immediately?

The median fraction of combined pair inventory sold during the first 500ms after the first group sell was zero in every band. In the 2–5s cohort:
- Mean fraction sold within 500ms: 13%; median: 0%.
- Only 4/20 launches had any second-wallet sell within 500ms.
- Only 5/20 had a second-wallet sell within 1,000ms.
- The median second-wallet sell delay, among the 13 cases where a second-wallet sell was observed, was 1,194ms.

This does not support describing the first sell as an immediate pair liquidation. The more defensible feature is a **single member's near-total exit**. Whether that event is predictive remains unproven.

### Independent demand and price after the first sell

For the 2–5s cohort, median independent net SOL flow remained zero across the 250ms, 500ms and 1,000ms windows after the first sell. Only 20%, 25% and 40% of launches, respectively, had positive independent net SOL flow. Median price changes from the last observed pre-sell price were -2.78%, -4.25% and -5.46% at those horizons. These are the same descriptive price-path results from the lead–lag pass, now aligned with the pair sell-cascade reconstruction.

### Interpretation update

The repeated-wallet signal and the subsequent sell behaviour should be kept separate:
1. Repeated co-arrival is an observable historical association, not proof of common ownership or insider coordination.
2. A first seller often sells nearly all of their own measured inventory.
3. The other member usually does not immediately follow, especially for pairs whose signal arrives in the 1–5s region.
4. The price can weaken after the first exit, but the matched ordinary-sell comparison did not show that these pair-member sells are uniquely harmful.

This suggests testing an individual-wallet exit feature (near-total sell relative to that wallet's reconstructed inventory) alongside market-wide net flow and price response. Do not label it a group-dump detector or a trading rule.

### Corrections and limitations

- The prior 2–5s lead–lag paragraph stated 15/20 sells occurred before a 5% fall. The latest row-level reconstruction counts 16/20. Use 16/20 for this version of the calculation; this threshold is descriptive and sensitive to the chosen signal-price reference.
- Inventory is inferred from decoded successful TradeEvents through signal time. It is not a direct token-account balance snapshot; receipt-time ordering, missing events and same-slot ambiguity can distort it.
- The other-wallet follow-up counts are small, and the 5–10s band has only two first-sell cases.
- Horizons are based on first observed price at/after the requested delay, not an exact millisecond quote.
- The data is still a single collection session. No strategy validation or live-trading recommendation follows from these findings.


### Tighter sell matching: SOL size and virtual reserve depth

A second matching pass required an ordinary external sell on the same mint within ±250ms or ±500ms, with SOL sell size within 2x and pre-trade virtual SOL reserve depth within 20%. The pre-trade reserve was approximated from the post-sell TradeEvent reserves (pre virtual SOL = post virtual SOL + SOL out; pre virtual tokens = post virtual tokens - tokens in). Controls were selected by combined log-distance in sell size and reserve depth, then time; each control event was used at most once.

At ±250ms, 31/98 group first-sells found a control. Usable forward-price observations:
- +250ms: 28 matched pairs; group median -2.57%, control median -1.96%.
- +500ms: 25 matched pairs; group median -3.65%, control median -2.67%.
- +1,000ms: 23 matched pairs; group median -2.44%, control median -3.82%.
Paired median differences were zero at all three horizons because many events share the same sparse price observations. At ±500ms there were 37 matched events, with similarly mixed results. Restricting group events to near-full exits (at least 90% of reconstructed wallet inventory) produced 28 matches at ±250ms and 34 at ±500ms; it did not produce a consistent group-sell disadvantage.

The first group seller's own sell is often a near-full liquidation: 92/98 had reconstructed sell fraction ≥90%, although some fractions exceed 100% due incomplete/ambiguous inventory reconstruction. In the 2–5s band, the median reserve-implied instantaneous curve price move from pre-sell to post-sell reserves was -3.18% (n=20). This is the sell's mechanical bonding-curve reserve effect, not the subsequent market return and not an independent predictive signal.

Interpretation: a first pair-member sell is frequently a full exit by that wallet, but its immediate price response is not reliably worse than a similarly sized ordinary sell in comparable reserve depth and time. This weakens the case for a special pair-specific exit detector. The more general measurable signal may be **large liquidation relative to current bonding-curve depth**, regardless of wallet identity. That hypothesis needs a separate event-level test against all ordinary sells, with exact reserve-derived price impact and subsequent market absorption. No strategy should be promoted from this one-session sample.
