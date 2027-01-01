# Bounded Mint-Scoped Holder History Scan — 2027-01-01

## Objective

The launch-time holder inventory and live account subscriptions cannot discover every token account created after the inventory snapshot. A separate historical query is now used to retrieve the mint's bounded transaction history between the inventory context slot and the launch-filter decision slot.

## API design

Added `analysis/holder-history-scan.mjs` using Helius Parsed Events Scan:
- `address` is the token mint, not the Pump.fun program.
- `match.mints` is scoped to the same mint.
- `tokenAccounts: "all"` is requested to include token-account activity rather than only direct mint-address interactions.
- Slot bounds are inclusive in the request.
- Commitment is confirmed and failed transactions are excluded.
- Transactions are returned in ascending order with decoded instruction and transfer data.
- Every pagination page is consumed, including pages with zero matches.
- A scan is accepted as bounded-history-exhausted only when the provider returns `stoppedOn: "windowEnd"`, no parser errors occurred, and no locally invalid/out-of-range rows were seen.
- Repeated pagination tokens, page-limit exhaustion, provider errors, or non-terminal stops fail closed.

The scanner uses one of the configured Helius API keys per mint, rotating through the three available key slots. It records scan pages, scanned/matched transaction counts, provider credits, parser errors, transfer rows and account-initialization instruction rows.

The request follows Helius's documented mint-address scan and token-account filtering behavior:
https://www.helius.dev/blog/parsed-events-scan
https://helius.mintlify.app/docs/parsed-events

## Time boundary

For each mint, the scan starts at `holder_snapshot.rpc_context_slot + 1` and ends at the launch-filter `decision_slot`.

The strict lower bound avoids trying to order a transfer inside the same slot as the initial RPC inventory snapshot, for which the snapshot has no transaction index. The diagnostic only admits historical transfer rows with:
- a successful bounded scan;
- slot strictly greater than the initial snapshot context slot;
- slot strictly less than the decision slot;
- provider block time no later than the decision timestamp.

The strict upper bound excludes transfers in the decision slot because the local decision boundary does not have a transaction index against which to order those transfers. This is intentionally conservative and may omit valid same-slot activity.

## Outputs

For each data directory:
- `holder_history_scan_audit.jsonl` — per-mint bounded scan status and page-level coverage.
- `holder_history_transactions.jsonl` — parsed transaction evidence.
- `holder_history_transfers.jsonl` — mint-matched provider-decoded transfer observations.
- `holder_history_account_creation_instructions.jsonl` — preserved initialization/associated-account instruction evidence for future schema-aware decoding.

The holder diagnostic now accepts `--holder-history-transfers`. It merges only transfer rows whose bounded scan completed and whose slot/time is strictly inside the permitted post-snapshot/pre-decision interval. New addresses and provider owner values are reported separately from initial inventory balances.

## What this does not establish

A provider terminal `windowEnd` is evidence that the provider exhausted the bounded scan query. It is not independent proof that the provider's archive or parser is perfect.

This work does **not**:
- replay token balances;
- infer initial balances for accounts not proven created after the baseline;
- decode account initialization account positions into verified token-account/authority relationships;
- prove beneficial ownership;
- establish circulating supply or market cap;
- establish full holder inventory completeness;
- turn creator distribution into PASS.

Transfer array indices are not instruction-order indices. Same-slot transaction order is retained only where transactionIndex is available. The scan is a diagnostic discovery source, not a production eligibility pass.

## Validation

Added:
- `analysis/test-holder-history-scan.mjs` covering mint-scoped request construction, bounded slot filters, pagination including an empty terminal page, transfer extraction, initialization instruction preservation, invalid bounds, non-terminal stop rejection and parser-error fail-closed behavior.
- Holder diagnostic tests for complete historical transfer discovery, unchanged balances, exclusion of same-decision-slot rows and exclusion of incomplete scans.

GitHub Actions results recorded after the code was committed:
- `53188862438` — Validate real-world replay evidence: success.
- `53188862406` — Validate collector: success.
- `53188862572` — Validate causal USD volume evidence: success.
- `53188868471` — Validate collector: success.
- `53188875128` — Validate collector: success.

The full evidence-validation workflow `53188868505` was queued at the time of this report update; its result must be checked separately.

No live Helius history scan or new collection was initiated during this implementation. No strategy replay was run.


A follow-up hardening change isolates failures per mint: an exhausted retry budget or provider/parser error now writes an UNKNOWN audit row for that mint and continues processing the remaining mints. It does not abort the entire dataset batch or convert the failed mint to an empty successful scan.


Account-creation evidence was narrowed to explicit SPL Token and Token-2022 `initialize_account`, `initialize_account2`, and `initialize_account3` instructions, plus Associated Token Account Program `create` and `create_idempotent` instructions. These rows preserve decoded account structures for a later schema-aware pass; the current adapter still does not infer token-account or authority positions from generic account arrays.


## Final validation after hardening

- `53188973167` — Validate real-world replay evidence: success.
- `53188973059` — Validate collector: success.
- `53189028195` — Validate real-world replay evidence after SPL/ATA instruction filtering: success.
- `53189028214` — Validate collector after SPL/ATA instruction filtering: success.
- `53189047361` — Validate real-world replay evidence including associated-token `create_idempotent` fixture: success.
- `53189047455` — Validate collector including the same fixture: success.
- `53189057393` — Validate collector after documentation update: success.

No failed validation remains for this batch. These are code and fixture validations only; they do not establish that a live Helius scan returns complete history for any real mint.
