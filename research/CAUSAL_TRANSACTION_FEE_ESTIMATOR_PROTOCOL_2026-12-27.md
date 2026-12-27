# Causal transaction-fee estimator protocol — 2026-12-27

## Purpose

This is a research-only fee observation and estimation primitive. It is not yet
wired into the dynamic portfolio replay and it does not change any existing
historical result. It establishes the accounting rules and tests before engine
integration.

## Rules

1. Deduplicate transaction fees by signature because the collector repeats
   transaction-level metadata on each TradeEvent in a signature.
2. If rows for one signature disagree on fee or slot, exclude that signature
   rather than selecting a value.
3. Prefer the exact transaction fee for the event being priced when present.
4. When exact fee metadata is absent, estimate from unique signatures in the
   latest 32 distinct slots strictly before the event's slot.
5. Require at least five prior signature observations. Otherwise return no
   estimate and abstain; never silently use a fixed fee.
6. Use nearest-rank p90 as the conservative default; p50 is available as a
   diagnostic comparison.
7. Exclude same-slot observations to avoid intra-slot lookahead.

## Important limitation

The five archived sessions do not have transaction_fee_lamports on compact
TradeEvents. Raw transaction fee joins cover only 33.33% of unique historical
TradeEvent signatures. Therefore this module cannot produce a valid fee-aware
historical replay from those archives. It must be applied to a future Parsed
Streams collection after the automatic metadata-coverage audit confirms
sufficient signature-level coverage.

## Next integration

Integrate the estimator into the existing dynamic-exit portfolio engine without
changing its three-position cap, session risk budget, entry selection, or
existing fixed-fee mode. Entry cost should use the exact entry-signature fee;
exit marks and fills should use the exact event-signature fee or causal prior
slot p90. Fee-insufficient events must be skipped/abstained and separately
counted. Only then should a new collection be replayed.
