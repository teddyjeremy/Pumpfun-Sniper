# Durable portfolio ledger: transactional integration design (2026-12-29)

## Status and scope

This document specifies the next offline research implementation. It is not an implementation claim and does not authorize live execution. The existing `PortfolioReservationController` remains in-process only; `DurablePositionEventJournal` remains a separate append-only journal. Neither may be described as a durable portfolio ledger or used to release capacity after restart.

The implementation target is a single SQLite database and a single transaction owner for:
- portfolio configuration and monotonically increasing version;
- idempotent reservation requests and reservation lifecycle;
- committed position identity and conservative risk allocation;
- provider-scoped event claims;
- validated partial fill/close event payloads and execution coordinates;
- the last accepted complete event manifest and reconciliation evidence.

No chain calls, RPC, wallet signing, order submission, quote fetching, provider approval, or Session 6 access belongs in this module. Provider approval registries remain empty. Until an approved evidence source exists, state transitions that require provider evidence must abstain.

## Why one database and one transaction owner

The current reservation controller mutates Python dictionaries under an in-process lock. The event journal commits to SQLite independently. A sequence such as (1) append fill event, (2) commit reservation to open position is not atomic: process termination between the steps can leave a durable event with an uncommitted reservation, or vice versa.

The new store must own one SQLite connection/transaction boundary for all state changes. It must not compose two independently committed stores, even if both use SQLite/WAL. The existing journal may be refactored into shared connection helpers, but it must not open a second connection and claim cross-store atomicity.

File-backed mode should retain WAL, `synchronous=FULL`, foreign-key enforcement, and a bounded busy timeout. Every mutating operation uses `BEGIN IMMEDIATE`, validates the current state after acquiring the write lock, performs all writes, increments the portfolio version once, and commits. Any validation, uniqueness, or integrity failure rolls the entire operation back. In-memory mode is for tests only.

## Proposed relational model

### `portfolio_state`
One row per portfolio:
- `portfolio_id TEXT PRIMARY KEY`
- `schema_version INTEGER NOT NULL`
- `portfolio_version INTEGER NOT NULL CHECK(portfolio_version >= 0)`
- `max_open_positions INTEGER NOT NULL CHECK(max_open_positions > 0)`
- `max_total_stake_lamports TEXT NOT NULL`
- `max_position_stake_lamports TEXT NOT NULL`
- `created_at_ms INTEGER NOT NULL`

Lamport/u64 quantities must be validated as exact Python integers and stored as canonical decimal text where SQLite signed INTEGER would be insufficient. No floats, booleans, numeric strings, or silent coercion. Configuration changes require a separate explicit migration/change operation and a version increment.

### `reservations`
- deterministic `reservation_id` primary key;
- portfolio ID, request ID, mint, quote mint, ordered route-program JSON;
- stake allocation, created/expiry timestamps, creation version;
- status constrained to `reserved | committed | released | expired`;
- canonical request-payload JSON and SHA-256.

Unique `(portfolio_id, request_id)` makes retries idempotent. A retry with a changed canonical payload rejects. A reservation cannot be released after it has committed. Expiry only applies to an unused reservation and is processed inside the same write transaction as the operation observing expiry.

### `positions`
- position ID (same stable ID as its committed reservation);
- portfolio ID, reservation ID, mint, quote mint, route;
- original stake allocation;
- opened timestamp and status `open | closed | quarantined`;
- latest reconciled remaining token amount and last accepted event-manifest digest;
- last verified reconciliation ID, if any.

A position remains capacity-consuming while any token exposure is unresolved. Partial closes do not free a position slot. The conservative initial policy retains the full original stake allocation against the portfolio risk budget until independently verified zero exposure is established; do not proportionally release risk based only on event-derived token arithmetic.

### `position_events`
Append-only validated event rows:
- provider ID/version/event ID;
- position ID, mint, quote mint, ordered route;
- execution coordinates: slot, transaction index, instruction index, inner-instruction index, event index;
- canonical evidence JSON, SHA-256, accepted timestamp.

Primary key: `(provider_id, provider_version, event_id)`.
Unique execution coordinate: `(position_id, slot, transaction_index, instruction_index, inner_instruction_index, event_index)`.
Store u64 execution coordinates as 20-digit zero-padded decimal TEXT so lexical ordering is numeric ordering across the complete u64 range. Preserve the existing fail-closed legacy migration rules.

Exact payload retries are idempotent. Reusing an event identity with changed payload, or reusing an execution coordinate, aborts the whole transaction.

### `event_claims`
A durable single-use claim keyed by provider/version/event ID, referencing the event row and position. The unique key must be global to the database, not merely scoped to a position. It prevents the same provider event being claimed by two positions or lifecycle operations.

### `position_manifests` and `reconciliations`
Persist the exact expected event identity set supplied by the independent finalized-event source, including canonical manifest JSON, digest, provider/version, validation lineage, observed watermark/slot, and acceptance time. Persist reconciliation results and any independent balance proof separately.

A manifest is not trustworthy merely because it is stored. The store must validate its source lineage and approval status at acceptance and re-check approval at recovery. A set-equality check alone cannot prove that an upstream provider returned every event. Until a provider exposes a validated completeness watermark/manifest contract, reconciliation must abstain.

## Transactional state transitions

### Reserve
1. Validate all scalar and route fields without coercion.
2. Begin immediate transaction; load portfolio row and check expected version.
3. Check idempotency request key and canonical payload.
4. Expire eligible stale reservations inside this transaction.
5. Recompute active reservation + open-position count and allocated stake from database rows; never trust a caller-supplied snapshot total.
6. Enforce mint uniqueness, position-count limit, per-position limit, and portfolio stake limit.
7. Insert reservation and increment portfolio version once.
8. Commit; return the committed version and reservation.

### Commit first fill
1. Begin immediate transaction and load the active reservation.
2. Validate finalized fill evidence against the exact reservation, route, mint and stake binding.
3. Re-check provider approval and evidence expiry/lineage.
4. Claim provider event identity and insert canonical event row.
5. Insert the open position and change reservation status to committed.
6. Increment version once and commit.

The event row, event claim, position row, and reservation transition must commit or roll back together. A duplicate exact request returns the original committed result; a changed payload abstains/rejects without mutation.

### Append partial fill/close batch
1. Validate the entire incoming batch before mutation.
2. Begin immediate transaction and reload the position.
3. Revalidate all provider evidence and all event coordinates.
4. Insert every event and event claim, allowing only exact retries.
5. Read the full stored event stream and compare it with a newly supplied complete finalized manifest.
6. Reconcile token exposure using exact ordered coordinates and integer arithmetic.
7. Store the manifest/reconciliation record and update position accounting only if all checks pass.
8. Increment version once and commit.

Any single bad event, missing event, duplicate identity, ordering conflict, or manifest mismatch rolls back the complete batch. Never return a partial success result from a mixed-validity batch.

### Close and release capacity
A zero remaining token amount calculated from journal events is necessary but not sufficient. Before marking a position closed and releasing its slot/risk allocation, require:
- a complete independently validated finalized event manifest whose identity set exactly matches stored events;
- all event evidence revalidated under a currently approved provider/version;
- an independent finalized balance/reconciliation proof bound to the mint, owner/account set, token program, observation slot and position;
- proof that the aggregate remaining position token balance is exactly zero, including all relevant token accounts and any supported token-program semantics;
- no pending, ambiguous, or unmanifested event after the accepted watermark.

All closure evidence, reconciliation record, position status change and capacity release must be one database transaction. If the balance proof is unavailable, stale, incomplete, or ambiguous, leave the position open/quarantined and keep capacity allocated. No timeout or elapsed-time rule may close a position.

## Restart recovery

Recovery is a read/validation operation first; it must not silently repair or free capacity.

1. Run SQLite `PRAGMA integrity_check` and schema-version checks.
2. Load all portfolio rows, reservations, positions, event claims, events, manifests and reconciliation records.
3. Verify canonical JSON hashes, foreign keys, unique event claims, reservation/position relationships, and legal state transitions.
4. Revalidate all evidence against the current provider approval registry and original acceptance timestamps.
5. Recompute active capacity from persisted reservations and open/quarantined positions.
6. For every open position, require a current complete event manifest and independently verified balance evidence before updating any reconciled exposure.
7. If any invariant fails, mark the portfolio recovery result as abstain/quarantined; do not make capacity available from uncertain state.

Recovery should return a diagnostic report with portfolio version, active reservation count, open/quarantined position count, allocated risk, event count, and per-position abstention reasons. It must not expose a misleading `pass` for a portfolio whose open positions cannot be reconciled.

## Concurrency and crash invariants

Tests must use two or more independent store instances pointed at the same file, not just threads sharing one Python object.

Required properties:
- simultaneous reservations cannot exceed position or stake limits;
- simultaneous duplicate request IDs produce one durable reservation;
- simultaneous duplicate event appends produce one durable event and an exact idempotent retry;
- event identity or coordinate collision rolls back all writes in the batch;
- stale expected version cannot mutate state;
- process restart after each lifecycle transition reconstructs the same counts and risk totals;
- injected failure between each logical SQL write leaves either the entire transition committed or none of it;
- partial close never frees capacity; zero arithmetic without independent balance proof never closes;
- missing/extra/duplicate manifest identities abstain;
- provider revocation after acceptance causes recovery to abstain rather than trusting old approval;
- database corruption, unsupported schema, and failed migration do not initialize an empty ledger over existing state;
- u64 maximum execution coordinates preserve exact order and uniqueness;
- non-SOL quote amounts never enter SOL risk/reserve calculations.

## API boundary

The durable store should expose narrow operations such as:
- `snapshot(now_ms)`
- `reserve(..., expected_version)`
- `commit_fill(..., expected_version)`
- `append_position_events(..., complete_manifest, expected_version)`
- `reconcile_position(..., complete_manifest, independent_balance_proof, expected_version)`
- `recover()`
- `integrity_check()`

Do not expose a public method that deletes a position, force-closes it, manually releases committed capacity, or accepts caller-supplied remaining exposure. A release operation may only apply to an unused reservation. Closing an open position is a separate evidence-gated reconciliation transition.

The existing in-process controller can remain as a reference contract during implementation, but production-like adapters must not call it and then mirror writes into SQLite. There must be one source of truth.

## Implementation sequence and acceptance gate

1. Add schema and migration tests first, including preservation of existing journal rows and fail-closed unsupported schemas.
2. Implement the transaction owner and read-only recovery; do not wire adapters yet.
3. Add reserve/commit atomicity and multi-connection concurrency tests.
4. Add event append/manifest/reconciliation transaction tests.
5. Add independent balance-proof contract tests and ensure provider approval registry remains empty by default.
6. Run the full repository suite and security evidence suite; inspect every triggered workflow to confirm no RPC capture or historical collection occurred.
7. Only after those gates pass, consider a separate adapter integration. Provider approval, real balance evidence, and any live execution remain separate explicit review gates.

## Explicit non-goals

- No profitability claim or strategy change.
- No fixed hold timer or max-hold exit.
- No RPC, new historical collection, archive rewrite, or Session 6 access.
- No provider auto-approval or synthetic provider use outside tests.
- No live trading, wallet signing, transfers, or production deployment.
- No claim of distributed replication or multi-host consensus; SQLite is a single-node durable store.


## Implementation checkpoint 1: schema and read-only recovery

Implemented in:
- `analysis/dynamic_strategy_durable_portfolio_ledger.py`
- `tests/test_dynamic_strategy_durable_portfolio_ledger.py`

The first foundation now:
- creates a versioned SQLite schema for portfolio state, reservations, positions, provider-scoped event claims, position events, manifests and reconciliations;
- enables foreign keys, WAL and FULL synchronous mode for file-backed databases;
- rejects unknown databases, missing schema tables, unsupported schema versions and configuration drift rather than overwriting or silently reinitializing them;
- persists portfolio version/configuration across reopen;
- provides SQLite integrity checks and read-only capacity reconstruction;
- rejects non-canonical/corrupt persisted risk amounts during recovery;
- reports open positions as abstentions requiring independently validated complete manifests and balance proofs; it never releases capacity;
- includes fixed-width u64 coordinate encoding helper for the eventual event store.

Ten dedicated ledger tests passed as part of the full repository suite: 487 passed, 5 skipped (workflow run 52483108305). The new tests cover fresh bootstrap, restart, unknown/incomplete/unsupported schemas, configuration mismatch, corrupt risk amounts, open-position abstention, exact u64 encoding, and invalid numeric inputs.

This checkpoint intentionally does **not** yet implement reserve/commit mutations, event ingestion, manifest acceptance, balance-proof validation, or cross-connection transactional lifecycle transitions. It is not integrated with the existing in-process controller or separate event journal. Those are the next implementation phases.


## Implementation checkpoint 2: atomic reservation lifecycle

Implemented in:
- `analysis/dynamic_strategy_durable_portfolio_ledger.py`
- `tests/test_dynamic_strategy_durable_portfolio_ledger.py`

The ledger now exposes a narrow `reserve(..., expected_version)` operation:
- validates request, mint, quote mint, ordered route IDs, exact integer stake and timestamps without coercion;
- uses `BEGIN IMMEDIATE` so independent SQLite connections serialize capacity decisions;
- checks portfolio version for new requests and derives active reservation/open-position counts and stake from persisted rows;
- enforces per-position stake, total stake, position count and mint uniqueness;
- expires only unused reservations whose expiry has passed, in the same transaction;
- fingerprints canonical request payloads with SHA-256; exact retries return the original reservation, while changed payload reuse rejects;
- increments the portfolio version once for a successful new reservation;
- rolls back expiry, reservation insert and version update together on injected failure.

The reservation operation does not create a position, accept provider evidence, submit an order, or release committed capacity. Exact retries require the same canonical payload, including timestamps. The ledger remains a single-node SQLite store and is not integrated with the existing controller or event journal.

Ten reservation tests were added, including two independent connections racing for one available slot and an injected exception after the reservation insert. The test suite must still be run in GitHub Actions before this checkpoint is considered validated.


## Implementation checkpoint 3: atomic first-fill commitment

Implemented in `analysis/dynamic_strategy_durable_portfolio_ledger.py` as
`commit_first_fill(..., expected_version)`.

The operation now:
- derives a deterministic position ID from the exact portfolio and reservation;
- validates a finalized accounting fill against the reservation's mint, quote mint,
  route, and deterministic position ID using the existing position-event evidence
  validator;
- additionally requires the fill evidence's explicit `stake_lamports` to equal
  the reserved stake;
- inserts the open position, immutable position event and event-identity claim,
  marks the reservation committed, and increments portfolio version in one
  `BEGIN IMMEDIATE` transaction;
- persists exact u64 execution coordinates as fixed-width decimal text;
- recognizes an exact event-payload retry without creating duplicate rows or
  incrementing the version;
- rolls back every lifecycle write on injected failure.

Six focused tests cover atomic persistence, exact retry, unapproved-provider
rejection, crash rollback after event claim, stake mismatch, and rejection of
boolean stake values even when Python would equate them to an integer. The provider
approval registry remains empty in production; the approved fixture is patched
only within isolated tests. This does not approve a provider or authenticate
external evidence.

The operation is deliberately limited to the first finalized fill. It does not
support subsequent partial fills, close events, complete event manifests,
independent token-balance proofs, position closure, or capacity release. An
open position continues to make recovery abstain and retain its full stake
allocation. No live order submission or wallet signing is present.


## Implementation checkpoint 4: atomic subsequent event ingestion

Implemented in analysis/dynamic_strategy_durable_portfolio_ledger.py as append_position_event(..., expected_version).

The operation now:
- accepts one additional finalized fill or close accounting event for an existing open position; it does not yet accept multi-event batches;
- validates provider approval, position/mint/quote/route binding, finalized commitment, timestamps, exact integer amounts and execution coordinates;
- reloads and revalidates all previously stored events, then recomputes exposure over the complete event set sorted by slot, transaction index, instruction index, inner-instruction index and event index—not receipt order;
- rejects oversells, duplicate event identity with altered payload, and execution-coordinate collisions;
- atomically inserts the event and durable identity claim, updates the derived remaining token amount, and increments portfolio version exactly once;
- treats exact payload retries as idempotent without a version increment;
- rolls back event, claim, exposure and version together on injected failure;
- retains the position as open and keeps its full original stake allocation even when event arithmetic reaches zero.

Eight focused tests were added for partial fill/close accounting, exact retry, oversell rejection, zero-exposure non-closure, crash rollback, changed-payload identity reuse, out-of-order receipt versus chain execution order, and two independent SQLite connections competing on the same expected version.

**Validation status:** these new tests and the complete repository suite have not yet been confirmed by a GitHub Actions run. Do not describe this checkpoint as CI-validated until a run against the current branch head completes.

**Remaining blockers:** no production provider is approved; no multi-event batch API, complete finalized event manifest, independent finalized token-balance proof, manifest acceptance, position closure, capacity release, adapter integration, RPC access or live execution is implemented or authorized.


## Implementation checkpoint 5: independent finalized-event manifest acceptance

Implemented in analysis/dynamic_strategy_position_manifest_evidence.py and DurablePortfolioLedger.accept_position_manifest(..., expected_version).

The separate manifest evidence contract requires a finalized, complete status; provider/version and validation lineage; position, mint, quote and route binding; an unexpired observation; a unique nonempty event-identity list; and a finalized execution watermark. Its production approval registry is empty by default.

The ledger operation uses BEGIN IMMEDIATE, validates the manifest, compares its exact provider/version/event-ID set with every persisted event for the position, and rejects missing/extra identities or a watermark earlier than any stored event. It stores the canonical manifest and SHA-256, increments portfolio version once, and supports exact idempotent retries. Changed payload reuse of a manifest ID rejects. Injected failure rolls back manifest persistence and version together.

Six focused tests cover approved acceptance, unapproved provider rejection, identity-set mismatch, insufficient watermark, exact retry/altered reuse, and crash rollback. Test approval is patched only inside isolated fixtures.

This is a completeness-evidence acceptance foundation, not independent proof of completeness: trust still depends on future explicit review and approval of a provider's manifest/watermark contract. It does not verify token balances, close positions, release capacity, or alter risk allocation. No production manifest provider is approved. The latest manifest and event-ingestion tests have not yet been confirmed by GitHub Actions; CI validation remains pending.


## Implementation checkpoint 6: recovery-time evidence revalidation

Implemented in `analysis/dynamic_strategy_durable_portfolio_ledger.py`.

Recovery remains read-only and now additionally:
- loads all persisted position events, event claims, and manifests for the portfolio;
- recomputes canonical event and manifest payload hashes and rejects altered/noncanonical stored JSON;
- revalidates each persisted event against the current event-provider approval registry using its original acceptance timestamp;
- checks event row identity, position/mint/quote/route binding, and all five fixed-width execution coordinates against the validated payload;
- verifies each event has the matching durable claim and detects missing, extra, or mismatched claims;
- revalidates each stored manifest against the current manifest-provider approval registry and its original acceptance timestamp;
- verifies manifest row bindings, canonical digest, exact current event-identity set, and watermark coverage;
- reports evidence-specific abstentions and never frees capacity.

Two tests were added for provider-approval revocation and persisted event-payload tampering. Approval registries remain empty by default; fixture approval is isolated to tests.

**Validation status:** the prior checkpoint-5 workflow run executed 517 tests successfully, but it predates checkpoint 6. The two new recovery tests and the updated recovery implementation have not yet been confirmed by CI. Do not treat this checkpoint as validated until a workflow run against the new head completes.

**Balance-proof blocker discovered:** the first-fill/accounting event evidence currently binds position, mint, quote mint, route and token amount, but does not persist an independently established token owner or token-program identity in the position row. A future balance proof must not supply its own unanchored owner and token-program context. Add and validate that position context before implementing aggregate token-account balance acceptance. No position closure or capacity release is implemented.


## Implementation checkpoint 7: immutable token ownership context

The ledger schema is now version 2. New positions persist `token_owner` (the wallet authority controlling the acquired token balance) and `token_program_id` (restricted to the canonical SPL Token or Token-2022 program IDs) from the first finalized fill evidence. The accounting-event validator requires both fields, validates the owner as a 32-byte base58 public key, and binds every subsequent event to the exact persisted values. A later event cannot change the position's owner or token program.

The v1-to-v2 migration adds the two nullable columns in the existing bootstrap transaction and updates the schema version atomically. Existing position rows are preserved; their new fields remain NULL because historical ownership cannot safely be inferred. Recovery explicitly abstains on those open positions with `token_owner_or_program_context_missing`; it does not backfill guessed values or release capacity. New first-fill records persist the context with the position, event, event claim and reservation transition in the same transaction.

The production event-provider approval registry remains empty. The owner/program values are only structurally validated and bound to the provider-approved first-fill evidence; this is not independent proof that a wallet owns every relevant token account. The future balance-proof contract must independently enumerate and verify the complete account set for this owner and token program, including relevant token-program semantics. No balance-proof acceptance, position closure, capacity release, adapter integration, RPC, or live execution is implemented.

Tests added for new-position context persistence and v1 migration preservation/fail-closed recovery. CI validation against this checkpoint is pending.
