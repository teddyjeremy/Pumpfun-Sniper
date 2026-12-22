# Reserve-transition reconstruction — 2026-12-22 collection

## Scope

Input: collection run `51121288970`, artifact `17576887354`, `trade_events.jsonl`.
The archive contains 2,895 successful non-Mayhem TradeEvent records across 445 mints.
This is an offline reconstruction audit; it does not submit transactions or place trades.

## Reconstruction method

For each event, infer the pre-trade virtual reserve state from the post-state and
reported amounts:

- Buy: `(x_pre, y_pre) = (x_post - sol_amount, y_post + token_amount)`
- Sell: `(x_pre, y_pre) = (x_post + sol_amount, y_post - token_amount)`

An event A can precede event B only when A's post-state matches B's inferred
pre-state in **both** virtual SOL and virtual token reserves. Receipt time is
not used to choose edges. Slot, signature, instruction indices and receipt
time are retained as diagnostics. Exact duplicate event identities are
deduplicated; conflicting duplicates are reported.

Events with zero SOL amount or zero token amount are preserved in the input
count but excluded from price-transition linking. A zero-SOL TradeEvent cannot
provide a defensible SOL-denominated price transition under this reconstruction.

## Exact-match results

- 2,895 input events; 163 zero-SOL events excluded from price-state linking
  (96 buys, 67 sells; spread across 76 mints).
- 2,732 eligible events across 369 mints.
- 0 duplicate identity conflicts.
- 1,231 exact two-coordinate reserve transitions.
- 1,718 eligible events participate in at least one transition; 1,014 eligible
  events remain isolated.
- 1,501 connected components; 487 contain more than one event.
- Largest component: 92 events.
- 0 branch nodes and 0 cycles in the exact-match eligible graph.
- 1,012 edges connect different signatures; 588 of those connect different
  signatures in the same slot.
- 0 exact-link edges run against local receipt-time order in this collection.

The largest 92-event component belongs to mint
`xiUrgpD8bGnUZt78cDpw2Bidy5E533pMdxU7JcJpump`; it spans slots
484684965–484684969 and approximately 912 ms of local receipt time. It is
a strong example of reserve-state continuity recovering a dense same-slot
sequence, but it is not by itself evidence of profitable execution.

## Tolerance sensitivity

A tolerance of one base unit adds 34 edges but also creates 10 branch nodes and
29 cyclic components. At 10 base units it creates 15 branch nodes and 36 cycles.
The exact graph is therefore the conservative primary result. Do not silently
round or greedily resolve near-matches.

## Interpretation

This is a meaningful improvement over treating every same-slot multi-signature
group as unorderable: 588 same-slot cross-signature transitions can now be
ordered by exact two-reserve continuity. Exact transitions also remove the
five receipt-order inversions seen when zero-SOL events were included.

However, 1,014 eligible events remain isolated. Some may be true one-off
observations; others may be missing a preceding or following event, or may
have parser/field semantics that need validation. A connected component is
not automatically a complete first-10-second tape. Missing intermediate events
can split a true chain into multiple components.

## What this does not establish

- It does not prove every event was included in a transaction exactly as
  observed or that the parser's amount fields always represent curve reserve
  deltas.
- It does not establish exact transaction index order for events with the same
  signature when instruction coordinates are incomplete.
- It does not model SDK quotes, priority fees, ATA/rent costs, failed
  submissions, latency, or actual sellability.
- It does not establish a profitable entry/exit strategy. No returns are
  reported in this reconstruction report.

## Next research step

Use only unambiguous exact-transition chains to rebuild per-mint first-10-second
tapes. Preserve isolated events and all branch/cycle cases as unresolved.
Then re-run the previously frozen candidate rule without changing its
thresholds, report how many candidate entries have a continuous exit path,
and simulate only those with clearly stated execution assumptions. Any
candidate with a missing transition between entry and exit remains unresolved,
not marked at a stale price.
