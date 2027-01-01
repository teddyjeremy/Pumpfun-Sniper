# Parsed Streams Historical Gap Recovery — 2027-01-01

## What changed

Added `analysis/parsed-stream-gap-recovery.mjs` and its regression suite. It consumes the exact inclusive disconnect/reconnect slot intervals emitted by the collector and uses the Helius Parsed Events Scan API to recover the exact Pump.fun and PumpSwap instruction names in those ranges.

The recovery implementation:
- Scans Pump.fun and PumpSwap separately using the same program and instruction-name filter families as the live Parsed Streams subscription.
- Uses confirmed, successful transactions, matching the live collector's `includeFailed: false` setting.
- Applies inclusive `slot.gte` / `slot.lte` bounds.
- Requests parsed transactions (not signatures-only) so decoded top-level and CPI instruction details are retained.
- Continues pagination for `budget`, `deadline`, and `limit` stops, including empty pages with a cursor.
- Requires the provider's terminal `windowEnd`, zero parser errors, and local verification of every returned instruction match. The API may legitimately report its last scanned transaction below the requested end slot when the address has no later transactions; `windowEnd` is the terminal proof that the bounded history was exhausted, while `scannedThrough` remains a progress diagnostic.
- Deduplicates against live `raw_transactions.jsonl` and across program scans.
- Writes `recovered_parsed_transactions.jsonl` and `gap_recovery_ledger.json`.
- Records unresolved or unbounded gaps as UNKNOWN.

## Important distinction

The ledger's `recovery_status=pass` means every measured gap range was scanned to its inclusive end for the configured Pump.fun and PumpSwap instruction set, and every returned row passed parser and local filter validation.

It deliberately keeps `stream_coverage_status=unknown`. Gap recovery cannot prove that the provider delivered every eligible event outside the measured disconnect intervals, nor can it prove an initial subscription was complete before its acknowledgement. A future coverage audit must reconcile collector connection/ack lifecycle, every measured gap, and the exact server-side filters.

## Parsed Events API contract

Helius documents that Parsed Streams is at-most-once and does not replay. Its reconnect guide requires inclusive backfill from the last context slot before disconnect through the first slot after reconnect, with signature deduplication and filter reapplication.

The Scan API supports slot bounds, program+instruction matching including CPI, parsed transaction output, pagination tokens, and a `scan.stoppedOn` terminal reason. A cursor must be followed even when a page has no matches. The implementation only marks an individual program scan complete after `windowEnd` and a scanned-through slot covering the end boundary.

Official references:
- https://helius.mintlify.app/docs/parsed-streams/guides/handling-reconnects
- https://www.helius.dev/docs/api-reference/parsed-events/scan

## Remaining integration

Recovered parsed transactions are retained in a separate canonical artifact. They are not silently injected into the live notification file or current TradeEvent dataset. The next adapter must convert Parsed Events results into the same TradeEvent, launch, creator-update and account-state evidence contracts while preserving `transactionIndex`, instruction index, CPI index, block time and recovery provenance. This avoids pretending a recovered row has a live notification receipt timestamp.
