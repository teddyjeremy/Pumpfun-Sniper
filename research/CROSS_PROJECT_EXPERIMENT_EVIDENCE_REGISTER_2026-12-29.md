# Cross-project experiment evidence register — 2026-12-29

**Canonical destination:** `teddyjeremy/Pumpfun-Sniper`  
**Purpose:** consolidate prior Pump.fun/Solana launch research so experiments are not repeated and findings are not confused across repositories.  
**Evidence standard:** distinguish observed on-chain data, decoded trade events, reserve/price proxies, hypothetical fills, executable quotes, and realized fills. A positive proxy is not a proven trading edge.

## Canonical integrated strategy

The consolidated findings in this register now feed the full [Integrated Rule-Based Pump.fun Scalping Strategy v1](INTEGRATED_RULE_BASED_SCALPING_STRATEGY_V1_2026-12-29.md). That specification combines reusable rules and data, rejected hypotheses, hard evidence gates, wallet/creator intelligence, regime-specific entry experts, event-driven exits, portfolio controls, new research dimensions, and a validation/promotion protocol. It remains research-only and is not a validated profitable strategy.

## Executive conclusion

Across the four reviewed projects plus the current `Pumpfun-Sniper` research, there is **not yet a validated, execution-grade profitable strategy**. There are useful findings, a few promising hypotheses, and important negative results. They must not be blended into one headline PnL because the projects use different datasets, time windows, venues, selection methods, and fill assumptions.

The strongest common lessons are:

1. **A first buy, high buyer count, positive net flow, or wallet label is not an entry edge by itself.** Several independent tests have found these signals weak, unstable, or negative after realistic costs.
2. **Price extension/chasing is dangerous.** In the prior scalping research, launches already more than 5% above their first observed mark by 3 seconds had worse subsequent marks. Treat this as a potential chase-risk feature, not a buy signal.
3. **A good-looking historical strategy can be a data-selection artifact.** The paper-trader's one-minute launch-snipe backtest was positive on its selected candle-path sample, but 409/746 tokens had no price path, the price-path source was survival/activity biased, and the strict execution-grade strategy was not validated.
4. **Missing data must block or qualify a decision.** Missing wallet, holder, quote, fee, sellability, or event-window evidence is UNKNOWN, not zero and not a pass.
5. **Exit signals need complete, causal observations and a fresh size-specific sell quote.** Stops do not guarantee their nominal loss during gaps, and a triggered exit is not a fill if no valid quote/fill is available.
6. **Selectivity is the objective, not trade count.** A low number of well-supported opportunities is acceptable; do not relax filters to manufacture frequency.
7. **Do not repeat already tested broad sweeps.** Reuse negative findings as constraints and require a genuinely new mechanism before starting another experiment.

No live trading, wallet signing, or production activation is authorized by this research register.

---

## 1. Repository separation and what each project actually did

| Repository | Main purpose | What its evidence can support | What it cannot support |
|---|---|---|---|
| [entry-and-exit](https://github.com/teddyjeremy/entry-and-exit) | Deep collection and first-pass analysis of a small failed-launch cohort; a deterministic entry/exit replay was attempted | Decoder/data-quality lessons; evidence that the tested strict setup did not pass in its one-hour cohort | A profitable strategy, because no official strategy entries passed and price was a reserve-delta proxy |
| [scalping-bot](https://github.com/teddyjeremy/scalping-bot) | Multi-venue data collector and historical research pipeline design (Pump.fun + StonkFun/LaunchLab; post-migration venue tracking) | Strong collector schema, event provenance, wallet/creator separation, fee/quote/reserve/holder coverage requirements | A proven entry/exit strategy; its README describes a collector, and its Nov 1 rule lab shows an initially tiny/incomplete cohort |
| [pumpfun-paper-trader](https://github.com/teddyjeremy/pumpfun-paper-trader) | Historical strategy comparisons, paper portfolio accounting, strict entry audit, adaptive exit engine and migration-aware lifecycle | A historical candle-path hypothesis worth retaining as a *biased research lead*; useful portfolio and lifecycle engineering rules | An execution-grade profitable bot; its positive result is selection-biased and uses coarse price paths, while strict entry readiness requires evidence not present in historical artifacts |
| [Pumpfun-Sniper](https://github.com/teddyjeremy/Pumpfun-Sniper) | Current causal launch research, wallet/creator intelligence, reserve-chain reconstruction, dynamic entry/exit walk-forward | Best current place for unified causal evidence and further independent validation | A validated strategy today; current walk-forward and executable replays have not established positive net expectancy |

**Important:** `scalping-bot` uses the HF dataset `ndeda/solana-scalping-data`; it is not the current `Pumpfun-Sniper` dataset. Do not copy its files into the current repository or combine its observations with current Session5/Run13/other archives. Import research conclusions with provenance only.

---

## 2. Project-by-project experiment findings

### A. `entry-and-exit` — 2026-11-10 00:00 UTC cohort

Source records:
- [README / collector scope](https://github.com/teddyjeremy/entry-and-exit/blob/main/README.md)
- [First-pass cohort review](https://github.com/teddyjeremy/entry-and-exit/blob/main/analysis/reports/2026-11-10-00-first-pass-review.md)
- [Hourly strategy replay implementation](https://github.com/teddyjeremy/entry-and-exit/blob/main/replay_hourly_strategy.py)
- [Replay summary](https://github.com/teddyjeremy/entry-and-exit/blob/main/data/hourly/2026-11-10/00/analysis/strategy-replay-summary.json)
- [Analysis summary](https://github.com/teddyjeremy/entry-and-exit/blob/main/data/hourly/2026-11-10/00/analysis/analysis-summary.json)

**Collection and cohort**
- 1,614 launches observed in the hour; 389 passed the first-pass screen and had complete mint + bonding-curve histories through launch + 3,600 seconds.
- 29,833 decoded BUY-side events, 26,011 SELL-side events, 56,094 curve-state observations and 5,773 unclassified wallet flows.
- These were provisional transfer/delta-derived observations, not canonical Pump swaps or executable notional.

**Buyer breadth and concentration**
- In the 389 coins, 304 (78.1%) had 5–9 first-10-second buyers; median 6; 90th percentile 13.
- 191/389 had top-one buyer token-volume share above 50%; 280/389 had top-five share above 80%; median top-five share was about 90.3%.
- This suggests concentration is common and potentially useful as a risk descriptor, but the field was gross decoded token-volume share, not independent-wallet share. It was not validated as a profitable cutoff.
- Creator selling was common: 368/389 had at least one decoded creator SELL event, but count alone is not a valid reject rule. Timing, amount, creator inventory sold, and identity confidence matter.

**Decoder and measurement failures identified**
- 30/389 had unclassified flows above 25% of transaction count; 41/389 had a mismatch between initial screen buyer counts and reconstructed counts.
- The decoder did not decode Pump instruction bytes; it relied on transfers and signed balance deltas. Native wallet deltas can include rent, tips, fees and unrelated movements. Curve reserve deltas were not absolute reserves or reliable execution prices.
- Required follow-up identified by that project: decode actual Pump instructions/events; retain per-event classification confidence; reconcile token balances, transfers and curve movements; add time-resolved creator and wallet behaviour; build quote-based execution replay; add point-in-time funding/holder relationship analysis.

**Entry/exit replay**
The replay's proposed entry was very restrictive: within 60 seconds, a 20% impulse, 10–40% pullback, 1% reclaim, 1–2 second confirmation, three rolling two-second flow windows, each with >3:1 buy/sell pressure and at least three unique buyers, plus at least five distinct buyers overall, seller/buyer cap, top buyer share <=72%, creator check and other safety conditions.

Results across all 389 coins:
- 212 had no 20% impulse.
- 81 had a pullback exceeding 40%.
- 18 had no qualifying 10–40% pullback.
- 25 confirmed price setups failed the three-window flow requirements; all 25 failed at least one of minimum three unique buyers/window, >3:1 pressure, seller/buyer ratio, and five-distinct-buyer requirement.
- 23 of those 25 also failed the 72% largest-buyer cap.
- **Official strategy trades: 0.** No entry passed the complete rule set.
- A separate counterfactual that omitted the mandatory flow filter produced 34 setups, 8 wins and 26 losses; gross mean -3.52%, median -10.73%; after an *illustrative* 4% cost haircut, mean -7.38%, median -14.30%. This was explicitly not the official strategy.

**Conclusion:** this project did not discover a profitable entry. It demonstrated that the proposed impulse/pullback/reclaim plus strict flow gate was too restrictive for this cohort (zero entries), while relaxing the flow gate did not rescue the price setups (negative counterfactual returns). Do not reuse these exact thresholds as a strategy. Retain the decoder warnings and the principle that buyer count/concentration require outcome and execution validation.

### B. `scalping-bot` — collector and November 1 rule lab

Source records:
- [README](https://github.com/teddyjeremy/scalping-bot/blob/main/README.md)
- [Data collection v3 design](https://github.com/teddyjeremy/scalping-bot/blob/main/docs/data-collection-v3.md)
- [Nov 1 deterministic rule lab](https://github.com/teddyjeremy/scalping-bot/blob/main/research/nov1_rule_lab.md)
- [Paper strategy implementation](https://github.com/teddyjeremy/scalping-bot/blob/main/src/paper-strategy.ts)

**What the project built**
- Exact Pump create/create_v2 launch detection and token-program ownership checks; LaunchLab initialization decoding; explicit creator versus launch fee-payer distinction.
- Raw transaction evidence, decoded Pump TradeEvent / PumpSwap / LaunchLab / Raydium CPMM events, reserve state, quote-asset-aware prices, network fee fields, timed snapshots, top-holder snapshots and per-wallet profiles.
- Creator, sniper, bot and bundle labels are explicitly heuristic candidates, not identity proofs. Same-slot activity and timing alone do not prove common ownership.
- Quote amounts remain in their native quote asset; USD is null when a trusted conversion is unavailable. Reserve-derived prices and hypothetical constant-product quotes are not guaranteed executable fills.
- The collector design requires a full launch universe, exact ten-minute coverage, resumable per-mint checkpoints, idempotent uploads, explicit gap accounting, raw/derived separation and readback verification.

**November 1 rule lab status**
- Initial audit on 2026-11-25: **zero coins verified as RESEARCH_READY**. One named coin had one buy and only 1/60 ten-second buckets observed; it was PARTIAL.
- A later partial scan of the first 60 ledger entries found 10 transaction-complete records, but all 10 still had `researchReady=false` due missing historical price, holder, liquidity or failed-transaction evidence. The scan was not the entire day.
- The strongest sample had 1,776 trade events (1,003 buys, 773 sells), 526 unique buyers and 384.95 SOL buy vs 349.32 SOL sell volume, but the price series was quote-per-token, reported 65.64% max drawdown, and had no fee data. This is descriptive flow, not net PnL.
- The project explicitly says no 30-minute reconstruction for that Nov 1 experiment; its defined capture window was 600 seconds.

**Rule hypotheses proposed, not proven**
Early flow, buyer acceleration/repeat participation, concentration, creator/deployer distribution, price/reserve response, failed transactions, liquidity and cost burden. Entry and exit ideas were listed as candidates for later research. The lab insists on chronological splits, fee-inclusive returns, adverse/favourable excursion, missed winners/avoided losers and missing-as-unknown semantics.

**Conclusion:** `scalping-bot` is primarily a valuable data-engineering and feature-source project, not a validated strategy result. Its major lesson is that a token directory or successful workflow does not make a coin research-ready. Do not treat its candidate labels or quote-denominated price path as proof of a tradable edge.

### C. `pumpfun-paper-trader` — historical strategy comparison and strict paper rules

Source records:
- [Rules and historical comparison](https://github.com/teddyjeremy/pumpfun-paper-trader/blob/main/RULES.md)
- [Strategy specification](https://github.com/teddyjeremy/pumpfun-paper-trader/blob/main/docs/STRATEGY.md)
- [Historical profitability backtest methodology](https://github.com/teddyjeremy/pumpfun-paper-trader/blob/main/docs/HISTORICAL_PROFITABILITY_BACKTEST.md)
- [Exit engine implementation](https://github.com/teddyjeremy/pumpfun-paper-trader/blob/main/docs/EXIT_ENGINE.md)
- [Migration and dynamic-exit limitations](https://github.com/teddyjeremy/pumpfun-paper-trader/blob/main/docs/MIGRATION_AND_DYNAMIC_EXITS.md)
- [Recorded backtest report](https://github.com/teddyjeremy/pumpfun-paper-trader/blob/main/data/helius/backtest-report.json)
- [Chosen research candidate configuration](https://github.com/teddyjeremy/pumpfun-paper-trader/blob/main/data/helius/chosen-strategy.json)

**Historical sample and selection bias**
- 746 Pump.fun tokens dated Nov 8–14, 2026.
- Only 167 had price paths; 409 of the 746 had no path and were excluded from PnL. The dataset was biased toward tokens still tracked by GeckoTerminal/GMGN; 283 and 431 records were on Nov 13 and Nov 14 respectively, versus only 32 across Nov 8–12.
- Holdout was Nov 14; earlier days were training.
- Modelled variable round-trip cost was 3.08%, plus about $0.0022 fixed network fee at the assumed SOL price and about $0.109 token-account rent locked until close. These were model assumptions based on fee config/recent transactions, not historical exact per-fill quote evidence.

**Compared historical price-path families (one-minute launch entry / coarse candles)**
- Unfiltered launch: train 65 trades, expectancy +$0.0345; holdout 102, +$0.0196.
- Launch + light creator/rug filter (skip early dev sale and creator hold >8%): train 57, +$0.0345; holdout 77, +$0.0288.
- Strict rug filter: train 24, +$0.0624; holdout 24, +$0.0373, but sharply reduced trade count.
- Momentum-5m: train expectancy +$0.0371; holdout 49 trades, **-$0.0044** (negative).
- Graduation-1m: holdout 36 trades, +$0.0263.
- Copy trading was not meaningfully testable: 61 wallet rows, 51 appeared on only one token, and no per-mint buy timestamps existed; only 3 wallets met a rough eligibility descriptor.

The selected `launch-snipe-1m-2x-15m` report shows 77 holdout trades, 40.3% win rate, +$0.0288 expectancy, +$2.219 holdout PnL, and 60 portfolio trades after a two-slot cap (17 skipped), ending equity $4.24 from $2.40 with 17.54% max drawdown. But this is a **single biased holdout day and price-path proxy**, not execution-grade proof. Losses were often materially worse than the nominal -5% stop because coarse candle gaps passed through the stop; the worst holdout print was about -81%. The nominal stop did not cap realized loss at 5%.

**Why it is not the current strategy**
- The positive candidate depended on 1-minute candle-path entry and a 2x target / 15-minute cap. That conflicts with our current short-duration, event-driven, no-fixed-hold objective and does not prove actual entry/exit fills.
- The historical price paths were selectively available; 409 tokens had no path. This is a severe survivorship/activity bias risk.
- The report's strict execution-grade track is separate: 15 mandatory rules, including verified age/impulse/pullback/reclaim/flow, five distinct buyers, <=72% top-buyer share, creator/holder/cluster clearance, >=70% attribution confidence, reviewed thresholds, fresh executable quote and <=4% round-trip cost. Missing evidence is WATCH, not BUY.
- Historical artifacts lacked historical size-specific SDK buy/sell quotes, complete wallet/holder evidence, reviewed volume calibration, and exact per-trade network/priority/provider/rent costs. Therefore reserve-price proxy returns are not executable PnL.
- The strict strategy track must not be conflated with the more permissive candle-path research proxy.

**Exit and lifecycle engineering lessons**
- Protective rules in the specification: -5% net hard stop; trailing activates at +10% and sits 40% below the high; monotonic profit locks (+5% after +10%, +15% after +50%, +40% after +100%, +80% after +200%); no maximum hold in the newer specification.
- Dynamic exhaustion candidate families: (1) order-flow pressure, (2) participation decay, (3) liquidity/reserve drain, (4) weaker price response per unit buy flow, (5) large-holder distribution. Correlated features count as one family, not multiple votes.
- Candidate calibration values (buy/sell ratio, buy-volume decline, buyer-rate decline, sell expansion, price-response decline, liquidity drop) are configuration candidates, not statistically validated thresholds.
- Missing/incomplete windows never mean zero buying. A dynamic exit needs consecutive complete comparable windows and a fresh full-position sell quote.
- Migration is a state change, not an automatic sell. Verify the actual migrated pool and get a fresh quote. If unavailable, keep the position open/blocked; never invent a curve fill or release the portfolio slot.
- Current documented limitation: PumpSwap dynamic event decoding / complete migrated-market window coverage was not fully connected; migrated positions could be protected by quotes and hard/protective stops, but dynamic-exhaustion evidence was unavailable.

**Conclusion:** retain the light creator-risk hypothesis only as a *research candidate* with its bias prominently attached; do not port the positive expectancy into our strategy scorecard. The more important reusable lessons are cost accounting, no-gap-stop guarantees, strict separation of proxy and execution evidence, fail-closed missing data, and migration-aware position lifecycle.

### D. Current `Pumpfun-Sniper` — findings to carry forward

This repository remains the canonical evidence store. The following are current research findings already documented in its research history and previous audits; they are summarized here to prevent redundant experiments.

**Entry and selection**
- First external buy alone is not a reliable entry.
- Matched first/second/third external-buy and 2/4/6-slot waits did not show stable improvement; resolved-only cohorts were negative.
- Earlier entry-feature ablations and creator-aware variants did not establish robust improvement. Creator-aware v6 did not improve v3/v5 (same 54 candidates, 50 resolved; mean net approximately -5.28%, -5.53%, -5.58%).
- Price extension/chasing, buyer count, buyer breadth and concentration should be treated as context/risk features, not standalone buy triggers.
- Pullback/reclaim and early impulse tests did not find stable continuation after costs.
- A selective pressure hypothesis (cumulative external net SOL flow / post-decision virtual SOL reserves >2%) produced positive *reserve-mark* candidate subsets in Session5 and Run13, but the 2% cutoff was selected after looking at Run13 and the outcome is not an executable fill. It is exploratory, not forward validated. It must not be represented as a proven edge.
- The first-successor flow-exit variant was also exploratory and had meaningful tail losses/unresolved outcomes; do not promote it from its positive average.

**Wallet and creator intelligence**
- Creator net-selling alone had weak predictive power (AUC about 0.522 in the tested audit).
- Creator identity must come from the actual creator field/signer evidence; fee payer, creator, trader/user, token owner and funder are distinct roles. A simplistic `user != creator` rule was invalid in one audit because original creator-signed sell transactions were misclassified as mismatches.
- Wallet histories were previously incomplete due pagination caps; pagination fixes improved collection but coverage/confidence must still be reported.
- Wallet ranking, relationship graphs, sniper/bot heuristics, HHI and buyer concentration did not show robust standalone predictive edge. They remain context and risk descriptors, not automatic buys/vetoes.
- Funding links and timing clusters are candidate relationships, not proof of common ownership.

**Execution, exits and risk**
- Strict quote/execution replay of a three-transaction high-conviction candidate (Runs 16–17, 24 completed trades) produced 6 wins / 18 losses, net -$3.100462, profit factor 0.386765. Candidate rejected.
- Earlier positive multi-buyer marks were counterfactual/mark-based and relied on same-slot or partial transaction assumptions; not executable results.
- Adaptive stop/trailing combinations, creator-flow variants, wallet augmentation and broad regime policies have not established stable positive expectancy.
- Five-session dynamic walk-forward processed 26,212 snapshots and abstained on all at the tested fee/slippage settings. Only 120/1,308 feature-bearing labels resolved in one event-fee replay; resolved-only mean was negative and unresolved coverage was too high to infer whole-cohort expectancy.
- Execution data gaps remain material: block time and transaction index were missing in large portions of parsed TradeEvents; raw transaction metadata join coverage was incomplete; compute-unit and pre/post balance arrays were absent in the audited archive.
- Reserve-chain reconstruction can provide exact linked state transitions within a component, but it does not establish a globally ordered event tape or resolve all same-slot cross-signature ordering.
- Dynamic exit policy must compare continuation evidence against current executable liquidation value; no fixed minimum or maximum hold should be inserted. If no reliable quote, do not pretend the trigger filled.
- Position sizing must account for executable depth/impact, tail risk, fee burden, evidence uncertainty, correlation and concurrent exposure.

**Data and security**
- Security fixture tests passed contract validation but all abstained: liquidity/sellability/unknown evidence should block entry rather than be treated as safe.
- The 30-minute Parsed Streams batch (Run 52148521337) contained 1,149 launches and 43,157 TradeEvents; this is an existing run, not a new collection.
- Existing collection and derived research must preserve rejected, abstained, unresolved, partial and completed candidates to avoid survivorship bias.

**Conclusion:** current research does not support turning the existing feature stack into a BUY score yet. The candidate engine should remain fail-closed until a new, independent hypothesis survives causal, time-separated, execution-aware validation.

---

## 2E. New breadth/concentration audit — Run 52527353823

The previously failed breadth/concentration audit was rerun successfully after fixing the import path. It used Session5 as training and Run13 as evaluation. Full report: [Breadth/concentration audit Run 52527353823](BREADTH_CONCENTRATION_AUDIT_RUN_52527353823_2026-12-29.md).

- Session5 training: 97 unique mints; 41 pressure candidates with concentration; minimum support 20 satisfied; learned median top-buyer share 1.0.
- Run13 evaluation: 321 unique mints. All-mint cohort 282 resolved / 39 unresolved, mean -155.33 bps, median -309.70 bps, 29.1% positive.
- 2% reserve-normalized pressure-only: 103/103 resolved, mean +170.85 bps, median +145.58 bps, 68.0% positive, p10 -425.92 bps, worst -1309.17 bps, CVaR10 -916.21 bps.
- Pressure-only remained +70.85 bps mean under an additional 100 bps cost stress, but positive rate fell to 54.4%, p10 -525.92 bps and CVaR10 -1016.21 bps.
- Adding at least two buyers and a training-median low-concentration condition reduced coverage to 6/321 (1.87%) and produced mean -111.49 bps, median -252.83 bps, 33.3% positive.

**Decision:** reject simple breadth + low-concentration as a standalone overlay; do not add a universal buyer-count or concentration cutoff. Retain the pressure-only result as exploratory, because Run13 was previously inspected, the 103/103 resolved cohort has a material selection/coverage question, and outcomes are reserve-quote proxies with fixed network-fee assumptions—not executable fills. No entry authorization.

## 3. Cross-project experiment matrix — what to retain and what not to repeat

| Experiment / feature family | Evidence across projects | Current disposition |
|---|---|---|
| First buy / first external buy | First-buy baselines negative in current and prior scalper research | Reject as standalone entry |
| Buyer count / buyer breadth | Common in many launches; strict thresholds produced zero entries in entry-and-exit; current ablations not robust | Context only; do not rerun simple count sweeps |
| Top-buyer / holder concentration | High decoded volume concentration common; HHI and top-share tested without robust standalone edge; current breadth/concentration run failed before evaluation | Risk descriptor only; fix run if still useful, but do not claim a result |
| Positive net flow / buy-sell ratio | Mark-based positives sometimes appeared, but exact curve replay and cost hurdles weakened them; first-buy/flow gates not enough | Only as part of a new multi-family hypothesis; no standalone trigger |
| Impulse / pullback / reclaim | Strict rules yielded zero official entries in one cohort; relaxed counterfactual negative; other pullback/reclaim audits not robust | Do not repeat same rule family with slightly changed cutoffs |
| Price extension / chase | >5% extension by 3s associated with worse 30s forward marks in prior repo | Candidate anti-chase risk veto; needs independent current validation if reused |
| Creator selling | Common; event count weak; creator AUC ~0.522; identity semantics caused errors | Use time/amount/inventory/identity-confidence context; no simple creator-sell count veto |
| Sniper/bot/bundle labels | Heuristics and funding/timing clusters are not proof; no robust standalone edge | Keep evidence and confidence; never treat label as ground truth |
| Wallet copy trading / ranking | Insufficient per-mint timestamps in paper-trader; current wallet intelligence not robust | Do not use as buy signal |
| Fixed stop / trailing / profit locks | Stops gap through; adaptive combinations not stable in current executable replays | Protective risk controls only; not an edge claim |
| Dynamic exhaustion exits | Plausible independent evidence families; thresholds remain calibration candidates; incomplete windows/venues | Retain as a research architecture, not a validated trigger |
| Migration handling | Migration is not an exit; migrated venue must be verified and separately decoded/quoted | Retain as mandatory lifecycle invariant |
| Fee and execution modelling | Proxy costs and missing quotes materially affect conclusions | Upgrade execution evidence before any strategy promotion |
| Security / sellability | Unknown liquidity/sellability must abstain | Mandatory fail-closed gate |

---

## 4. What a valid next strategy experiment must look like

Do not run another arbitrary threshold sweep. Every proposed experiment must have a written pre-registration with:

1. **Mechanism:** explain why this feature should predict future executable return, not merely correlate with past price movement.
2. **Prediction:** state the expected direction and the primary metric before opening evaluation outcomes.
3. **Unit:** one decision per mint/launch, with a stable causal chain position and strict later-event ordering.
4. **Information boundary:** only fields observable at decision time may be entry features. Future events are outcomes only.
5. **Data boundary:** freeze training and evaluation sessions; no tuning on the evaluation session; Session6 remains sealed.
6. **Coverage:** report all discovered launches, selected, rejected, abstained, resolved and unresolved counts. Include feature coverage and reasons.
7. **Execution:** use size-specific buy/sell quotes or explicitly label a reserve-mark proxy. Include protocol/creator/platform fees, network/priority fees, rent, impact, slippage, latency, failed attempts and no-fill probability where evidence exists.
8. **Outcome:** net executable PnL, expectancy, profit factor, win rate, median, p10, worst, CVaR10, max drawdown, adverse/favourable excursion, holding-time distribution and post-exit continuation.
9. **Robustness:** cost stress, session-level results, uncertainty intervals and sensitivity to missingness. Unresolved exposure must not disappear from the denominator.
10. **Decision:** promote only if the result is repeatable on unseen sessions and survives cost stress. Otherwise reject or mark inconclusive and add it to the no-repeat matrix.

A smaller selected cohort is not automatically better. Report opportunity loss and false rejection: how many eventual strong outcomes were filtered out, and how many risky outcomes were retained.

## 5. Immediate repository actions and audit trail

- This register is a research summary, not a code strategy or permission to trade.
- Keep all original repositories, datasets and archives unchanged. Only the written research conclusions are consolidated here.
- The current breadth/concentration workflow (run [52516534899](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52516534899)) successfully downloaded and reconstructed the paired archives:
  - Session5: 10,363 decision examples; 10,234 resolved; 129 unresolved; 10,234 exact reserve edges.
  - Run13: 41,966 decision examples; 41,588 resolved; 378 unresolved; 41,588 exact reserve edges.
  - It then failed before evaluating the hypothesis due to `ModuleNotFoundError: No module named 'analysis'` when importing `analysis.dynamic_strategy_selective_replay`. No breadth/concentration outcome report was produced. This is an infrastructure/import failure, **not a negative or positive strategy result**.
- The import defect was corrected by adding the repository root to `sys.path` before importing the shared analysis module (commit `936d0f8`). The automatically triggered breadth-audit rerun was then cancelled before any job started; it produced no new result. The code fix is committed, but the audit remains **pending a successful rerun**.
- The run was on PR #46 branch `research/integrated-dynamic-intelligence-pipeline`. PR #46 remains open/draft and must not be merged without explicit approval.
- Session6 remains sealed. Run13 and prior archives remain immutable.
- Do not claim that this register validates a profitable strategy. The current result is a much clearer map of what was tried, what failed, what is only a hypothesis, and what evidence is still missing.

## 6. Primary source links

- [entry-and-exit](https://github.com/teddyjeremy/entry-and-exit)
- [scalping-bot](https://github.com/teddyjeremy/scalping-bot)
- [pumpfun-paper-trader](https://github.com/teddyjeremy/pumpfun-paper-trader)
- [Pumpfun-Sniper](https://github.com/teddyjeremy/Pumpfun-Sniper)
- [Previous pumpfun-scalper research log](https://github.com/teddyjeremy/pumpfun-scalper/blob/main/research/SNIPER_RESEARCH_LOG.md) — separate legacy repository; findings are referenced only where summarized above, never mixed as current-repo data.
