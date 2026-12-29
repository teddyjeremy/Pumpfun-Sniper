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


## Walk-forward adapter integration (2026-12-29)

The adapter now exposes `evaluate_snapshot_entry_with_reservation`. It obtains
a fresh controller snapshot, atomically reserves the candidate's exact mint and
stake, and then evaluates the entry contract. The caller's reservation ID is
never trusted: the adapter writes the ID returned by the controller and the
gate validator independently calls `inspect_reservation` to verify the live
record, portfolio identity, mint, stake, status, and current portfolio version.

The ordinary `evaluate_snapshot_entry` path now abstains unless a controller
is supplied and the evidence references a live reservation verified by that
controller. This closes the former gap where a non-empty caller-supplied
`portfolio_reservation_id` plus `capacity_available=true` could pass the
adapter's structural checks.

If the candidate fails any later gate, the adapter releases the reservation.
If the decision is `enter`, it returns `reserved_not_committed`; it does not
pretend a position was opened. A separate verified fill/position event must
call `commit`, and a verified close event must call `close_position`.
The gate-provider registry remains empty, so real candidates still abstain
until all independent providers are reviewed and explicitly approved.

Adapter tests now cover arbitrary reservation IDs, verified reservation
binding, failed allocation, and release after a non-positive net-utility
decision. Full source/reconstruction validation passed **443 tests** on PR
workflow run 52464315463. Archived Run13 replay steps were skipped; no new RPC
collection, Session6 access, signing, or live trading occurred.


### Final adapter validation correction

A new adversarial test initially found that the wrapper's controller-type guard had
not been applied at its entry point; the test correctly failed because a forged
controller object reached the cleanup path. The wrapper now requires the exact
canonical `PortfolioReservationController` implementation before calling any
controller methods. The corrected full repository validation passed **444 tests,
5 skipped** on push run 52464571158. The failed intermediate run is not counted
as passing validation. No collection/replay stage ran in this validation.


## Position lifecycle evidence boundary

The reservation ledger initially exposed `commit` and `close_position` as state
transitions that depended only on a reservation/position ID and caller-supplied
version. That was insufficient: a reservation must not become an open position
without evidence of a confirmed fill, and capacity must not be released merely
because a caller says a position closed.

Added `analysis/dynamic_strategy_position_event_evidence.py`. Fill and close
events now require a common schema with event type/status, provider and version,
approved validation ID/report hash, unique event ID, signature, slot, observed
and expiry timestamps, reservation ID, mint, quote mint, stake, ordered route,
and the corresponding raw token/output amount. All fields are checked against
the exact reservation or open position. Provider approval registry is empty;
IDs and signatures are not treated as proof on their own.

- `commit` now requires approved `fill_confirmed` evidence and records event,
  signature, slot and acquired raw token amount.
- `close_position` now requires approved `position_closed` evidence and records
  close event, signature, slot and raw output amount before freeing capacity.
- Same-event retries are idempotent; a different event cannot overwrite an
  already committed/closed lifecycle.
- Reservation inspection and entry evidence are bound to quote mint and the
  exact ordered route program IDs as well as mint and stake.
- No lifecycle provider is approved, so commit/close abstain by default. This
  is intentional until real event sources are independently validated.


## Capacity-allocation preflight hardening (2026-12-29)

A follow-up concurrency review found that the adapter originally reserved capacity
before validating the approved gate, forecast, and execution-cost evidence. It
released the reservation after a failed decision, but an invalid candidate
could temporarily occupy the final slot and cause a concurrent valid candidate
to abstain.

The wrapper now validates all non-capacity evidence first:
- gate evidence schema, provider approval, snapshot binding, required lineage,
  and status fields;
- gross-edge forecast provenance and registered model approval;
- execution-cost evidence provenance and registered provider approval; and
- complete net-utility arithmetic, requiring a positive conservative lower
  bound before reserving.

Only after preflight passes does it take a fresh portfolio snapshot and attempt
the atomic reservation. It still re-verifies the resulting reservation against
the candidate before the final entry contract. A failed preflight creates no
reservation and therefore cannot consume capacity, even temporarily.

A regression test verifies that unapproved gate evidence leaves the reservation
ledger unchanged. The approval registries remain empty in normal operation;
tests temporarily patch synthetic fixture approvals only.


## Race-safe failed-candidate cleanup (2026-12-29)

A second concurrency review found a cleanup race: the adapter previously read a fresh portfolio version and then released a reservation using that version. Another candidate could mutate the ledger between those two calls, causing cleanup to abstain on a stale version and leave the failed candidate's reservation active until TTL expiry.

The controller's release transition now supports an atomic cleanup mode without an expected snapshot version. The transition still runs under the same controller lock, only changes a reservation that is currently active, and cannot release a committed position. Callers may continue supplying an expected version when they specifically want optimistic-concurrency checks. The adapter uses atomic cleanup for reservations it created and then rejects.

A regression test creates a second reservation after the first candidate's snapshot, then verifies that the first reservation can still be released without affecting the second candidate's allocation.


## Strict lifecycle-event retry idempotency (2026-12-29)

Review of fill/close retry handling found that matching only `event_id` was insufficient: a retry could reuse an event ID while changing its signature or amount and still be reported as already applied. The controller now stores a SHA-256 fingerprint of the complete canonical JSON evidence payload after the first event has passed the approved-provider and candidate-binding validator. A repeated fill or close is idempotent only when its complete payload has the same fingerprint. Reuse of an event ID with any changed field abstains with a payload-conflict reason and cannot mutate portfolio exposure. Exact retries remain idempotent even if the original evidence later ages past its observation expiry, because the original validated payload—not a fresh event—is being replayed. Added regression tests for exact retries and altered-signature / altered-output retries. The approved position-event provider registry remains empty outside synthetic test fixtures.


## Lifecycle event identity reconciliation (2026-12-29)

The in-process controller now maintains a provider-scoped event claim index keyed by
`(provider_id, provider_version, event_id)`. A validated fill or close event claims
that identity before the corresponding position-state mutation. Reuse of that
provider event ID by another reservation or event type abstains with
`position_event_already_claimed`; it cannot allocate one confirmed event to two
positions. Exact retries remain handled by the existing complete-payload SHA-256
idempotency checks before the claim-conflict path.

A close confirmation arriving before a fill has created a position returns
`position_not_found` and leaves the reservation/capacity intact. Regression tests
cover cross-position duplicate fill allocation and this out-of-order close case.

**Boundaries still unresolved:** event claims are in-memory and disappear if the
process restarts; this is not durable reconciliation or a distributed uniqueness
constraint. The current evidence contract represents one complete fill and one
complete close, not partial fills or partial closes. It does not buffer delayed
events or establish canonical ordering from chain slot alone. Until durable event
identity, transaction/log indices, and cumulative fill accounting are independently
specified and validated, missing, contradictory, or partial events must continue
to abstain rather than release exposure. No event provider is approved by default.


## Partial-position event accounting prototype (2026-12-29)

Added `analysis/dynamic_strategy_position_event_reconciliation.py` as a pure,
offline accounting contract over an already validated event set. It accepts
multiple partial fills and partial closes, sorts them by explicit execution
coordinates (slot, transaction index, instruction index, inner-instruction
index, event index), and computes cumulative filled tokens, closed tokens,
remaining token exposure, quote spend and quote proceeds. It rejects duplicate
event IDs, ambiguous execution coordinates, missing ordering fields, mismatched
position IDs, invalid integer types, arithmetic overflow, and any close that
would exceed exposure confirmed earlier in execution order.

The corresponding tests cover multiple partial fills/closes, partial-close
remaining exposure, out-of-order event arrival, close-before-fill execution,
duplicate IDs, ambiguous ordering, missing coordinates, wrong position binding,
and bool-as-integer rejection.

**Not wired into the reservation controller.** This is deliberately a separate
accounting prototype, not evidence validation and not a capacity-release path.
The existing controller still supports only one complete fill and one complete
close. No provider supplies or is approved to supply these event coordinates
yet. A production integration must validate that the provider's transaction
index and instruction/inner-instruction/event indices are canonical for the
relevant chain data, bind each event to a transaction/signature and position,
and reconcile against the complete event set. Slot alone or receipt order is
not accepted as sufficient ordering. Until that adapter and durable event store
exist, partial or incomplete lifecycle data must not change portfolio capacity.


### Evidence-gated partial accounting adapter (2026-12-29)

The partial accounting prototype now has a separate evidence validator,
`validate_position_accounting_event`, and a batch entry point,
`reconcile_position_accounting_evidence`. Each normalized partial fill/close
must carry approved provider/version and validation lineage, exact position/mint/
quote/route bindings, a signature, explicit finalized commitment, nonnegative u64 execution coordinates
(slot, transaction index, instruction index, inner-instruction index, event
index), positive u64 token and quote amounts, and a current observation window.
The batch aborts on the first invalid or unapproved event; it never returns a
partial accounting result from a mixed-trust set.

Tests verify approved synthetic events can be reconciled, unapproved providers
abort the batch, and boolean transaction indices are rejected as non-integer
coordinates. The normal provider approval registry remains empty.

This still does not prove that a provider's transaction/instruction indices are
canonical or that the submitted event set is complete. The controller is not
wired to this accounting API, and no capacity transition occurs here. A reviewed
provider adapter and durable reconciliation store remain prerequisites.


## Durable partial-position event journal prototype (2026-12-29)

Added `analysis/dynamic_strategy_durable_position_event_journal.py`, a local
SQLite append-only journal for already validated partial fill/close evidence.
The journal:

- validates every event against the currently approved provider registry before
  writing; the registry remains empty outside synthetic tests;
- appends a whole batch in one `BEGIN IMMEDIATE` transaction, with
  `synchronous=FULL` and WAL mode for file-backed databases;
- enforces durable uniqueness for provider/version/event identity and for the
  full per-position execution coordinate;
- treats an exact canonical-payload retry as idempotent and rejects event-ID
  reuse with changed content;
- rolls back the entire batch if any execution coordinate conflicts;
- stores a SHA-256 digest of each canonical evidence payload and verifies it
  before recovery;
- revalidates stored evidence against the current provider approval registry,
  using its original accepted timestamp to distinguish a previously accepted
  event from a new stale observation; provider revocation still blocks recovery;
- reconstructs cumulative token exposure from the full ordered event stream
  after closing and reopening the journal.

The new tests cover restart recovery of a partially closed position, exact
idempotent retries, conflicting event payloads, execution-coordinate conflict
rollback, invalid-event batch rollback, payload tampering, and provider
revocation.

**Critical limits:** this is a local research persistence prototype, not a
production distributed ledger or controller integration. SQLite durability
depends on the host filesystem and deployment configuration; it does not
protect against disk loss, malicious database replacement, backup rollback,
or a compromised host. It has no encryption/key management, replication,
cross-region recovery, provider adapter, canonical-chain-index proof, or
atomic transaction with chain execution. The event provider approval registry
is still empty. The journal does not reserve or release portfolio capacity.

The reconciler reports gross observed quote spend and quote proceeds. These are
not realized PnL: fees, network costs, priority fees, slippage, failed
transactions, token decimals, and valuation differences are not netted here.
A future controller integration must first reconcile the complete finalized
event stream and compare recovered token exposure against independently
observed on-chain balances; it must not release capacity from this prototype
alone.


### Complete-stream manifest gate (2026-12-29)

A recovery review found that a validly ordered set of stored partial events is
not necessarily a complete event stream. Reconciliation could previously
produce an apparently valid remaining-token balance even when a later partial
close had not yet been appended. That result was unsuitable as a recovery
checkpoint.

The journal's `reconcile` API now requires a non-empty
`expected_event_identities` manifest containing exact
`provider_id`, `provider_version`, and `event_id` triples. Recovery compares
the manifest with the full stored identity set for the position and abstains
on any missing, extra, or duplicate identity. Calling recovery without a
manifest also abstains. Tests cover missing manifests and a manifest that
expects a later close event which has not been stored.

This is only a completeness *consistency check*: the journal cannot
authenticate the manifest or prove that the upstream provider included every
finalized event. A future approved provider must supply an independently
validated, finalized completeness manifest (including a trustworthy finalized
watermark or equivalent proof). Until that exists, even a manifest-matched
reconciliation is research evidence only and cannot release portfolio
capacity.


### Journal schema migration safety (2026-12-29)

The original journal prototype stored execution coordinates in SQLite signed
`INTEGER` columns. The u64 hardening changed new databases to fixed-width
decimal `TEXT`, but `CREATE TABLE IF NOT EXISTS` alone would leave an existing
prototype database on the old schema. Added a transactional migration that
checks all legacy coordinate values are nonnegative SQLite integers, rebuilds
the table with `TEXT` coordinates, copies values using fixed-width decimal
formatting, preserves evidence payloads/digests/acceptance times, and rolls
back on migration failure. Unsupported or corrupt legacy coordinate types
cause initialization to fail rather than silently reinterpret values. A
regression test creates a legacy database and verifies recovery after migration.
