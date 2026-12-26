# Dynamic Pump.fun bot rules — research specification

Date: 2026-12-26  
Status: hypotheses to measure; **not an approved trading strategy**  
Scope: causal launch-to-trade behaviour, with dynamic entries and exits. Paper replay only.

## Why the next version must be dynamic

Prior experiments reject several simplistic rules:

- Repeated-wallet co-arrival is not a reliable standalone entry signal. A recurring three-wallet group appeared synchronously on nine launches, but the next observed reserve price was lower on all nine.
- Atomic multi-wallet buys are context, not a copy-trade signal. The attractive next-state return disappeared under a 100ms delay.
- Broad external buys were negative in fixed-$1 curve replay.
- The frozen first-500ms impulse screen had only eight eligible launches in one sample and zero passes in the next session. It is not validated.
- Large sells relative to virtual SOL depth create larger immediate curve-price impact. However, a large sell alone does not imply continued decline.
- A 250ms sell-burst plus positive following net flow looked better as a spot-path screen, but its median did not survive a simplified 2.5% round-trip fee haircut; the remaining 10-second path was negative.

The most promising *research direction* is therefore not “buy fast” or “copy a wallet”. It is to identify when new buying genuinely absorbs supply, when that absorption persists, and when it fails.

## Dynamic state variables

All features must be computed from information received by the simulated decision time. Calculate them per mint and normalize them against the causal history available at that moment.

### Demand and buyer quality
- External buy SOL over rolling 100ms, 250ms, 500ms, 1s, 2s and 5s windows.
- Change/acceleration in buy rate, not just cumulative buys.
- Distinct buyer arrival rate and repeat-buy persistence.
- Largest buyer share and top-3 buyer share of external buy flow.
- Whether buyers continue adding after the first price impact.
- Historical wallet quality only when prior launches exist; shrink estimates heavily for wallets with few observations.

### Supply and distribution
- External sell SOL over the same rolling windows.
- Sell-burst SOL divided by pre-burst virtual SOL reserves.
- Creator sell activity and creator net flow.
- Concentration of selling by wallet and whether early buyers become sellers.
- Change in sell rate after each local price high.

### Absorption and price structure
- Following external buy SOL divided by preceding burst sell SOL (absorption ratio).
- Net external SOL flow divided by virtual SOL depth.
- Reserve-implied curve price and actual fixed-$1 buy/sell quote where inputs are complete.
- Post-sell low, subsequent higher-low formation, distance from local high, and recovery persistence.
- Realized short-window volatility and adverse excursion.
- Reserve depth, quote denomination, fees, and expected slippage for the actual proposed stake.

### Data reliability
- SOL quote versus other quote assets.
- Exact reserve-chain continuity and same-slot ordering confidence.
- Notification receipt latency, missing intervals, reconnects and transaction index availability.
- Missing or ambiguous inputs must reduce confidence or force abstention; never interpolate reserve paths.

## Regime model

Classify the current launch state causally into:

1. **Impulse:** buyer breadth and net demand are accelerating relative to current depth.
2. **Absorption:** a sell burst has occurred, subsequent external buy flow covers the burst, and the reserve price holds or forms a higher low.
3. **Distribution:** creator/early-wallet selling or broad sell flow grows while buyer breadth and net demand weaken.
4. **Exhaustion:** buy acceleration fades, top-buyer concentration rises, and sell pressure begins to dominate.
5. **Unknown:** evidence is sparse, contradictory, non-SOL, or structurally incomplete.

Use the existing robust median/MAD normalizer and shrinkage toward training priors. Do not use full-session statistics to score an earlier decision. A regime is unknown when confidence is low or important features are missing.

## Candidate entry logic to test

An entry is eligible only when all execution/data checks pass and the dynamic expected net utility is positive after costs.

- Impulse entries: require breadth, positive net flow relative to depth, and continued buying across more than one observation window. A single large buyer or same-slot cluster is insufficient.
- Absorption entries: require a preceding sell shock, buy-side absorption of that sell volume, and evidence that the post-sell low is holding or rising. Positive net flow alone is insufficient.
- Distribution/exhaustion: no new long entry; test short-side/avoidance labels only if the data and execution venue support them. Do not assume a sell signal is executable.
- Unknown: abstain.

The score should be a calibrated probability/utility estimate, not a fixed weighted indicator sum. Estimate outcome distributions separately by regime, then combine regime probabilities with expert estimates. Missing experts must contribute uncertainty, not positive edge.

## Dynamic exit logic to test

Do not impose a fixed holding-time exit or fixed percentage TP/SL as the final policy. Replay these causal exit mechanisms against the same entries:

- **Structural invalidation:** exit when the reserve-price structure breaks below the post-entry swing low and sell pressure remains elevated relative to depth.
- **Flow reversal:** exit when rolling net external flow turns negative and the sell/buy ratio expands beyond its causal regime baseline.
- **Absorption failure:** after entry on an absorption regime, exit when subsequent buy flow no longer covers supply or the post-sell higher low fails.
- **Dynamic trailing protection:** trail from the best executable fixed-stake sell quote, with distance adapting to realized volatility and available reserve depth. Tighten as momentum decelerates; avoid a fixed trailing percentage.
- **Profit realization:** take partial/full profit when the expected continuation utility falls below the value of locking in the executable net return, after fees and impact.

Every exit must be priced from a valid later reserve state with event-specific fees and adverse execution assumptions. Record stop overshoot; do not assume a fill exactly at the theoretical trigger.

## Experiment design

1. Use the new full-capture Parsed session to audit instruction variants, quote mints, fees, buyer/seller identities and reserve continuity.
2. Reconstruct launch timelines beyond the first 10 seconds while retaining the first-10-second decision features.
3. Label outcomes with executable fixed-$1 buy/sell quotes, event-specific fees, network fees, slippage, minimum signal-to-entry delay and continuous reserve paths.
4. Train/calibrate on earlier sessions only; use the new session as an untouched chronological holdout. Then rotate the holdout forward as more sessions arrive.
5. Compare dynamic regimes against: broad-buy baseline, frozen first-500ms screen, frozen first-2s screen, and abstention.
6. Report launch-level (not overlapping event-level) counts, candidate rate, actual modeled fills, unresolved paths, net expectancy, median, tail loss, drawdown, fees, slippage, stop overshoot and coverage.
7. Promote no rule unless it repeats across multiple independent sessions and remains positive under realistic delays/costs.

## Immediate decision

The 15-minute Parsed Streams session [run #12](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939600353) is collecting without a delivered-event cap and with full compact TradeEvent capture (`trade_event_capture_seconds=0`). After upload, run the metadata/coverage audit first, then the dynamic entry/exit replay. No live wallet, signing or real-money execution.


## Expanded intelligence mandate — wallets, creators, launch operators and networks

This project is not limited to finding buy/sell-flow patterns. The central research objective is to build a causal intelligence model of the participants behind each launch and connect participant behaviour to launch quality, manipulation risk, distribution, and subsequent price/liquidity outcomes. Wallet intelligence and creator intelligence are first-class research tracks alongside market-state and execution research.

### A. Wallet intelligence

Build a longitudinal profile for every observed wallet, using only evidence available before each simulated decision:

- **Identity and role hypotheses:** creator/deployer, launch-funding wallet, early buyer, repeat buyer, sniper, coordinated trader, market maker/liquidity actor where inferable, distributor, organic participant, opportunistic late buyer, or unknown. Roles are probabilistic and time-varying; never assert real-world identity or common ownership from co-occurrence alone.
- **Historical performance:** launches entered, timing relative to creation and curve milestones, executable net P&L where reserve paths permit, realized versus unrealized outcomes, hold duration distributions, win/loss size, tail losses, and sample size/confidence.
- **Behavioural fingerprints:** buy/sell sizing distributions, repeat-buy cadence, burst behaviour, first-entry timing, scaling in/out, partial exits, full exits, re-entry, reaction to creator sells, reaction to drawdowns, and tendency to sell into demand.
- **Capital and risk behaviour:** typical SOL size, size relative to available virtual depth, changes in sizing over time, concentration across launches, and whether observed balance/flow evidence supports a capital-capacity estimate. Do not equate gross volume with wallet wealth.
- **Execution quality:** observed transaction latency/slot position where actually available, same-slot ordering uncertainty, price impact, slippage, failed/reverted transactions if captured, and ability to exit through a continuous executable reserve path.
- **Wallet cohorts:** wallets that repeatedly appear together, buy in the same direction, fund one another, share timing/size patterns, or distribute in sequence. Separate observed coordination patterns from claims of shared control. Test whether cohorts lead, follow, provide liquidity, or distribute into one another.
- **Reputation decay and change:** wallet scores must decay or change when behaviour changes. Track regime-specific skill, recent versus older performance, and uncertainty for sparse histories. A wallet is not permanently labelled “good” or “bad.”

### B. Creator and deployer intelligence

Build a separate creator/deployer history, not merely a creator-sell flag:

- Launch frequency, spacing, repeat-launch patterns, token lifecycle outcomes, migration/completion outcomes where observable, and abandoned or failed launches.
- Creator wallet funding provenance and timing, linked funding wallets, deployer/creator/authority relationships when explicitly observable on-chain, and recurring infrastructure patterns. Treat links as evidence-weighted relationships, not proof of identity.
- Creator's initial token allocation and distribution, creator-associated wallet activity, early supply concentration, and changes in control/authority where the data exposes them.
- Creator and associated-wallet buy/sell timing, amounts, sequencing, and behaviour before/after demand spikes, liquidity changes, and market weakness.
- Prior launch outcomes: time-to-peak, drawdown, survival, liquidity/curve progression, concentration, and whether creator-associated selling preceded collapse or occurred after broad distribution. Only label outcomes when price and reserve paths are sufficiently observed.
- Repeated operational fingerprints across launches: funding patterns, launch timing, instruction variants, metadata similarities where lawfully/publicly observable, and wallet reuse. Similarity produces a candidate link, not a definitive attribution.
- Creator trust/risk estimates with explicit evidence counts, uncertainty, recency, and false-link controls. Distinguish creator behaviour from unrelated early-wallet behaviour.

### C. Participant relationship graph

Represent wallets, creators, launches, tokens and transactions as a time-aware graph. Candidate edges include deploys, funds, buys, sells, same-slot participation, repeated co-arrival, sequential transfers, shared operational patterns, and recurring creator-associated activity. For each edge store its source, timestamp, direction, strength, confidence, and whether it is direct on-chain evidence or a behavioural correlation. Evaluate graph features out of sample; prevent future edges from leaking into earlier wallet scores.

### D. Launch and token intelligence

Profile launch mechanics and lifecycle: creator/deployer history, initial distribution, early holder concentration, buyer diversity, repeat-wallet share, reserve depth, quote asset, instruction path, curve progression, liquidity/migration events, volume quality, sellability, and post-launch survival. Separate genuine external demand from creator/insider recycling and concentrated self-referential flow where evidence permits.

### E. Market behaviour and participant interaction

Connect wallet/creator profiles to event sequences: who buys first, who follows, who adds after pullbacks, who sells into strength, whether new buyers absorb supply, whether creator-associated wallets distribute, whether early buyers exit together, and which participant cohorts remain after a sell shock. Measure price impact relative to depth and determine whether apparent demand persists after the initiating wallets stop buying.

### F. Intelligence-to-strategy experiments

Test wallet and creator information as causal, point-in-time features, not as labels assigned with hindsight:

1. Wallet-history-only models versus market-flow-only models versus combined models.
2. Creator-history-only models versus launch-structure-only models versus combined models.
3. Known-wallet, cold-start-wallet, and unknown-identity cohorts separately.
4. Single-wallet skill versus cohort/relationship-graph features.
5. Creator-associated selling and funding-link features with strict evidence thresholds.
6. Whether intelligence improves launch selection, entry timing, sizing, dynamic exits, avoidance, and expected net utility after fees/latency.
7. Whether the same wallet/creator behaviours generalize to unseen launches and later sessions.

Every result must report coverage: how many launches/wallets have enough prior history, how many are cold start, how many identity/relationship links are uncertain, and how performance changes when uncertain links are excluded. Compare against a no-intelligence baseline. Do not promote wallet-following or creator scoring unless it adds repeatable out-of-sample net value after execution costs.

### G. Required intelligence outputs

Maintain versioned, auditable outputs for:

- wallet profile and wallet-history tables;
- creator/deployer profile and launch-history tables;
- time-aware wallet/creator relationship graph and edge evidence;
- launch risk/quality profile;
- participant-cohort behaviour report;
- wallet and creator feature coverage / cold-start report;
- out-of-sample intelligence lift report, including ablations and false-link sensitivity;
- dynamic strategy rules that cite the supporting evidence and the conditions under which they should abstain.

### H. Data requirements and limitations

The current Parsed Streams TradeEvent capture may provide wallet addresses, creator/deployer context, instruction names, quote mint/reserve fields and fee metadata when supplied by the provider. It does not automatically provide complete funding provenance, full account history, balances, every transaction, or reliable same-slot ordering. The first task after the active collection is therefore a field-coverage audit. Identify which intelligence questions are answerable from the captured tape, which require targeted public on-chain account/transaction history, and which cannot be established from available evidence. Do not claim full wallet histories from a 15-minute event stream. Preserve missingness and provenance explicitly.

This expanded mandate supersedes any narrow interpretation of the dynamic bot specification as flow-only research. The bot is the eventual consumer of the intelligence; participant understanding is a primary research output in its own right.
