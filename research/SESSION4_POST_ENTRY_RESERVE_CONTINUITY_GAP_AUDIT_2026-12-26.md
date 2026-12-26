# Session 4 post-entry reserve continuity gap audit — 2026-12-26

## Why this audit was needed

The portfolio risk replay showed that 46 of 73 session-4 entry candidates had zero later states in their selected exact-reserve chain. The first interpretation was that post-entry data had simply not been collected. That interpretation was incomplete.

The raw TradeEvent tape was rechecked by mint and slot against each selected entry.

## Findings

### Session 4

- 73 candidate entries audited.
- 46 had zero continuous post-entry reserve-chain states.
- **All 46 nevertheless had later raw TradeEvent rows for the same mint.**
- Median later raw TradeEvent count per affected mint: **13.5**.
- Maximum later raw TradeEvent count: **819**.
- **Zero of the 46 had a later event whose reconstructed pre-reserve state exactly matched the entry's post-reserve state.**
- First later raw event occurred a median of 9 slots after entry; maximum observed gap was 142 slots.

This is not simply “no more trades happened”. It is a disconnected reserve-path problem: later trades were present in the raw tape, but the exact reserve transition needed to join them to the entry was absent.

### Session 5 comparison

- 54 candidate entries audited.
- Zero had an empty continuous post-entry chain.
- The issue is therefore sharply session-dependent, not a universal replay bug.

### Collector diagnostics

- Session 4 used `TRADE_EVENT_CAPTURE_SECONDS=0` (unbounded capture); the status reports zero events skipped by the capture-window limit.
- The stream had six planned reconnects, each after approximately 300 seconds, with roughly one second of reconnect delay.
- Only one of the 46 affected entry-to-first-later-event intervals crossed a recorded reconnect gap. Reconnects alone do not explain the fragmentation.
- `transaction_index` was null on all session-4 TradeEvent rows, so same-slot ordering cannot be recovered from the stored event tape.

## What is established and what is not

Established:
- Later raw TradeEvent rows exist for all 46 affected mints.
- None provides an exact direct reserve successor from the selected entry state.
- The strict-chain replay correctly refuses to invent a path.

Not established:
- Whether the missing transitions came from missed Helius notifications, a Parsed Streams event-decoding/schema issue, non-TradeEvent reserve changes, or another source.
- Whether the missing states can be recovered from historical transaction or account-state data.
- Whether any missing path would have produced an exit trigger or a particular PnL.

Do not fill these gaps by sorting on receipt timestamps or by joining approximate reserve states. That would invent execution order and potentially fabricate profitable or losing exits.

## Next recovery work

1. For each affected mint, use its bonding-curve account and entry slot to retrieve historical transaction signatures in the relevant slot range.
2. Compare those signatures with the recorded TradeEvent signatures to identify missing transactions.
3. Where historical transaction data is available, decode the Pump.fun TradeEvent and preserve slot, transaction index if returned, instruction index, and exact reserve fields.
4. If the historical source cannot recover the event payload, classify the interval as permanently unobserved and keep the position unresolved.
5. Add reconnect and notification-gap telemetry to future collection runs, but do not assume reconnects are the only cause.

## Reproduction

- Code: `analysis/post_entry_chain_gap_audit.py`
- Tests: `tests/test_post_entry_chain_gap_audit.py`
- Workflow artifacts:
  - Session 4: [run 51972042212](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51972042212), artifact from the same reserve reconstruction session.
  - Session 5 comparison: [run 51972035023](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51972035023).
- Audit is included in both archived replay workflows and uploaded with their artifacts.

No strategy rule is promoted from this audit. The sixth session remains untouched.
