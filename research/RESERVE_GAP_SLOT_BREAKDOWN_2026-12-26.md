# Reserve-chain gap breakdown by slot distance — 2026-12-26

## Status and data

Completed an offline comparison across the four archived TradeEvent tapes used by the four-session walk-forward. No new Helius requests or collection were made.

The analysis reconstructs each event's pre-state from its post-reserves and SOL/token amounts, excludes invalid/nonpositive SOL reserve transitions, sorts each mint by slot, local receipt-time elapsed offset, instruction index and inner-instruction index, then compares each adjacent event's previous post-state with the next event's inferred pre-state.

**Important limitation:** `transaction_index` is null on every historical row. Ordering of different signatures inside the same slot is therefore provisional. Different-slot order is unambiguous by slot number, but a discontinuity still means the observed reserve state changed without a matching adjacent TradeEvent in the retained tape.

## Aggregate result

| Measure | Result |
|---|---:|
| Valid SOL-reserve events | 13,282 |
| Chronological adjacent pairs | 12,070 |
| Exact adjacent reserve transitions | 6,149 (50.9%) |
| Mismatched adjacent transitions | 5,921 (49.1%) |
| Same-slot mismatches | 751 (12.7% of mismatches) |
| Cross-slot mismatches | 5,170 (87.3% of mismatches) |

The dominant issue is not same-slot ordering ambiguity alone. Nearly seven out of every eight chronological adjacent mismatches cross slot boundaries.

## Per-session breakdown

| Session | Valid events | Adjacent pairs | Exact pairs | Mismatches | Same-slot mismatches | Cross-slot mismatches |
|---|---:|---:|---:|---:|---:|---:|
| Dec 22 14:35 | 2,626 | 2,274 | 1,268 | 1,006 | 175 | 831 |
| Dec 22 16:19 | 1,755 | 1,515 | 717 | 798 | 159 | 639 |
| Dec 22 17:19 | 2,732 | 2,363 | 1,141 | 1,222 | 250 | 972 |
| Dec 25 07:51 | 6,169 | 5,918 | 3,023 | 2,895 | 167 | 2,728 |
| **Total** | **13,282** | **12,070** | **6,149** | **5,921** | **751** | **5,170** |

## Cross-slot mismatch distance

The 5,170 cross-slot mismatches break down as follows:

| Slot distance between adjacent observed events | Mismatches | Share |
|---|---:|---:|
| 1 slot | 968 | 18.7% |
| 2–5 slots | 1,803 | 34.9% |
| 6–20 slots | 1,504 | 29.1% |
| More than 20 slots | 895 | 17.3% |

The median local receipt-time gap between cross-slot mismatches is 1,037ms. The median absolute implied price difference between the previous observed post-state and the next observed pre-state is 205.3 bps; p90 is 1,440.2 bps. These are gap diagnostics, not executable quotes or observed continuous returns.

Same-slot mismatches have a median receipt-time separation of 7ms. Their median absolute implied gap is 184.9 bps. These same-slot cases are especially sensitive to missing transaction indexes and must not be used to infer the order of different signatures.

## Interpretation

1. **Same-slot ambiguity is real but not the main source of fragmentation.** It explains 751 of 5,921 mismatches (12.7%); 5,170 mismatches (87.3%) are between different slots.
2. **Cross-slot gaps often span multiple slots.** 4,202 of the 5,170 cross-slot mismatches span at least two slots; 895 span more than 20 slots.
3. **The missing intermediate reserve changes are the central exit-label bottleneck.** A later event cannot be treated as a continuous mark merely because it belongs to the same mint. The exact chain rule remains necessary.
4. **Potential causes remain unproven.** Missing events may reflect the historical instruction allowlist, unsupported instruction variants, stream delivery gaps, quote-asset transitions, event decoding limitations or other reserve-changing activity. The four old tapes do not retain the metadata needed to separate these causes.
5. **Do not interpolate the gap.** The implied movement from one observed state to the next event's inferred pre-state is not a traded path.

## Next test

The current collector on `main` now attempts to retain the outer Pump instruction variant, quote mint and quote reserves, and preserves transaction index if the provider supplies it. The old four sessions cannot validate these additions.

A future bounded parsed-stream session should be checked for:
- whether the new instruction allowlist increases exact adjacent reserve continuity;
- which outer instruction variants are associated with newly observed transitions;
- whether quote-only candidates can be classified by quote mint and reconstructed from quote reserves;
- whether transaction index is supplied; if not, same-slot cross-signature ordering must remain unknown.

No new collection was started for this audit. Keep exact-chain exits, no interpolation, no live signing and no strategy promotion.
