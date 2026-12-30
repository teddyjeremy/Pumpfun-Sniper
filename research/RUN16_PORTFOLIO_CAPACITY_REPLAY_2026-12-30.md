# Run16 strict-pressure chronological portfolio-capacity replay — 2026-12-30

Status: completed local replay of the archived Run16 dataset. Research only; not executable-fill validation or out-of-sample validation.

## Input and frozen rule

Source artifact: `18227716841`, with 95,880 decision rows and 95,880 reserve-chain states. Each mint is restricted to its earliest observed linear reserve component.

Frozen entry: at chain position 1, normalized external net SOL flow divided by pre-entry virtual SOL reserve must be strictly greater than 10%. Entry must be no more than 300 estimated seconds after the first state in that component. Age uses a 0.4-second-per-slot approximation.

Frozen exit: first later exact five-event window with external net SOL flow <=0 and at least two external sells. If no qualifying exit exists, the position remains open through the end of the replay and consumes a concurrency slot.

## Chronological portfolio results

| Portfolio constraint | Accepted | Resolved | W | L | W/L | Mean net | Median net | >=50% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Signal-only, no capacity cap | 47 | 45 | 34 | 11 | 3.09:1 | +53.70% | +33.17% | 18 |
| Max 3 concurrent, no entry-rate cap | 44 | 42 | 31 | 11 | **2.82:1** | +50.73% | +36.57% | 17 |
| Max 3 concurrent, max 10 entries / 30m | 33 | 31 | 22 | 9 | 2.44:1 | +48.85% | +24.61% | 12 |
| Max 3 concurrent, max 5 entries / 30m | 18 | 17 | 9 | 8 | 1.13:1 | +42.72% | +0.10% | 7 |

The 3-concurrent scenario reached a peak of three open positions. Three candidates were skipped because unresolved positions were still occupying capacity. The 5-per-30m cap was a sensitivity scenario, not a user-established production constraint; it materially reduced the win/loss ratio and should not be adopted from this test.

## Interpretation

The signal-only 3.09:1 count ratio is not the portfolio result. Under the explicit three-position concurrency limit, it falls to 2.82:1. Therefore the strict-pressure rule does not yet meet the 3:1 target after even this basic capacity constraint. It remains the strongest entry candidate found in this Run16 family comparison, but it is not a validated production strategy.

The 5-per-30m restriction is especially damaging in this sample. The result does not support imposing that cap as a blanket rule. Capacity should be managed by the actual three-position limit and signal quality, not an arbitrary rate cap derived from this cohort.

## Important limitations

- Global transaction ordering across different mints is not available. Sorting by slot and using mint as a deterministic same-slot tie-break is an approximation; same-slot candidate ordering can change which trade is admitted.
- Slot duration is approximated at 0.4 seconds for age and 30-minute windows.
- Reserve quote is a constant-product proxy, not an official Pump.fun SDK quote or signed fill.
- Recorded per-trade fee_bps and a 65,000-lamport network fee per side are included; priority fees, actual size-dependent curve impact, transaction delay, failed transactions, no-fills and gap-through losses are not.
- No forced close is applied to unresolved positions. They remain open and block new entries, which is conservative for capacity but does not provide a realized exit price.
- This is still an in-sample replay of Run16. The >10% threshold must be frozen and tested on a genuinely untouched cohort before it can be called repeatable.

## Reproduction

```bash
python analysis/run16_portfolio_replay.py \
  --decisions decision_examples.jsonl \
  --states chain_states.jsonl \
  --out portfolio_replay.json
```

The script reports the default max-three-concurrent portfolio and independent 10-per-30m and 5-per-30m sensitivity scenarios.