# Parsed Streams Reconnect Gap Boundary Capture — 2027-01-01

## Implemented

Added a small pure tracker that records each Parsed Streams disconnect and then captures the first delivered notification slot after reconnect. It emits an inclusive recovery interval from the last context slot seen before disconnect through the first context slot seen after reconnect, with signature and timestamps.

The tracker deliberately:
- Uses the provider-documented inclusive boundary convention.
- Requires both boundary slots and rejects reversed or missing bounds as UNKNOWN.
- Keeps unresolved disconnects UNKNOWN if the session ends before a post-reconnect notification.
- Does not claim that a gap is recovered merely because its bounds were measured.
- Leaves signature deduplication and exact subscription-filter reapplication as mandatory recovery steps.

## Provider contract

Helius documents Parsed Streams delivery as at-most-once with no replay. Its reconnect guide says to retain the last `context.slot`, then backfill inclusively from that slot through the first slot observed after reconnect; deduplicate signatures and reapply the original subscription filter. The provider explicitly identifies `getTransactionsForAddress` as the backfill mechanism.

Official documentation:
- https://helius.mintlify.app/docs/parsed-streams/guides/handling-reconnects
- https://helius.mintlify.app/docs/rpc/gettransactionsforaddress

## Current status

This batch adds correct reconnect interval capture and regression tests. It does not yet mark stream coverage PASS. The existing recovery script still needs to be upgraded to use the exact captured bounds, exhaust provider pagination, retrieve/parse every matching transaction, deduplicate against live delivery, and produce a verifiable completion ledger. Until that recovery audit is complete, the full eligibility gate must remain UNKNOWN for stream coverage.
