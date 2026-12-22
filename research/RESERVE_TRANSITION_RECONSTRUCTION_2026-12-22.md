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

- 2,895 input events; 163 events excluded from price-state linking because
  SOL amount is zero and virtual SOL reserve is zero (96 buys, 67 sells;
  spread across 76 mints). These include create-classified events as well as
  later buys/sells; do not automatically label every one a migration.
- 2,732 eligible events across 369 mints.
- 0 duplicate identity conflicts.
- All 163 excluded events also have a zero virtual SOL reserve; the exact
  graph does not try to price them as bonding-curve states.
- 1,231 exact two-coordinate reserve transitions.
- 1,718 eligible events participate in at least one transition; 1,014 eligible
  events remain isolated.
- 1,501 connected components; 487 contain more than one event.
- Largest component: 92 events.
- 0 branch nodes and 0 cycles in the exact-match eligible graph.
- 1,012 edges connect different signatures; 588 of those connect different
  signatures in the same slot.
- 0 exact-link edges run against local receipt-time order in this collection.
- All 219 same-signature links also agree with the recorded instruction and
  inner-instruction ordering.
- 79 mints have no exact links at all: 44 have only one eligible event, while
  35 have multiple eligible events (92 events total) but no exact transition.

The largest 92-event component belongs to mint
`xiUrgpD8bGnUZt78cDpw2Bidy5E533pMdxU7JcJpump`; it spans slots
484684965–484684969 and approximately 912 ms of local receipt time. It is
a strong example of reserve-state continuity recovering a dense same-slot
sequence, but it is not by itself evidence of profitable execution.

## Frozen 2-second candidate screen on this holdout

I re-applied the previously explored 2-second screen without changing its
thresholds. Features use successful, nonzero-amount events received by 2,000ms;
creator trades are excluded from external-flow features. The initial virtual
SOL reserve denominator is 30 SOL.

- At least 2 distinct external buyers.
- External net buys / 30 SOL at least 2%.
- External sells / 30 SOL at most 2%.
- Largest external buyer share at most 90%.
- Net external flow in the final 500ms / 30 SOL at least 0.5%.

Result: **8 of 368 mints with eligible first-2-second events passed**. This is
a screen count, not a profitability result and not an independent proof of
the rule (the thresholds were previously explored on other sessions).

Using the maximum observed slot by 2,000ms as the trigger slot, then requiring
an external buy at least two slots later:
- 7 of the 8 had an identifiable post-trigger external-buy entry event.
- 1 had no qualifying post-trigger entry event.
- All 7 entry mints had additional trade events later in the first 10 seconds
  (17, 43, 122, 35, 31, 7, and 18 later events respectively), but those later
  observations were disconnected from the entry component.
- Two entries had exact successors, but only within the entry slot (one had
  one successor and one had two); neither had a linked state in a later slot.
- The other 5 entries had no exact reserve-transition successor at all.

Therefore **0 of the 7 entries currently has a continuous, later-slot exit
path** under the conservative rule that an entry is not assumed to fill
against an event's pre-state and that same-slot subsequent trades are not
treated as a guaranteed post-entry exit opportunity. No TP/SL/time-exit
returns are reported. These candidates remain unresolved, not losses and
not wins.

This is the most important holdout conclusion so far: the exact reserve graph
recovers same-slot ordering, but it does not yet give us enough post-entry
continuity to validate the candidate strategy's exits.

## Raw-transaction amount cross-check

The artifact also contains raw transaction records. I matched Pump swap
instructions to TradeEvent rows by signature, mint, and outer instruction
index, then compared the raw parsed swap amounts with the event's SOL/token
amounts.

- 1,031 raw Pump swap instructions were observed within the first 10 seconds
  for this launch cohort; all 1,031 matched a TradeEvent by those identifiers.
- 1,025/1,031 (99.4%) had exact SOL and token amount agreement.
- The six mismatches were sells where TradeEvent reported zero SOL amount,
  while the raw parsed transaction reported a positive SOL output; token
  amounts agreed. All six had zero virtual SOL reserve in the TradeEvent.

This validates the amount fields for the raw-covered subset, but it does not
supply missing virtual reserve states for those six or reconstruct the other
events: the raw transaction artifact is only a partial first-10-second sample.
The six should remain excluded from curve-price replay until their state
semantics are independently established.

## Wallet recurrence inside the 8 screen-pass mints

Wallet recurrence gives us a useful research lead, but not a proven coordinated
group or a profitable wallet signal:

- Five external wallet identities appeared in more than one of the 8 candidate
  mints. One of them made only approximately 0.00005 SOL buys and should be
  treated as dust/noise.
- Wallets `B4b21tLD…` and `EeHc5FLn…` both bought in the same two candidate
  mints (`ACvwZPz5…` and `c89FvVS6…`). Each repeated exactly the same SOL
  input in both mints: 1.307654320 SOL and 1.109530863 SOL respectively.
  Their buys were separated by 378ms in the first mint and 197ms in the
  second. This is a repeatable wallet-behavior fingerprint worth tracking;
  it does not prove common ownership or coordination.
- Wallet `ChvAKjam…` bought in two other candidates at 1,408ms and 1,436ms,
  28ms apart, with different trade sizes.
- Wallet `5yDibmKH…` made a particularly clean round-trip in two candidates.
  It bought exactly 0.049382715 SOL worth and sold the exact same token amount
  in both: after 579ms in `4hwtwnMn…`, and after 2,069ms in `c89FvVS6…`.
  Raw transaction parsed amounts match the TradeEvent amounts for all four
  transactions. The observed SOL cash-flow returns were approximately -21.4%
  and +43.0% respectively, before any separate wallet/network accounting.
  The same wallet therefore had sharply different outcomes across two
  screen-pass mints; it is not a standalone buy signal.

These are descriptive first-10-second observations. They are not used to
change the frozen screen or to claim a wallet edge. The next independent
dataset should test whether the same wallets recur, whether their buy timing
and size patterns persist, and whether following them improves outcomes after
the reserve tape is complete.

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
Then audit why 1,014 eligible events are isolated, test whether raw transaction
records recover missing links without new Helius queries, and re-run the
candidate rule only on entries with a later-slot continuous exit path. Any
candidate with a missing transition between entry and exit remains unresolved,
not marked at a stale price.
