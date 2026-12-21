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
