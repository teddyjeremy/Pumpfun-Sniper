# First-10-second strategy module scorecard

Date: 2026-12-22  
Purpose: maintain separate, evidence-based modules before constructing a combined strategy. This is a research register, not a live-trading specification.

## Promotion standard

A module is not a winner because it has a high in-sample return. To qualify for combination it must:
1. Use only information available before the simulated entry.
2. Be tested on independent collection sessions or a chronological holdout not used to design it.
3. Use a fixed $1 bonding-curve fill model with entry and exit impact, protocol/platform fees, priority fees, latency, failed transactions and sellability.
4. Report unique launches, no-entry cases, all losses, median/mean, tail losses, and per-session performance.
5. Add measurable improvement when layered on the frozen base strategy, not merely look good in isolation.
6. Remain robust to modest parameter changes and delayed execution.

## Current module register

| Module | Evidence so far | Status | Current decision |
|---|---|---|---|
| Strict early impulse v0.3 | 8 in-sample entries; 0/323 normal-mode launches passed in the independent Dec 22 session; fixed-$1 replay did not establish an independently replicated edge | Failed independent replication | Rejected as a strategy; retain historical result only, do not retune on these sessions |
| Broad first-500ms buyer activity | 67–68 candidates depending on reconstruction; proxy returns weak after fees | Not promoted | Do not use as a standalone entry |
| Repeated wallet-pair / cluster co-arrival | General known-pair signal negative; repeated synchrony does not reliably predict next-launch returns | Rejected as standalone entry | Context only; no copy-trading |
| Historical wallet win-rate score | Walk-forward scores did not produce positive net returns in the tested exit proxies | Rejected as standalone entry | Do not rank/copy wallets |
| Wallet first-sell style | No-sell raw group looked better, but same-mint near-time comparison showed no separation; partial sells are a small cohort | Unvalidated context feature | Do not use as entry or veto yet |
| Wallet realised P&L history | Prior realised profitability did not predict better next-launch spot outcomes | Rejected as standalone entry | Do not copy profitable wallets |
| Reserve-relative sell pressure | 2,650 sells across 382 mints; immediate impact scales with sell size, later marks are non-monotonic | Mechanical depth descriptor; not a standalone predictor | Keep as market-state context only |\n| Reserve-relative sell exit overlay | On 8 strict-impulse entries, a 2% reserve trigger improved worst net mark from -12.07% to -1.88% but reduced proxy P&L from +$1.4365 to +$1.3867; tighter fixed -3% to -6% stops had +$1.472 proxy P&L but worst mark -8.52% | Risk-control hypothesis; tiny single-session cohort; sparse marks | Do not promote; compare unchanged on independent sessions with execution delay and $1 fills |\n| Post-sell 250ms net flow | Positive net flow had 45.9% positive forward 250ms marks vs 33.7% for non-positive flow, but both medians were negative and 500ms edge disappeared | Weak short-horizon candidate; one session | Do not promote; test only on independent sessions |
| Post-sell absorption | Small/unstable differences; contemporaneous flow is partly tautological | Unvalidated | No rule approved |
| Pair/cluster sell lead-lag | Not consistently more predictive than matched ordinary sells | Rejected as standalone signal | No rule approved |



## Post-large-sell recovery-entry replay — 2026-12-22

| Module | Evidence so far | Status | Current decision |
|---|---|---|---|
| Large-sell recovery + external-buy confirmation | Dec 21: 70 entries, mean -0.43% / median +5.50% at 2.5pp cost; Dec 22: 15 entries, mean -3.27% / median -7.50%; negative mean across sessions at 2.5pp | Rejected / not replicated | Do not promote. Keep reserve-relative sell size as a mechanical depth descriptor only |

The tested rule waits for a >=1%-of-depth sell, recovery to the pre-sell mark within 2s, then enters on the first strictly later external buy. TP +8% / SL -5%, last mark by 10s otherwise. Dec 21's one same-receipt-time TP/SL conflict was excluded. The 2.5pp cost proxy is simplified; actual $1 curve fills, transaction index, latency and sellability remain unmodelled. Full report: `research/FIRST_10S_POST_LARGE_SELL_RECOVERY_ENTRY_REPLAY_2026-12-22.md`.

## Combination plan

Do not combine every feature into a large rule set. First validate modules independently, then run ablations:

- Base: frozen strict early-impulse candidate.
- Base + reserve-relative sell-pressure / depth filter.
- Base + short-window net-flow confirmation.
- Base + buyer breadth / arrival timing.
- Base + wallet risk context, only if a wallet feature independently passes a holdout.
- Best independently validated combination, followed by a final untouched holdout.

For every layer, compare against the base on the same eligible launches and execution assumptions. Record whether the layer improves net expectancy, worst loss, drawdown, fill rate, and number of trades. A layer that only reduces trades without improving risk-adjusted net results should not be retained.

## Data requirements before final strategy

- At least several independent collection sessions across different market conditions.
- Exact transaction index / reliable ordering.
- Actual bonding-curve reserve state at simulated entry and exit.
- Realistic $1 quote/impact, priority fees and latency.
- Failed buy/sell and non-sellable token handling.
- Creator/insider and Mayhem exclusion consistency.
- Frozen training, validation and final holdout partitions.

## Current conclusion

The only candidate with a strong in-sample first-10s impulse result is the strict early-impulse screen, but it has only eight entry-eligible launches and is not validated. Wallet intelligence has not produced a standalone profitable entry rule. The latest sell-pressure / net-flow audit found mechanically predictable immediate impact, but no robust forward absorption signal: the apparent same-window net-flow edge largely disappears when price is measured strictly after the flow window. Keep reserve-relative sell size as a depth descriptor and 250ms net flow as a weak hypothesis only. A 2% reserve-relative post-entry sell exit reduced the worst observed loss in the eight-entry strict cohort but also cut one winner and slightly reduced total proxy P&L; it is a risk-control hypothesis, not an approved rule. Next priority remains independent-session validation of the frozen base and this exit overlay. Build the final combined strategy only after modules survive those tests.


## Independent session update — 2026-12-22

The frozen Strict Early Impulse v0.3 screen did not replicate in the new independent session: 0/323 normal-mode launches passed the full first-500ms conjunction. The previous eight-entry result remains an in-sample observation only; the module is **not independently replicated** and remains unapproved. Do not tune the frozen thresholds using this session.

The separate collector v0.2 2-second shortlist passed 7 launches, with 5 entry proxies; only 1/5 was positive after the simplified 2.5pp cost proxy (mean -1.01%, median -2.50%). This activity-only shortlist is not promoted. The session is still a single 30-minute holdout with receipt-time ordering, incomplete compact-event coverage on 78 normal launches, and no executable fill model. See `research/INDEPENDENT_SESSION_AUDIT_2026-12-22_FIRST_10S.md`.


| Creator first-2s sell presence | Exploratory 62 entry/mark cases: creator-sell group 11 (median +12.49%, 63.6% positive), no-sell group 51 (median -0.80%, 47.1% positive); coarse activity strata too small | Confounded descriptive feature only | Reject a creator-sell veto; do not treat creator sells as bullish; retain separate creator-flow measurements |


## Cross-dataset audit — 2026-12-22

The first two independent sessions were tested with common first-10s entry and exit rules. No tested rule produced positive mean net results on both datasets. The rolling 500ms external-flow confirmation (>=2 external buyers, >=2 buys, >=0.20 SOL net buy, TP +8% / SL -5%) returned -1.38% mean on Dec 21 (91 trades) and +0.59% on Dec 22 (26 trades); it is not replicated. The first-2s breadth/net-flow screen with TP +25% / SL -12% was -1.96% mean on Dec 21 and +4.32% on Dec 22, with negative median in both sessions. The frozen strict impulse screen also failed the Dec 22 independent session at 0/323.

**Cross-session decision: no winning or approved base strategy.** Do not combine these filters or retune them to fit these two samples. The next priority is normalizing the two datasets and validating a fixed $1 curve execution model, then using a third untouched session as final holdout. Full details and reproducible script: `research/CROSS_DATASET_STRATEGY_AUDIT_2026-12-22.md` and `analysis/cross-dataset-strategy-audit.py`.


## Deep structure audit — 2026-12-22

A stricter receipt-time replay corrected an earlier breakout calculation that accepted same-timestamp signal/entry events. With entry strictly after the signal timestamp, the 1s-high breakout + 500ms external-flow rule was negative on both sessions: Dec 21 n=69, mean -1.36%, median +0.90%; Dec 22 n=19, mean -0.94%, median -1.07%.

A quiet-start / second-wave variant (first-2s return <=5%, breakout +0.5% over prior 1s high, >=2 external buys from >=2 wallets, trailing 500ms net external buy >=0.50 SOL) showed positive zero-delay spot proxies on both sessions (Dec 21 n=19, mean +0.91%, median +5.75%; Dec 22 n=8, mean +3.37%, median +5.37%). It failed a common latency test: at +100ms, Dec 21 mean -4.78% while Dec 22 remained +3.37%; at +500ms the signs reversed (+2.74% / -1.45%). Dec 21 also had 11/19 signal-to-entry pairs in the same slot, with no transaction index to establish order. **Status: research lead only, not an edge and not approved.**

Reserve-relative sell size reproduced its immediate mechanical price impact across both datasets. Keep as depth/risk context only. Same-slot concentration and repeat-wallet activity were not consistent enough for a standalone rule. A post-entry 40–47 SOL reserve band was rejected as look-ahead contaminated; use signal-time reserves only.

Cross-session shallow models did not establish stable predictive transfer. Full findings: `research/DEEP_STRUCTURE_AUDIT_FIRST_10S_2026-12-22.md`.


## Atomic multi-wallet transaction / wallet choreography — 2026-12-22

| Module | Evidence so far | Status | Current decision |
|---|---|---|---|
| Atomic multi-wallet buy batch | First-500ms atomic batches: Dec21 n=15, median post-signal mark +23.42%; Dec22 n=14, median +10.53%. At +100ms delayed entry, mean net proxy -2.3% / -4.9%, with 40.0% / 7.7% positive | Strong descriptive wallet-intelligence lead; execution edge rejected | Keep as watchlist / market-state feature only. Do not copy or enter on batch detection |
| Repeated exact wallet buy-size choreography | Dec22 three-wallet templates repeated on 3 launches (2.149633 SOL and 2.389242 SOL groups) and 6 launches (0.197531 SOL group); no observed sells in first 10s | Descriptive repeated-automation pattern; ownership unproven | Track transaction templates, but do not infer same owner or insider status |
| Cross-session returning-wallet score | 71 wallets repeated across sessions; historical wallet activity did not improve direct entry simulation | Rejected as standalone entry | No copy-trading or historical win-rate rank |

The atomic-batch association is measured from the post-batch mark and is not executable. Within-transaction instruction order is known, but cross-transaction receipt-time ordering is not. Fixed $1 curve quotes, priority fees, actual latency and sellability are still missing. Full report: `research/FIRST_10S_ATOMIC_MULTI_WALLET_CHOREOGRAPHY_AUDIT_2026-12-22.md`.


## Atomic-batch pullback/reclaim follow-up — 2026-12-22

| Module | Evidence so far | Status | Current decision |
|---|---|---|---|
| Atomic batch → pullback/reclaim + independent second-wave buying | Dec21 n=10, mean -2.30% / median -7.50%, 40.0% positive; Dec22 n=1, -7.50%. At +100ms mean -2.05% / -5.94% respectively | Failed exploratory test; Dec22 sample too small for replication | Do not promote. Keep atomic batches as alert/context only; do not tune the pullback or flow thresholds on these two sessions |

Rule tested: first atomic buy batch within 500ms with >=2 distinct external users; subsequent 2–20% pullback from post-batch high; reclaim >=0.5% above prior 500ms high; >=2 non-batch external buyers and >=0.25 SOL net external buying in trailing 500ms; entry on next strictly later non-batch external buy. TP +8% / SL -5%, 2.5pp round-trip cost proxy. Full details: `research/FIRST_10S_ATOMIC_BATCH_PULLBACK_RECLAIM_AUDIT_2026-12-22.md`.

**Decision:** this follow-up does not change the scorecard. No approved or validated profitable base strategy exists yet.


### Raw fee-payer fingerprint follow-up — 2026-12-22

Two repeated three-wallet groups had six raw transaction records available. Within each group, the same participating wallet paid the network fee in all three repeated batch transactions; each buyer also funded its own trade, with per-wallet amounts repeated across launches. This supports a repeatable transaction-template / possible submitter-role description, not common ownership or creator linkage. Keep as descriptive wallet-intelligence metadata only. The six-launch small-size group lacked corresponding raw records for this check. Details: `research/FIRST_10S_ATOMIC_MULTI_WALLET_CHOREOGRAPHY_AUDIT_2026-12-22.md`.


## On-chain fee reconciliation — 2026-12-22

The two sessions' TradeEvent fee fields reconcile to 95 bps protocol + 30 bps creator (~1.25% total) and 195 bps protocol + 30 bps creator (2.25% total). In Dec21 decoded events, the 195-bps group has an explicit 1% `block0_fee` component; Dec22 compact events show the same 195-bps group, all in the launch slot, but do not export the separate component. The `buyback_fee` is approximately 50% of the protocol `fee` field and is a subset, not an additional cost. Some same-slot events still show 95 bps, so use actual fee fields rather than slot equality to price a trade.

The 2.5pp round-trip proxy is a reasonable first-order fee-only approximation for a 95-bps entry and exit. A 195-bps Block0 entry followed by a normal exit has approximately 3.5pp fee-only burden; if both sides are Block0-priced, approximately 4.5pp. The Dec21 Strict Early Impulse 8-entry in-sample replay repriced with observed per-event fees: mean +17.48%, median +17.34%, 7/8 positive, versus the old flat-proxy mean +17.96%. All eight entry/exit events were 95-bps protocol + 30-bps creator. This correction does not change the independent holdout failure (0/323 passes on Dec22).

Dec22 raw transaction subset: 412 matched external-trade transactions; 398 single-user transactions had median network fee 0.000065 SOL; 14 multi-user transactions had median 0.000915 SOL, and in all 14 the fee payer was one of the external buyers. Network fee is transaction-level and must be assigned to the actual fee payer, not charged to every participant. Platform fees for Pump web/mobile are separate and cannot be inferred from these on-chain records.

**Decision:** use per-event protocol + creator fee fields and raw fee-payer network costs in future replay; keep all strategy modules unapproved. Full report and reproducible script: `research/FIRST_10S_ONCHAIN_FEE_RECONCILIATION_2026-12-22.md` and `analysis/fee-reconciliation-first-10s.py`.


## Fixed-$1 bonding-curve quote replay — 2026-12-22

The first fixed-dollar replay now uses Pump's documented buyExactSolIn quote, exact constant-product sell quotes, per-event protocol/creator fees, and a 65,000-lamport-per-transaction network-fee scenario. Reserve deltas matched all 7,065 Dec21 and 1,436 Dec22 first-10s events. Exact buyExactSolIn arithmetic matched 441/441 Dec21 and 158/158 Dec22 raw-matched events; sell quote arithmetic matched 2,637/2,637 Dec21 and 495/495 Dec22 sells.

| Module | Dec21 next-state mean / +100ms | Dec22 next-state mean / +100ms | Status |
|---|---:|---:|---|
| First atomic multi-wallet buy batch, one signal per mint | +13.38% / -2.94% | +8.84% / -7.62% | Latency-sensitive; reject as entry |
| Every external buy (diagnostic baseline) | -3.21% / -4.32% | -3.93% / -5.22% | Negative baseline; not a strategy |

Atomic batch Dec22 next-state median was -2.20% and only 38.5% positive despite the +8.84% mean. At +100ms, no Dec22 atomic replay trade was positive. Network-fee stress at 915,000 lamports per transaction further weakens the next-state case.

**Decision:** no promotion. Atomic batch detection remains wallet-intelligence / market-state context only. The previous spot-mark association is not a practical entry edge once the curve quote and even modest delay are modeled. Do not retune against these two sessions. Full report and script: research/FIRST_10S_FIXED_DOLLAR_CURVE_REPLAY_2026-12-22.md and analysis/fixed-dollar-curve-replay.py.


The configured +100ms threshold did not mean a fill at +100ms: the median observed signal-to-entry receipt gap was 392ms on Dec21 and 655ms on Dec22 (p90 1,195ms / 993ms). The next-state median receipt gap was 2ms / 11ms, but these are confirmed-notification observations, not guaranteed execution latency. This reinforces the decision not to promote the atomic signal.


### Frozen Strict Early Impulse v0.3 — fixed-$1 curve replay

The unchanged first-500ms v0.3 screen produced 8 Dec21 entry-eligible launches and 0 Dec22 holdout passes. The hypothetical $1 curve replay entered at the first unambiguous state after the first external buy at/after 500ms:
- Dec21 next state: n=8, mean +15.31%, median +16.11%, 75.0% positive.
- +100ms: n=8, mean +18.21%, median +15.73%, 87.5% positive.
- +250ms: n=8, mean +1.82%, median +12.82%, 62.5% positive; worst trade about -58%.
- +500ms: n=8, mean -12.14%, median +3.59%, 50.0% positive; worst trade about -64%.

The extreme delayed losses are stop overshoots: the replay can only quote a sell at the next observed reserve state after the stop threshold is crossed, not at the theoretical -5% level. The result is still a tiny in-sample set with 0/323 independent-session passes. **Status unchanged: unapproved, not a validated strategy.** Full execution model: research/FIRST_10S_FIXED_DOLLAR_CURVE_REPLAY_2026-12-22.md; the replay script now includes the frozen v0.3 screen.


## Frozen holdout infrastructure — 2026-12-22

The independent next-session validation path is now prepared, but **not run**:
- Collection workflow: .github/workflows/collect-frozen-holdout.yml — manual only, 15-minute default, 25,000 delivered-event hard cap, 10–30 minute and 10,000–30,000 event limits, confirmed Pump.fun Parsed Streams, Mayhem/unknown-mode exclusion, no automatic RPC recovery.
- Replay workflow: .github/workflows/replay-frozen-holdout.yml — downloads the baseline replay artifact and new holdout artifact, reconstructs first-10s windows, then runs the frozen $1 curve replay without Helius calls.
- Protocol: research/FROZEN_FIRST_10S_HOLDOUT_PROTOCOL_2026-12-22.md.

The collection was deliberately not triggered. Existing modules and thresholds remain frozen; no new strategy is promoted. The replay script's Strict Early Impulse volume calculation was corrected to use SOL amounts carried by the normalized event rows.


## Final failure classification — 2026-12-22

The fixed-$1 bonding-curve replay and independent-session checks do not support an approved strategy. The previous in-sample Strict Early Impulse result is not a validated edge: its frozen screen passed 0/323 normal-mode launches in the independent Dec 22 session. Atomic multi-wallet batch copying is negative at +100ms in both sessions. Broad external-buy entries are negative in both sessions. The tested breakout, second-wave, wallet-history, pullback/reclaim and large-sell-recovery approaches did not establish repeatable positive net expectancy.

**Current status: zero validated profitable strategies.** Failed modules remain archived as findings and must not be silently retuned or recombined. A future candidate must begin with a distinct, pre-entry information source and be evaluated using frozen definitions, independent sessions, fixed-$1 curve quotes, realistic execution costs and adverse-tail reporting.


## Repeated synchronized wallet cohort fingerprint — 2026-12-22

A three-wallet cohort was reconstructed on nine completed launches. All three successful buys were in the same slot and within 10ms (median receipt span 2ms); the cohort had no observed sells in the first 10 seconds. Four of five SOL-quoted launches had an aggregate first-buy size of approximately 4.88888889 SOL, suggesting a repeated sizing template. The cohort usually arrived after an earlier synchronized buyer group.

The first strictly later reserve-price mark through the end of the 10-second window was lower on all nine launches (mean -19.68%, median -14.88%). This is an in-sample spot-mark observation, not an executable fade result. The exact wallets had zero appearances in the retained Dec22 normal-mode TradeEvent sample. **Classification: diagnostic wallet fingerprint only; no entry, copy or fade rule approved.**

Full report: research/REPEATED_WALLET_COHORT_FINGERPRINT_AUDIT_FIRST_10S_2026-12-22.md.
