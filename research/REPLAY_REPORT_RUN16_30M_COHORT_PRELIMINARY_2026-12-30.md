# 30-Minute Cohort Replay — Preliminary V0.2 Results

Date: 2026-12-30
Repository: `teddyjeremy/Pumpfun-Sniper`
Collection run: [Run #16](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52637027253)
Artifact: `pumpfun-raw-52637027253-1` (332,800,363 bytes; expires 2027-01-29)
Collector session: `2026-12-29T23-29-15-713Z`

## Executive result

The collector succeeded and the artifact was downloaded and inspected. The first replay pass finds signals in all three families. It does **not** yet establish executable paper-trading profitability: the event tape does not contain position-bound buy/sell quotes or exact fill evidence, and this pass uses reserve-implied price-path marks plus an illustrative 3.2% round-trip cost haircut.

| Metric | Result |
|---|---:|
| Launches detected | 3,256 |
| Mayhem launches excluded | 1,605 |
| Normal-mode launches | 1,651 |
| Launches evaluated by existing 2-second detail filter | 1,510 |
| Existing detail filter passed | 127 |
| Existing detail filter rejected | 1,383 |
| Compact TradeEvents retained | 143,679 |
| Unique signatures represented in TradeEvents | 140,407 |
| Full raw transactions retained | 39,134 |
| Stream notifications | 355,495 |
| WebSocket connections / reconnects | 12 / 11 |
| Stop reason | `duration_complete_with_capture_tail` |

The existing first-2-second detailed-payload filter is a **storage-selection filter**, not the V0.2 strategy entry filter. Do not interpret the 127 passes as the number of strategy trades.

## Data coverage findings

- All 143,679 compact TradeEvent rows have a local receipt timestamp, slot, instruction indexes, transaction fee and fee payer.
- Block time is absent for all rows; transaction index is absent for all rows. Event ordering is therefore not fully exact for same-slot events.
- There are 143,679 rows but 140,407 unique signatures, because one transaction can contain multiple TradeEvents.
- Only 37,085 TradeEvent signatures join to retained full transaction payloads (26.41%). The other 103,322 signatures do not have full payloads in this artifact.
- 974 normal-mode eligible launches had at least one compact TradeEvent associated with them; 834 mints had at least one SOL-quoted event usable for reserve-implied price analysis.
- 46,650 SOL-quoted TradeEvents were found across 437 mints. Other quote mints exist and were not mixed into the SOL-price replay.
- The final capture tail reached a latest event elapsed time of approximately 29m59s. Individual quiet coins naturally have fewer observations; event silence is not proof of missing capture, but stream gaps must still be checked before treating a tape as complete.

## Preliminary family replay

The first deterministic signal scan applied the Section 16 family thresholds to SOL-quoted, normal-mode TradeEvents, restricted candidate entry age to the first 300 seconds, and deduplicated repeated same-family triggers within 10 seconds.

For a rough outcome comparison, each signal was marked at its reserve-implied curve price and followed for up to 180 seconds. An illustrative 3.2% round-trip haircut was subtracted. This is a **price-path counterfactual**, not an executable fill replay. It does not apply the full USD market-cap gate, verified G0–G3 security/quote gates, quote impact, portfolio arbitration, or exact transaction-level ordering. Results must not be called realized or executable PnL.

| Family | Signals with follow-up | Distinct mints | Positive after illustrative cost | Win rate | Mean estimated net return | Median |
|---|---:|---:|---:|---:|---:|---:|
| A — continuation | 225 | 72 | 67 | 29.8% | -4.76% | -9.77% |
| B — absorption | 584 | 132 | 174 | 29.8% | -0.56% | -9.67% |
| C — pullback/reclaim | 90 | 40 | 46 | 51.1% | +3.35% | +2.31% |

### Exit trigger counts in this preliminary path pass

| Family | Structural stop | Trailing giveback | Max hold |
|---|---:|---:|---:|
| A | 155 | 62 | 8 |
| B | 368 | 147 | 69 |
| C | 43 | 40 | 7 |

The family counts are independent comparisons; a mint can appear in more than one family. They are not a combined portfolio run and do not respect the three-position cap.

## What the replay says so far

1. **A is currently the weakest family.** Its candidate continuation signals frequently failed to hold the entry move. Do not deploy A unchanged into the next paper cohort without inspecting its losing tapes.
2. **B generates the most activity but is not yet showing a strong edge.** Its mean is slightly negative after the illustrative cost haircut and its median is deeply negative. The absorption trigger may be firing too often on temporary sell bursts.
3. **C is the only promising family in this first pass.** Its mean and median are positive after the same illustrative haircut, but the sample is only 90 signals across 40 mints. It is not enough to declare an edge, and the mark-price method may overstate what a real curve exit could achieve.
4. The current data cannot validate the full wallet-network, transaction signer/fee-payer, USD market-cap or exact execution gates for every mint. Those must remain UNKNOWN where evidence is absent, not silently passed.

## Required next replay pass

Do not edit the frozen V0.2 rules yet. The next pass must:

1. Reconstruct canonical event order using reserve continuity and instruction indexes; isolate ambiguous same-slot sequences.
2. Calculate entry and exit amounts from the Pump.fun bonding-curve state and actual trade size, not only the reserve spot-price ratio.
3. Apply the full fee schedule and conservative quote impact to both entry and exit.
4. Apply G0–G3 and creator/wallet gates as-of each signal; record every blocked signal with its exact reason.
5. Apply the three-position portfolio cap globally using launch receipt timestamps, and preserve capacity-blocked signals in the missed-opportunity ledger.
6. Produce one row per paper trade and one row per rejected/blocked signal, with exact entry/exit evidence and unresolved states.
7. Audit every A/B/C loss and every missed winner before proposing V0.3.

## Proposed experiment after the complete replay

Keep V0.2 immutable. If the executable replay confirms the same ordering, create a V0.3 *comparison branch* that:
- runs C-only as the lead candidate;
- retains B as a separate challenger, but tests a stricter post-absorption persistence condition;
- keeps A as a diagnostic baseline rather than deleting it.

Do not change the numeric thresholds based on this preliminary pass alone. The next version must be compared on the same tapes and report both missed winners and avoided losses.

## Evidence boundary

This report is based on the downloaded GitHub Actions artifact and a first-pass local analysis of its JSONL data. The preliminary signal/outcome scan is not the final validated paper-trading engine. The next pass must use executable curve calculations and complete evidence gates before calling any outcome a paper trade.


---

# Run 16 — Deeper Loss Forensics and Improvement Hypotheses

## A. Cohort-level behaviour: concentration is the dominant warning

The SOL-quoted subset for the 974 eligible normal-mode launches contains 46,650 TradeEvent rows across 437 mints and 44,854 unique signatures. The first 10 seconds alone contain 9,590 rows across 432 mints; the first 30 seconds contain 17,170 rows across 435 mints.

Wallet quote-volume concentration is extreme:

| Observation window | Median top-three buyer share | Mints with top-three share >=80% |
|---|---:|---:|
| First 10 seconds | 98.3% | 70.8% |
| First 30 seconds | 97.5% | 69.7% |
| First 60 seconds | 96.8% | 67.4% |
| First 120 seconds | 96.5% | 66.7% |
| First 300 seconds | 96.1% | 65.7% |

Across the first five minutes, median largest-buyer share is 80.6%. Median buy/sell quote-volume ratio is approximately 1.00. This means buyer count can look healthy while the actual quote volume is dominated by a few wallets and aggregate buying is barely ahead of selling. These are observed concentration statistics, not proof of coordinated or malicious wallets.

## B. Creator distribution is frequent and identity must be immutable

The original launch creator is available as `creator_arg` in the launch records. Comparing each trader wallet with that identity:

- The mutable TradeEvent creator field differs from the original launch creator on 17,761/46,650 SOL-quoted rows (38.1%).
- During the first five minutes, original launch creators made 1,133 sell events across 350 mints, totalling approximately 2,015.12 SOL of quote volume.
- Across the observed 30-minute SOL-quoted tape, 375 mints had at least one original-creator sell; 328 reached at least 0.25 SOL cumulative creator sells and 314 reached at least 0.50 SOL.

Do not use the TradeEvent creator field as canonical launch creator. Preserve original launch creator, current event creator, fee recipient, transaction signer and fee payer as separate identities. The counts are based only on captured SOL-quoted events and do not identify every creator-linked wallet.

## C. Why each family is losing

### Family A — continuation

The preliminary replay has 225 signals across 72 mints, 67 positive outcomes (29.8%), mean -4.76%, median -9.77%. Exit classifications: 155 structural stops (68.9%), 62 trailing givebacks (27.6%), 8 max-hold exits (3.6%).

Most likely failure modes to test:
1. The strategy buys after a short burst has already moved the curve, so remaining upside is small relative to reversal risk.
2. A small number of buyers can create a strong 10-second buy/sell ratio without broad, fresh demand.
3. Demand may be exhausting: buy volume continues but each SOL of buying produces less price progress.
4. Creator or early-holder distribution can hit after the continuation signal.
5. Structural-stop frequency suggests the entry location or signal invalidation may be wrong; it does not by itself prove the stop is too tight.

**A2 challenger (keep A baseline unchanged):** require >=4 distinct non-creator buyers in the latest 5 seconds, >=2 in each 2.5-second half, and >=2 buyers in the confirmation window who were not among the largest-volume buyers in the preceding 10 seconds. Require top-one share <=50% and top-three share <=80% in the signal window. Require positive curve-price response in both consecutive 5-second halves. Add a chase cap: reject if the exact-size entry quote is >5% above the 10-second median curve price. Measure losses avoided and profitable A signals filtered out separately.

### Family B — absorption

The preliminary replay has 584 evaluated signals across 132 mints, 174 positive outcomes (29.8%), mean -0.56%, median -9.67%. Exit classifications: 368 structural stops (63.0%), 147 trailing givebacks (25.2%), 69 max-hold exits (11.8%).

Likely failure modes:
1. The current sell event trigger may detect routine two-sided flow, not a meaningful completed sell wave.
2. Two returning buyers can be the same wallets that were already active; that is weaker evidence than fresh buyers.
3. A short non-negative price response can be a temporary bounce while sellers continue to arrive.
4. The detector needs to prove that lower lows stopped and that buy volume absorbed the sell pressure.

**B2 challenger:** require sell/buy quote volume >=1.5 over 5 seconds or >=3 distinct sellers each selling >=0.05 SOL. Confirm over 3–10 seconds. Require >=3 distinct non-creator buyers, including >=2 not present in the sell-event window; latest 5-second buy quote volume >=1.25x sell quote volume; no new curve-price low for 3 completed 1-second intervals; top-three buyer share <=80%; and no original-creator cumulative sell >=0.25 SOL during the event/confirmation window. Keep baseline B alongside B2.

### Family C — pullback/reclaim

The preliminary replay has 90 signals across 40 mints, 46 positive outcomes (51.1%), mean +3.35%, median +2.31%. Exit classifications: 43 structural stops (47.8%), 40 trailing givebacks (44.4%), 7 max-hold exits (7.8%).

The better result is consistent with improved entry location, but 43 structural stops remain a substantial failure count. C needs segmentation, not immediate promotion.

**C2 challenger:** segment outcomes by pullback depth (8–20%, 20–35%, 35–45%) and duration (3–10s, 10–25s, 25–45s). Require >=2 reclaim buyers not present during the impulse and top-three reclaim buyer share <=80%. Compare 1-second versus 2-second reclaim confirmation. Record entry distance from pivot and net liquidation values at +5/+10/+20/+30 seconds. Do not alter stop rules until MAE/MFE reveals whether losses come from bad entries or exit timing.

## D. Costs and why the 3.2% haircut is only provisional

On the 46,650 SOL-quoted rows, the recorded common fee schedule is 95 protocol bps + 30 creator bps = 125 bps on 46,005 rows. Another 643 rows show 225 bps and two show 95 bps. Where 125 bps applies on both buy and sell, the fee component alone is about 2.5% round trip before network/priority costs and price impact. A fixed 3.2% haircut is therefore not a substitute for per-trade fee reconstruction. It may understate or overstate costs on individual trades.

The replay must use the fee schedule recorded at each side, calculate exact-size curve output for the $1-equivalent input, include the exit-side fee, and convert transaction/network costs using timestamped SOL/USD. If exact quote or cost evidence is absent, classify the result as an indicative reserve-path outcome or unresolved—not an executable fill.

## E. Data-ordering limitations

- `elapsed_ms` is local confirmed-notification receipt time, not chain execution time.
- `block_time`, `transaction_index` and compute-unit consumption are absent in the parsed metadata.
- 275 signatures contain multiple TradeEvent rows (2,071 rows in total across those signatures).
- 2,182 mint/receipt-timestamp groups contain more than one distinct signature. Sorting different signatures lexically is not a valid causal chain order; these groups must be marked ambiguous for precise fills.
- Full raw transactions are retained for 39,134 transactions, while the SOL-quoted set represents 44,854 unique signatures. Signer/fee-payer reconstruction is incomplete for the whole tape.
- Timestamped USD market cap and SOL/USD are not established by this artifact. The $5k–$10k USD market-cap gate cannot be claimed as passed from these rows alone.

## F. Next comparison

Do not overwrite the frozen v0.1 baseline. Run A vs A2, B vs B2 and C vs C2 on identical tapes, then combined portfolio arbitration. For every signal report:
- top-one/top-three buyer concentration and fresh-buyer count;
- original creator sells and identity evidence;
- price response per unit of buy quote volume;
- exact signal-to-entry delay and chase distance;
- entry/exit quote, fee, impact and network-cost breakdown where evidenced;
- MAE/MFE and time to each;
- structural-stop and trailing giveback amounts;
- profitable signals filtered out and valid missed opportunities.

The leading hypothesis is not “make all thresholds stricter.” It is: **replace raw buyer-count/flow checks with fresh independent demand, concentration, creator-distribution and price-response checks; preserve C as the leading candidate until its tail risk is understood.**


---

# Deep forensic pass 2 — cohort semantics, route coverage, event batching and A-family sensitivity

## 1. Important collector-semantics clarification

The launch field `eligible_for_session_cohort` means **the launch notification arrived before the 30-minute discovery deadline**. It does not mean the mint passed the initial 2-second detailed-payload filter.

The 3,256 launch rows split as follows:

| Launch group | Count |
|---|---:|
| Normal-mode launches inside discovery window | 974 |
| Mayhem launches inside discovery window | 768 |
| Normal-mode launches observed in completion tail | 677 |
| Mayhem launches observed in completion tail | 837 |

There are 1,510 launch-filter decision records: 974 for the actual normal-mode discovery cohort and 536 for normal-mode launches observed in the tail. In the actual 974-mint cohort, only 75 passed the 2-second detailed-payload filter and 899 failed it. The 127 collector-level passes in the session status therefore include 52 tail launches as well as those 75 cohort launches.

This does **not** mean only 75 coins have compact trade data. The collector writes compact TradeEvents for all known normal-mode mints in their configured capture window, independently of the detailed-payload decision. Do not use the 2-second storage filter as a strategy universe filter.

The 677 normal-mode tail launches were detected after the discovery deadline and do not have the same guaranteed 30-minute per-mint observation horizon. Keep them out of the main 30-minute cohort comparison; they can be used as a separate partial-tail cohort.

## 2. Route coverage: the direct-SOL replay is only one part of the cohort

Of the 974 normal-mode discovery-cohort mints:

| Coverage | Mints | TradeEvent rows |
|---|---:|---:|
| At least one compact TradeEvent | 834 | — |
| Direct native-SOL quote sentinel (`11111111111111111111111111111111`) | 437 | 46,650 |
| Non-SOL quote mint only | 397 | 39,724 |
| No compact TradeEvent | 140 | 0 |

The 39,724 non-SOL rows use 71 distinct quote mints. Their instruction mix is 19,782 `multi_hop_swap`, 10,819 `buy_exact_quote_in`, 8,680 `sell` and 443 `buy`.

The previous family path replay deliberately used the 437 direct-SOL mints because their quote amounts and virtual SOL reserves can be interpreted in SOL. The other 397 mints are not proven inactive or bad. They are a separate route/quote cohort. Their quote-token amounts cannot be compared directly with SOL without reconstructing the route and the quote token's SOL value at the same time. They must not be silently discarded from the research ledger, but they must not be mixed into the direct-SOL strategy results either.

This is a substantial coverage gap: the present direct-SOL family results describe 437 of 974 discovery-cohort mints, not the whole cohort.

## 3. Event density and observation clock

For the 437 direct-SOL mints, the correct collector-relative time field is `elapsed_ms`: it is milliseconds since that mint's launch notification, based on local confirmed-notification receipt. The decoded TradeEvent `timestamp` is second-resolution and should not replace the collector-relative clock when reconstructing the configured launch window.

| Horizon after launch | Mints with >=1 SOL event | Median events per mint | Mints with >=10 events |
|---|---:|---:|---:|
| 10 sec | 432 | 10 | 225 |
| 30 sec | 435 | 14 | 248 |
| 60 sec | 436 | 16 | 257 |
| 120 sec | 436 | 16 | 263 |
| 300 sec | 437 | 17 | 272 |
| 1,800 sec | 437 | 18 | 278 |

The median direct-SOL mint has only 18 compact events over the entire 30-minute capture. The signal engine must therefore distinguish a genuinely quiet market from a missing/ambiguous observation, and should not interpolate unobserved price or flow between events as if it were a continuous feed.

## 4. Wallet concentration is extreme from the first seconds

Recomputed from the direct-SOL subset using `elapsed_ms`, wallet identity `user`, and quote volume:

| Horizon | Median top-one buyer share | Median top-three buyer share | Mints with top-three share >=80% |
|---|---:|---:|---:|
| 10 sec | 87.7% | 98.3% | 70.8% |
| 30 sec | 83.2% | 97.5% | 69.7% |
| 60 sec | 82.1% | 96.8% | 67.4% |
| 120 sec | 81.5% | 96.5% | 66.7% |
| 300 sec | 80.6% | 96.1% | 65.7% |

Median distinct buyer count is 6 in the first 10 seconds and 8 over the first five minutes. The combination of multiple wallets and extreme quote-volume concentration shows why buyer count alone is not a reliable demand-strength metric.

## 5. Original creator selling starts early

Using the original launch `creator_arg` and direct-SOL sell events:

| Horizon | Mints with creator sells | Creator sell events | Total creator sell volume |
|---|---:|---:|---:|
| 10 sec | 225 | 514 | 1,062.99 SOL |
| 30 sec | 263 | 701 | 1,357.39 SOL |
| 60 sec | 298 | 809 | 1,580.40 SOL |
| 120 sec | 324 | 983 | 1,815.68 SOL |
| 300 sec | 350 | 1,133 | 2,015.12 SOL |
| 1,800 sec | 375 | 1,171 | 2,064.63 SOL |

In the first five minutes, 314 mints had at least 0.25 SOL of cumulative original-creator sells and 304 had at least 0.50 SOL. The original creator is not the only possible insider wallet, but creator sell activity is far too common to treat it as a rare edge case.

## 6. Atomic multi-TradeEvent transactions: wallet breadth and seller counts need a second dimension

The 46,650 direct-SOL rows represent 44,854 unique signatures. There are 44,858 mint/signature groups because a single transaction can touch more than one mint.

- 271 mint/signature groups contain multiple TradeEvent rows.
- Those groups contain 2,063 TradeEvent rows and affect 59 mints.
- 116 groups contain 12 events, 46 contain 6 events, 39 contain 4 events, 31 contain 2 events and 14 contain 3 events.
- The 116 twelve-event groups are all sell batches; the 46 six-event groups are also sell batches. Many of the multi-event groups have a different `user` on each instruction, all inside the same transaction signature.

One observed signature contains 12 separate sell instructions for the same mint, 12 distinct user wallets and 12 different top-level instruction indexes in one transaction. These are real wallet-level sells, but they are not 12 independent transaction arrivals. Counting only wallets can make a single atomic batch look like a broad, sequential seller wave; counting only signatures would hide the number of wallets distributing.

**Required event model:** retain both `distinct_wallet_count` and `distinct_signature_count` for every buy/sell window. Add `atomic_batch_wallet_count`, `max_wallets_in_one_signature`, and `batch_quote_volume_share`. A/B/C signals must record whether their breadth threshold is satisfied by multiple independent signatures or mostly by one atomic transaction. Do not discard the actual wallet identities or volume.

This is particularly important for Family B: a 12-wallet sell batch may be meaningful coordinated distribution, but it is not the same event structure as 12 independent sellers arriving over five seconds.

## 7. A-family sensitivity check: more buyers did not mean better continuation

A separate diagnostic scan of the same direct-SOL cohort, using the frozen A thresholds and collector-relative `elapsed_ms`, produced 252 de-duplicated A candidates; 251 had a later observed price path. This is a sensitivity check, not a replacement official replay: the window boundary and event ordering implementation differ from the earlier preliminary scan.

Using the same reserve-implied price path and illustrative 3.2% round-trip haircut, this diagnostic had mean -4.58%, median -9.77%, with 170 structural-stop classifications, 72 trailing-giveback classifications and 9 max-hold classifications. This broadly corroborates that A is weak, but exact signal counts should be reconciled in the production replay rather than mixed.

The most useful segmentation result was buyer count:

| Distinct buyers in A's 10-second signal window | Signals | Mean net path return | Median | Positive |
|---|---:|---:|---:|---:|
| 4 | 9 | -7.54% | -10.13% | 1 |
| 5–6 | 27 | +1.77% | +2.45% | 15 |
| 7+ | 213 | -5.37% | -9.95% | 59 |

The 5–6 group is small and overlapping, so this is not a deployable threshold. But it directly warns against the simplistic A2 proposal to keep increasing the buyer minimum. In this cohort, the 7+ buyer group was materially worse than the 5–6 group. A plausible explanation is that a larger number of buyers often occurs later in a crowded/extended burst, but this must be tested against entry age, impulse size, batch structure, wallet concentration and time-to-reversal.

Top-three share was also not monotonically related to A outcome in this small diagnostic: the lowest-concentration bucket was still negative, and the most concentrated bucket was less negative than the 60–80% bucket. Therefore, the previously proposed hard top-three <=80% A2 rule is **not accepted as an improvement**. It remains a candidate to test only alongside the number of profitable signals it removes.

The diagnostic's path behaviour is more revealing:
- Median maximum favourable excursion was about +7.15% gross.
- Median maximum adverse excursion was about -6.57% gross.
- 170/251 paths reached the -6% structural-stop threshold.
- The median observed exit-trigger time was about 7.1 seconds after signal.

This indicates that A's common failure is rapid post-entry reversal before enough favourable movement develops to pay costs and activate the trailing logic. The next A experiment should test *entry timing and price extension* as well as wallet breadth. It should not just demand more buyers.

## 8. What this changes in the research plan — no threshold promotion yet

The next replay must fix these measurement issues before A2/B2/C2 are judged:

1. Use `elapsed_ms` as the launch-relative observation clock and preserve slot/instruction indexes.
2. Aggregate multiple TradeEvents in one signature as one atomic transaction for arrival/breadth timing, while retaining all per-wallet volume and identities.
3. Add wallet breadth and signature breadth as separate features.
4. Keep the 397 non-SOL quote mints in a separate route cohort and explicitly report them as unresolved for SOL-valued strategy testing until quote-token conversion is reconstructed.
5. Split the 974 launch cohort from the 677 completion-tail launches; never mix partial-tail observations into 30-minute performance.
6. Reconcile the A signal-count difference (225 in the first scan versus 252 in this independent sensitivity scan) by freezing exact window inclusivity, event ordering, signal deduplication and exit semantics in one tested implementation.
7. For A, test whether lower buyer counts, lower entry extension, or lower price acceleration exhaustion predict better outcomes. Do not promote a more restrictive buyer-count or top-three threshold based on the aggregate cohort statistics alone.

**Current decision:** no strategy threshold is changed by this forensic pass. The evidence is strong enough to change the replay's feature model and data-quality handling first. Only then should challenger thresholds be evaluated against the frozen baseline.


## Portfolio objective clarification — selective high-magnitude opportunities

The research objective is not to trade every launch or maximize trade count. The intended hypothesis is to identify a small shortlist (initially around five candidates per 30-minute research window, not a quota) where the coin has a plausible, executable opportunity for a roughly +50% move from entry. The strategy must remain free to select fewer than five or zero when evidence is poor.

A +50% coin-price move is not the same as +50% portfolio growth. Portfolio return depends on allocation, compounding, overlap, losses, fees and whether the move is executable at the intended size. For example, five non-overlapping trades each using 20% of the starting portfolio and each returning +50% on the deployed amount would contribute approximately +50% before costs only if all five win, all capital is redeployed as assumed, and there are no losses. This is an arithmetic illustration, not a forecast. Five full-portfolio sequential +50% wins would compound very differently and should not be used as the target assumption.

Accordingly, evaluate two distinct outcomes:
1. **Opportunity capture:** did the selected coin offer a >=+50% executable net move from a realistic entry quote before invalidation, and for how long / at what liquidity?
2. **Portfolio result:** what did the actual selection and position-sizing policy produce after fees, losses, overlapping positions, max-three concurrency and capital allocation?

Do not rank candidates by raw chart MFE alone. A +50% reserve-price spike that cannot be bought and sold at the paper notional is not a qualifying opportunity.

The selection universe should be narrowed in stages rather than deep-collecting all launches:
- Keep lightweight discovery/compact event monitoring broad enough to avoid selection bias.
- Deeply investigate only a small number of candidates selected by predeclared evidence criteria, plus a small control sample of rejected candidates.
- Keep direct-SOL and non-SOL quote routes separate until their quote values and exact execution paths are reconstructed.
- Select on information available at decision time only. Do not select a coin because its later 30-minute outcome is already known.
- Report how many candidates were screened, shortlisted, rejected, and later proved to contain a valid >=50% executable move. This measures whether the shortlist is finding the right coins without pretending every launch is tradable.

The first shortlist experiment should compare C-led pullback/reclaim candidates, B candidates with verified post-sell absorption, and a small A diagnostic group. The existing Run #16 preliminary family results are not evidence that five such >=50% opportunities exist per 30 minutes; they only show C had the best preliminary average among the three families. The next replay must measure the >=50% tail explicitly, including how many signals reached +20%, +30%, +40% and +50% net executable return, time-to-target, maximum adverse excursion before target, and whether the exit path remained sellable.


## Fast 50% opportunity replay — first shortlist scan

A fast reserve-path scan was run directly against Run #16 trade_events.jsonl, restricted to the 974 normal-mode launches inside the discovery cohort and the 437 mints with direct native-SOL quote events. It used elapsed_ms as the collector-relative clock and reserve-implied price virtual_quote_reserves / virtual_token_reserves. Candidate entry observations were restricted to launch age 5–300 seconds; the scan then looked forward within the observed capture for the first +50% price-path touch.

Results:
- 437 direct-SOL mints were in the replay universe.
- 68 had at least one first-entry-after-5s path that subsequently touched +50% within the remaining observed tape.
- 36 reached +50% within 30 seconds of that candidate observation.
- 28 reached +50% within 30 seconds while the observed price path did not first draw down more than 10% before the target.
- These 28 are chart-path shortlist candidates only, not strategy trades or proven executable opportunities. The replay does not establish that any A/B/C entry rule would have triggered at the selected timestamp, and it does not model exact-size curve quotes, fee/impact, sellability, latency, or same-slot transaction ordering. Very fast price jumps may reflect event batching or unresolved ordering.

### Five fast candidates for immediate signal-level review

| Mint | Candidate observation age | +50% touch age | Time to +50% | Maximum observed drawdown before touch | Observations |
|---|---:|---:|---:|---:|---:|
| 6AJQmhZ5wkTfGCGGbpiPmchLw1JJaTN1jJTWhkojpump | 5.48s | 6.66s | 1.18s | 0.0% | 71 |
| 2LVn32Da3kyP75ogfjw8Mn6wZFiXV9Ye7wZ7vsATpump | 5.07s | 6.47s | 1.40s | -0.8% | 675 |
| 4oNgtuVerEcBqqKFcySBCSBTTWhffgKZHCURGkgmpump | 5.24s | 6.66s | 1.43s | 0.0% | 85 |
| 6sS9YvcLhWDRSHjHq96L3q9RaYTWUkU9ZPq5PoBapump | 26.61s | 29.16s | 2.55s | 0.0% | 248 |
| 3vqEZhWEHyRUNMcHqCDSignmemHBgLSZgPC7VgVxpump | 5.18s | 8.43s | 3.25s | -3.1% | 638 |

The scan's entry observation is simply the first eligible observed event for that mint that later had a +50% path touch; it is not a causal signal. The table is a lead list to test whether unified setup logic could have recognized the move without hindsight.

### Immediate interpretation

The data supports narrowing the research to a shortlist. It does not support entering all five automatically, nor does it yet prove a 50% portfolio return. The next combined replay should:
1. Run one unified candidate engine with A/B/C retained as setup tags, not three independent strategies.
2. Require all hard safety/data/execution gates first.
3. Rank passing candidates by a unified evidence score and take only the best available candidates, with a maximum shortlist of five per 30-minute cohort and maximum three concurrent paper positions.
4. Log all 50% path candidates that were rejected, including the exact rule that rejected them, so we can see whether the combined strategy misses winners.
5. Keep the +50% target as a measured opportunity label; calculate net portfolio PnL separately from executable quotes and actual exit rules.


### Five-candidate pre-entry flow check

At each candidate observation, the preceding 10-second direct-SOL tape was inspected using wallet identity and original launch creator:

| Mint (short) | Buy SOL | Sell SOL | Buyers | Top buyer share | Creator sell SOL | Price response over observed window |
|---|---:|---:|---:|---:|---:|---:|
| 6AJQmh… | 6.039 | 0.457 | 4 | 95.6% | 0.205 | -1.1% |
| 2LVn32… | 46.431 | 23.675 | 71 | 6.2% | 0.000 | +199.3% |
| 4oNgtu… | 5.077 | 0.176 | 2 | 99.8% | 0.176 | -0.9% |
| 6sS9Yv… | 0.948 | 16.114 | 5 | 52.1% | 15.926 | -53.0% |
| 3vqEZ… | 28.332 | 5.554 | 37 | 31.0% | 2.905 | +190.1% |

This check is exactly why we must not promote raw +50% path hits into entries:
- 6AJQmh… and 4oNgtu… have extreme buyer concentration and creator selling.
- 6sS9Yv… has overwhelming creator distribution and severe negative price response.
- 3vqEZ… has strong apparent buying but also 2.905 SOL of original-creator sells in the preceding window.
- 2LVn32… has broad buying and no observed creator sells, but the price had already moved about +199% over the observed preceding window. It is a likely chase/late-entry case and must pass the exact quote/chase and structure tests before any entry.

Therefore, the five are **diagnostic leads, not five recommended trades**. This is a first direct example of the combined strategy doing useful work: the candidate path scan finds large moves, while the shared flow/creator/extension gates reject or defer most of them. The next full combined replay must test whether it can identify earlier, less-extended entries on these same mints and whether it finds other valid candidates.
