# December 25 reserve-gap audit

**Scope:** existing December 25, 2026 full-session artifact only. No new Helius requests or collection were made. Entry remains frozen to the first 10 seconds; this audit concerns exit-path observability and collector coverage only.

## Findings

The artifact contains 6,220 decoded Pump.fun `TradeEvent` rows across 6,001 signatures. After excluding 51 rows that cannot be interpreted as SOL-quoted transitions, 6,169 valid SOL-reserve transitions remain across 251 mints. The 51 rows are not necessarily malformed: all have zero `sol_amount`, positive `quote_amount`, and zero `virtual_sol_reserves`. They span 27 mints, and all 27 have no positive-SOL reserve event anywhere in the captured tape. Of those, 26 were eligible for the 30-minute session cohort and one was observed only in the completion tail. In the retained raw transaction subset, all three such rows that could be inspected have a non-SOL `quote_mint` and positive `virtual_quote_reserves`. The remaining 48 lack full raw transaction payloads, so their quote denomination cannot be confirmed from the old compact tape.

| Diagnostic | Result |
|---|---:|
| Exact reserve-transition edges | 3,023 |
| Valid events participating in an exact edge | 4,146 / 6,169 (67.2%) |
| Isolated valid SOL-quote events | 2,023 |
| Non-SOL quote candidate rows excluded from SOL reconstruction | 51 across 27 mints |
| Mints with only one valid event | 88 / 251 |
| Chronological adjacent event pairs | 5,918 |
| Adjacent pairs with exact continuity | 3,023 (51.1%) |
| Adjacent pairs with a reserve discontinuity | 2,895 (48.9%) |
| Discontinuities across different slots | 2,728 |
| Discontinuities within the same slot | 167 |

The 2,023 isolated events are not just the 88 one-event mints: another 1,935 isolated events belong to mints that have multiple observed events. The longer observation horizon therefore did not solve the missing-transition problem.

### Gaps are economically material

For each discontinuous chronological pair, the audit compares the previous event's post-state price with the next event's inferred pre-state price. This measures the reserve-price movement across the unobserved interval; it is **not** an executable quote or a fabricated fill.

| Gap movement | Result |
|---|---:|
| Median absolute movement | 172.05 bps (1.72%) |
| 90th percentile absolute movement | 979.30 bps (9.79%) |
| Gaps exceeding 1% | 59.69% |
| Gaps exceeding 5% | 23.21% |
| Gaps exceeding 10% | 9.84% |

This confirms that stitching the gaps with a straight line, carrying forward the last price, or pretending the next observed event was the next trade would materially distort stop/target outcomes. Strict replay must continue to mark these paths unresolved.

### Multi-event transactions are not the main failure

There are 76 signatures with multiple `TradeEvent` rows; the maximum is seven events in one signature. For the 1,599 transactions retained with full parsed instruction payloads, the 1,650 Pump `TradeEvent` instructions match exactly 1,650 rows in the compact tape (zero per-signature count mismatches). The collector is therefore preserving multiple decoded events per transaction in this checked subset; collapsing to one event per signature is not the explanation for the 2,023 isolates.

### Same-slot ordering and reconnects

Parsed Streams did not supply a usable transaction index in this artifact. The 167 same-slot discontinuities therefore cannot be given authoritative intra-slot ordering from the saved metadata. The 2,728 discontinuities across different slots show that same-slot ambiguity is not the whole problem.

The collector made seven WebSocket connections, rotating after roughly five minutes each time, with six reconnect gaps of about one second. Around those disconnect timestamps, the audit finds 10 discontinuous pairs within one second and 930 within 60 seconds (with 832 exact pairs also in those 60-second windows). This is descriptive only: reconnect proximity may contribute, but does not establish that reconnects caused the broader fragmentation.


The 26 eligible quote-only mints account for 26 of the 60 eligible launches that did not enter the December 25 all-mint strict replay. The other 34 had no valid SOL-reserve event in the first two seconds. Thus the 246 replay attempts were not all 306 eligible launches; this exclusion is structural and should be shown explicitly in future cohort accounting. The strategy/replay remains SOL-quoted only until a separate quote-asset implementation is validated.

## Follow-up: quote denomination and instruction metadata

A further inspection of the December 25 rows found that the 51 rows previously counted as zero-amount/nonpositive-reserve exclusions all have `sol_amount=0`, `quote_amount>0`, and `virtual_sol_reserves=0`. In the retained raw transaction subset, the three inspectable examples use non-SOL quote mints and have positive `virtual_quote_reserves`. The other 48 rows were not retained with full transaction payloads, so they remain **non-SOL quote candidates**, not confirmed cases. These rows should not be labelled malformed or included in a SOL-denominated reserve replay. The current replay does not support those quote assets; they need a separate quote-reserve price path or explicit exclusion accounting.

The same raw subset exposes a second metadata omission: the Pump `TradeEvent` schema includes `ix_name`, `quote_mint`, and `virtual_quote_reserves`, but the compact collector previously discarded them. The collector now preserves:

- `trade_instruction_name` from `TradeEvent.ix_name`
- `quote_mint`, `virtual_quote_reserves`, and `real_quote_reserves`
- cashback, holder-reward, and block-zero fee fields

This lets future diagnostics separate instruction variants and quote assets instead of treating all events as one generic SOL curve. The old artifact cannot be retroactively enriched beyond the 1,650 decoded TradeEvent instructions present in its selected raw transaction subset.

## Instruction-variant sample check

The retained raw subset exposes `TradeEvent.ix_name` for 1,647 valid rows. Among these rows, the following counts describe whether the event's inferred pre-state exactly matches the preceding chronological event's post-state:

| TradeEvent `ix_name` | Sample rows | Exact continuity | Discontinuity |
|---|---:|---:|---:|
| `sell` | 900 | 673 | 227 |
| `buy_exact_quote_in` | 347 | 196 | 151 |
| `buy_exact_sol_in` | 252 | 167 | 82 |
| `buy` | 148 | 69 | 75 |

This is a selected raw-transaction subset, not a random sample of the full tape, and it cannot explain the full 2,895 discontinuities. It does show that the issue is not isolated to one obvious buy/sell variant. The full tape must retain `ix_name` before we can make reliable whole-session comparisons.

## Additional ordering observation

Of the 2,895 chronological discontinuities, 167 are within the same slot and 2,728 are across different slots. Among the cross-slot discontinuities, 462 (15.96%) are only one slot apart and 712 (24.59%) are at most two slots apart. This makes same-slot ordering ambiguity and brief WebSocket reconnects insufficient as a complete explanation. It does not identify the missing cause; instruction variant, quote denomination, event decoding, and state-transition semantics must be separated before assigning causality.

## Collector coverage defect found and fixed

The collector's Parsed Streams `instructionNames` allowlist was behind the current Pump IDL. It did not include these relevant curve operations:

- `buy_v3`
- `buy_exact_quote_in_v3`
- `sell_v3`
- `multi_hop_curve_swap`

The current [official Pump IDL](https://github.com/pump-fun/pump-public-docs/blob/main/idl/pump.json) includes these names. The retained raw subset contains one `buy_v3` transaction; it also contains `create_v2`, so that particular transaction would still have matched the old filter. It proves the newer instruction is present in the observed period, but it does **not** tell us how many standalone v3 transactions were omitted. The allowlist also now includes `migrate` and `migrate_v2` so migration transitions are observable.

**Code change:** `collector/parsed-stream.mjs` now includes the current known Pump curve trade and migration variants. This does not repair missing rows in the December 25 artifact; it only prevents this known allowlist blind spot in future collections. The collection filter remains narrow rather than subscribing to every Pump instruction, to avoid needlessly increasing delivered-event volume.

## Reproducibility

Added `analysis/reserve-gap-audit.py`, which reports exact edges, isolated events, chronological discontinuities, implied gap-price movement, reconnect proximity, and the raw-transaction cross-check. It never interpolates prices or selects an ambiguous chain.

Run:

```bash
python analysis/reserve-gap-audit.py \
  data/<session>/trade_events.jsonl \
  --events-log data/<session>/events.jsonl \
  --raw-transactions data/<session>/raw_transactions.jsonl
```

The validation workflow now syntax-checks this audit script.

## Research consequence

1. Keep the four-session profitability results unchanged; do not retroactively reinterpret unresolved paths as wins or losses.
2. Keep all current entry rules and first-10-second features frozen.
3. Do not loosen filters or tune regime experts from these same four sessions.
4. Future data should use the corrected instruction allowlist, with the same low-credit collection budget. No new collection is being started by this change.
5. Before strategy optimization resumes, compare reserve-chain coverage by instruction variant and slot interval. If coverage remains fragmented, investigate a second independent source of transaction ordering/state evidence rather than inventing missing reserve states.

**Bottom line:** the December 25 tape is much better than the old ten-second-only tapes, but it is still not a complete price path. The gaps are often large enough to invalidate naïve exit simulation. The collector's known v3 allowlist omission is fixed for future runs; it is a coverage defect, not proof that it caused every gap.
