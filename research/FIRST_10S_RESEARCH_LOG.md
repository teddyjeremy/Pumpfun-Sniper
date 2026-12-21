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

