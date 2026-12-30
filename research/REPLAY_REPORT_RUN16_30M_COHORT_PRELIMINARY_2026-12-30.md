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
