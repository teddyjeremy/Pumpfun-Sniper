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
