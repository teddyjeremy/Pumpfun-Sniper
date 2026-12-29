# Atomic Portfolio Reservations (Research Only)

**Status:** deterministic offline contract; not production persistence and not an
entry authorization provider.

## Purpose

The entry decision currently consumes a `capacity_available` boolean, while
approved gate evidence requires a `portfolio_reservation_id`. A boolean alone
cannot protect the final position slot or remaining risk budget when candidate
evaluations run concurrently. This controller provides an atomic in-process
reservation ledger for research and replay.

## Contract

- One controller instance is bound to exactly one `portfolio_id`.
- `reserve` requires a current `expected_version`, exact positive integer
  lamports, a unique request ID, a mint, and an explicit TTL.
- A successful reservation immediately consumes one position slot and its
  full stake amount in the risk budget.
- Reservation IDs are deterministic for the same portfolio, request ID, mint,
  and stake. Repeating the same request and payload returns the same record;
  reusing the request ID with a different payload is rejected.
- A mint cannot have more than one active reservation or open allocation.
- Stale snapshot versions abstain. The caller must fetch a fresh snapshot and
  reevaluate; it must not silently retry a different candidate using stale data.
- Expired reservations release capacity when a later operation observes their
  expiry. Time is supplied explicitly as `now_ms`; the module has no timer.
- `commit` converts a reservation into an open-position allocation.
  `release` releases an unused reservation. `close_position` releases an
  open allocation only after a separate close event has been verified.
- Every state mutation increments the portfolio version. All mutations and
  capacity checks are protected by a process-local reentrant lock.

## Important limits

This is atomic only among threads sharing the same controller instance in one
Python process. It is **not** atomic across processes, machines, restarts, or
independent workers. It has no durable storage, crash recovery, distributed
lease, or transaction boundary with an exchange/chain execution. A production
implementation would need a separately reviewed transactional store with
unique constraints/locking and reconciliation against actual positions.

The controller does not verify security, sellability, quotes, fills, or realized
exposure. A successful reservation is capacity bookkeeping, not permission to
trade. It is not wired as an approved strategy-gate provider. The gate-provider,
execution-cost-provider, and gross-edge-model approval registries remain empty;
the adapter must continue to abstain.

## Validation cases

The unit tests cover concurrent claims for the last slot, stale snapshots,
idempotent retries and payload conflicts, portfolio identity isolation,
duplicate mint protection, per-position and aggregate stake limits, expiry,
release, commit, and close transitions. The tests are offline and use no RPC,
wallet signing, or external data collection.
