# Holder Transfer Instruction Evidence — 2027-01-02

## What changed

Added `analysis/decode-holder-token-transfers.mjs` and fixture tests. The bounded mint-history scan now attaches the scanned mint to each preserved transaction. The decoder examines IDL-decoded instructions from that mint-scoped scan and accepts only SPL Token / Token-2022 `transfer` and `transfer_checked` instructions with unambiguous named source, destination and authority accounts plus an exact non-negative integer raw amount.

For `transfer_checked`, the instruction must explicitly name the same mint as the bounded scan. For legacy `transfer`, mint association is explicitly marked as requiring a separately proven account-to-mint binding. Instruction index, inner instruction index, transaction index and slot are preserved; missing ordering fields prevent the row from being marked ordering-usable.

The workflow writes `holder_history_transfer_instructions.jsonl` for later ledger reconciliation.

## Why this is not yet a balance ledger

No balances are changed by this decoder. A safe ledger still needs to:
- Bind every source and destination token account to this mint through the baseline snapshot or an unambiguous initialization instruction.
- Verify account initialization precedes the transfer in exact transaction/instruction order.
- Reconcile the provider's decoded instruction stream against transaction pre/post token balances where available.
- Handle account closure, reinitialization, duplicate transaction rows, Token-2022 transfer-fee withheld amounts and other extensions.
- Reject any transaction where instruction order or raw amount cannot be established.

Provider-decoded `tokenTransfers[]` ordering is not used as instruction order. The new output is instruction-level evidence only.

## Tests and validation

Added tests for large integer raw amounts (without floating-point conversion), wrong mint, wrong program, malformed amount, missing instruction order, legacy transfer mint-binding uncertainty and transaction-level extraction.

No live Helius scan, new production eligibility result, or trading replay was run. Inventory completeness, beneficial ownership and circulating supply remain UNKNOWN.

## Follow-up: account closure evidence and instruction-order contract

The official Parsed Events response model exposes a flat `parsed.instructions[]` tape containing top-level and inner instructions in execution order. Each row carries `instructionIndex`; top-level instructions use `innerInstructionIndex: null`, while CPI instructions carry an integer inner index. The transfer decoder now treats a missing inner index as UNKNOWN rather than silently treating it as top-level. This schema is documented by Helius: https://helius.mintlify.app/docs/parsed-events/guides/migrate-from-enhanced-transactions and https://helius.mintlify.app/docs/parsed-events/quickstart.

The bounded scan now also preserves SPL Token / Token-2022 `close_account` instructions in the same instruction evidence file. A dedicated decoder emits the closed token account, lamport destination, authority, program and exact ordering fields. It deliberately does not assume the account's token balance was zero, does not infer the account's mint from the mint-scoped scan alone, and does not change any ledger balance. Closure rows require a prior baseline or initialization account-to-mint binding before they can be applied.

This is still not a complete holder ledger: token-account lifecycle reconciliation, token-2022 extensions/withheld fees, pre/post transaction balance reconciliation, archive/parser completeness and full account enumeration remain unresolved. No live Helius scan or trading replay was performed.

## Follow-up: complete token-program instruction inventory

Added `analysis/inventory-holder-token-instructions.mjs`. For every bounded-scan-complete mint, it inventories every SPL Token and Token-2022 instruction in Helius's flat parsed instruction tape, retaining exact transaction, top-level and inner indices, decoded payload, and raw fallback fields. It explicitly highlights undecoded instructions and instructions outside the currently understood balance/lifecycle set. This is designed to expose minting, burning, native sync, lifecycle and future Token-2022 operations before attempting balance replay.

The inventory is a coverage diagnostic, not a ledger. Unknown instructions, missing ordering, Token-2022 extensions and incomplete archive/parser evidence remain blockers. It does not infer balances or circulating supply.

## Validation

- Collector validation run `53202018138`: success (closure decoder and scan changes).
- Real-world replay evidence validation run `53202009649`: success.
- Full eligibility gate run `53202029669`: success.
- Causal USD volume run `53202029672`: success.
- Collector validation run `53202029678`: success.
- Real-world replay evidence validation run `53202029663`: success.
- Closure decoder validation run `53202025138`: success.
- Collector validation run `53202025176`: success.

## Follow-up: explicit mint and burn evidence

Added `analysis/decode-holder-token-supply-mutations.mjs` to decode SPL Token and Token-2022 `mint_to`, `mint_to_checked`, `burn` and `burn_checked` instructions. It requires the instruction's named mint to equal the mint-scoped scan, extracts exact integer raw amounts as strings, records the target token account and authority, and preserves transaction/CPI ordering. Unknown or malformed payloads are not converted into supply changes.

These events are essential before any balance replay: transfers alone cannot explain balance changes when tokens are minted or burned. The decoder remains evidence-only and does not update balances. Token-2022 transfer fees/extensions, account-owner authority changes, unsupported instructions, closure reconciliation and provider completeness remain blockers.

## Latest validation checkpoint

- Token-program instruction inventory / real-world replay evidence validation run `53202181786`: success.
- Full eligibility gate validation run `53202181747`: success.
- Collector validation run `53202181860`: success.
- Causal USD volume validation run `53202181793`: success.
- Additional collector validation run `53202178595` for the latest mint/burn decoder: success.

The closure decoder, token-instruction inventory and mint/burn decoder passed both their dedicated evidence tests and the collector syntax/reconstruction validation path. These are code/fixture validations only; they do not mean a live Helius scan or holder ledger replay has run.

## Deterministic known-account balance replay (conditional)

Added `analysis/holder_known_account_balance_replay.py`. It starts from the pre-decision baseline snapshot, then replays decoded legacy SPL Token account initializations, transfers, mint/burn mutations and closures in slot, transaction-index, outer-instruction and inner-instruction order. Raw amounts remain arbitrary-precision integers. Legacy transfers require both source and destination to be bound to baseline or decoded initialized accounts. Underflow, duplicate conflicts, missing event decodes, unsupported instructions, non-legacy programs, invalid baseline mint binding and nonzero close balances block the mint and withhold the resulting balance totals.

This deliberately does not replay Token-2022. It does not claim the bounded scan proves archive completeness, and it never upgrades account-universe completeness, beneficial ownership, circulating supply or the production distribution gate. Output is explicitly labelled `conditional_known_token_account_balance_reconstruction`.

Tests cover transfer arithmetic, post-snapshot initialization, underflow, unknown instructions, Token-2022 blocking, duplicate conflicts, nonzero close and incomplete scan blocking. This is a first conservative ledger layer, not a production-grade full-holder ledger.

## Replay validation correction

The first known-account replay test run (`53269650332`) exposed a fail-closed handling bug: an unsupported instruction name such as `set_authority` raised a KeyError while selecting a decoder, instead of returning a blocked audit result. The dispatcher now explicitly detects instruction names outside its supported decoder map and records `unsupported_or_undecoded_token_instruction`. It does not attempt a balance update.

The validation workflow is being rerun after this correction. Until the rerun passes, the deterministic replay layer should be treated as implemented but not yet validated.

## Conditional replay validation checkpoint

- Initial test run `53269650332` failed on an unsupported-instruction KeyError; fixed by explicitly returning a blocked result for unknown instruction names.
- Corrected replay validation run `53269705424`: success.
- Collector validation run `53269705350`: success, including the holder replay module's unit tests.
- Additional integrity checks now compare every decoded event's slot, transaction index, token program and instruction name against the preserved instruction inventory, reject orphan decoded events, and require a baseline timestamp no later than the actual decision timestamp.
- The extra regression tests and explicit bytecode compilation check are being added and rerun. No live scan has been executed.

The next validation attempt exposed a syntax issue in the added timestamp-boundary check (an `elif` followed a completed `else`). This was corrected, and the replay fixtures now include explicit timezone-aware baseline and decision timestamps. The workflow is being rerun against these exact fixes; earlier passing replay tests predate this last integrity hardening and are not used as validation for it.

## Final deterministic replay validation

After fixing the unsupported-instruction dispatch and the timestamp-boundary syntax/fixture issues:

- Replay evidence validation `53269822322`: success (includes 11 replay regression tests).
- Collector validation `53269822353`: success.
- Replay evidence validation after final workflow test integration `53269829851`: success.
- Collector validation after final test integration `53269829859`: success.

The test suite now checks exact transfer arithmetic, post-snapshot account initialization, underflow, unknown instruction blocking, Token-2022 blocking, duplicate conflicts, nonzero closure blocking, incomplete scans, future baseline exclusion, decoded-event metadata mismatch and orphan decoded events.

A final workflow adjustment separates balance replay from the non-empty transaction decoder loop. This ensures a mint with a valid baseline snapshot but zero post-snapshot token transactions still receives an explicit replay audit row rather than silently producing no output. The replay will still be blocked if the scan audit is missing or incomplete.

## Independent transaction pre/post token-balance reconciliation

The mint-scoped Parsed Events Scan preserves matching signatures. Because the Scan request reference does not explicitly document a raw-transaction option, the collector then calls the documented Parse Transactions endpoint in batches of up to 100 signatures with `rawTransaction: "json"`. It maps returned raw payloads back by exact signature; missing payloads remain unavailable. The reconciliation reads `meta.preTokenBalances`, `meta.postTokenBalances`, and transaction account keys. Parsed Events documentation confirms the Parse Transactions raw payload option and the pre/post metadata structure: https://helius.mintlify.app/docs/parsed-events/parsed-response.

Added `analysis/holder_transaction_balance_reconciliation.py`. For each successful scanned transaction it calculates the net balance delta per token account from transaction metadata, then compares those values with the aggregate deltas implied by decoded initialization, transfer, mint/burn and closure instructions. Differences are emitted per account without rounding or auto-correction. Missing raw metadata is unavailable; unsupported decoded mutations block; discrepancies remain mismatches.

This can expose transfer-fee or otherwise unmodelled behavior where instruction amounts differ from actual account deltas. It does not prove complete holder coverage or historical account state. Token-2022 balance replay remains unsupported and blocked.

Regression fixtures cover exact match, unmodelled fee delta, missing raw payload, unsupported instruction, incomplete-scan exclusion and mint/burn/initialization changes. No live Helius collection was performed by this code change.

The raw metadata fetch is separately audited in `raw_transaction_metadata_audit` (requested signatures, batch count, returned payloads, missing payloads and request errors). This extra Parse Transactions call costs 10 Helius credits per batch according to the current documentation; it is deliberately visible rather than hidden. A missing raw payload does not invalidate the historical scan itself, but its transaction reconciliation status is unavailable and cannot be counted as a match.

### Validation checkpoint for transaction-balance reconciliation

- The first transaction-balance regression run failed because its synthetic fixture omitted the explicit `mint_to_checked` event that explained the destination account's +15 raw balance delta. The reconciliation correctly reported a mismatch. The fixture was corrected; it now models initialization, a burn and a mint as three distinct instructions.
- Reconciliation and full collector/evidence validation after the corrected fixture: `53270284070` and `53270284079`, both success.
- Follow-up real-world replay evidence validation after the IDL `owner_or_delegate` alias test: `53270305311`, success.
- Collector validation `53270305309` was still running when this report update was prepared.
- The transfer decoder now recognizes Helius's documented IDL account name `owner_or_delegate` in addition to authority/owner aliases. Without this, a valid standard Token Program transfer could have been left undecoded.

The reconciler now also requires a one-to-one match between every token-program instruction in the transaction inventory and a decoded event. Unknown instructions, missing decoded events, duplicate decodes, and orphan decoded events block the transaction audit rather than being silently omitted.


## Account-owner authority changes and reconciliation gate

Added `analysis/decode-holder-account-authority-changes.mjs`. It recognizes only SPL Token / Token-2022 `set_authority` instructions whose decoded authority type is explicitly `accountOwner`. It requires one named token account, one named current authority, and a non-empty new authority. Other authority types, missing fields and ambiguous account roles are not decoded.

The known-account replay now includes these owner changes in exact slot, transaction, outer-instruction and inner-instruction order. A change is applied only when the token account is already bound to the mint, active, and its reconstructed current owner equals the instruction's current authority. The new owner then replaces the prior owner for subsequent holder aggregation. Unknown authority types and current-owner mismatches block the mint.

The independent transaction reconciler now validates owner transitions against the raw transaction's `preTokenBalances[].owner` and `postTokenBalances[].owner` fields for the affected account. It checks each transition in instruction order and requires the final post-transaction owner to match. If owner metadata is absent for the changed account, reconciliation is unavailable; an observed owner mismatch is blocked. Missing owner metadata on unrelated accounts does not block the check.

The known-account replay is now gated by the independent transaction reconciliation:
- The scan audit must contain a valid `matched_transactions` count.
- The number of reconciliation rows must equal that count.
- Each transaction signature must be present and unique.
- Every transaction must have status `match`; unavailable raw metadata, unsupported instructions, missing decodes and pre/post mismatches block the mint.
- The workflow passes the reconciliation output and decoded authority-change output into the replay.

This is still only a conditional legacy SPL known-account ledger. Token-2022 remains blocked by the replay. No beneficial ownership, complete holder universe, or circulating supply is inferred. A bounded Helius history scan is not proof of complete account enumeration or archive/parser completeness. No live Helius scan or trading replay was performed.

### Authority and reconciliation validation

- Owner-authority decoder fixture tests pass in collector validation run `53278078179`.
- The first integrated owner metadata tests exposed an overly broad fixture assumption: the checker required owner metadata for unrelated token accounts as well as the changed account. The check was narrowed to require owner metadata only for accounts whose authority changed.
- Collector validation after that correction: `53278132177`, success.
- Real-world replay evidence validation after the owner-metadata scope correction: `53278132057`, success (24 focused holder replay/reconciliation tests and syntax checks).


## Raw transaction identity binding

The independent reconciler now verifies that each Parse Transactions raw payload belongs to the exact scanned transaction before reading its balance metadata:
- The raw transaction's first signature must equal the signature from the mint-scoped scan.
- Its slot must equal the slot from that scan.
- Missing or conflicting identity is marked unavailable and blocks the holder replay.

Added regression fixtures for signature mismatch and slot mismatch. The first validation attempt used synthetic raw payloads without these identity fields and correctly failed closed; the fixtures were updated to model the documented raw getTransaction envelope. The corrected real-world replay evidence validation run `53278252102` and collector validation run `53278252059` both passed, including the identity-binding tests.


The raw pre/post balance parser also rejects duplicate account-index rows within either token-balance list rather than summing them. Added a regression fixture for duplicate indices. The resulting validation runs `53278313576` (real-world replay evidence) and `53278313533` (collector) both passed.


## Raw metadata retrieval resilience

The Parse Transactions batch fetch now retries transient HTTP 429/5xx and network/timeout failures with bounded exponential backoff (up to five attempts per batch). It records retry count, batch errors, missing signatures, duplicate signatures, unexpected signatures and conflicting duplicate payloads. Identical duplicates are audited and deduplicated; conflicting payloads for one signature are discarded so that transaction reconciliation reports them unavailable rather than selecting one arbitrarily. Responses containing signatures not requested in that batch are ignored and recorded.

Added regression tests for a transient 503 followed by success, conflicting duplicate payloads, and unexpected signatures. An initial test-file newline formatting error was fixed; the corrected collector validation run `53278429160` and real-world replay evidence validation run `53278429101` both passed.


## Independent post-decision holder inventory reconciliation

The collector now requests a second mint-scoped `getProgramAccounts` inventory for each first-stage-admitted launch. This snapshot is requested at the launch filter decision boundary and uses the decision's last-delivered slot as `minContextSlot`. Its returned RPC context slot is recorded separately; it is **not** treated as an exact decision-time snapshot, because the RPC may return a later bank state.

The bounded Parsed Events scan now runs from the initial launch inventory's context slot + 1 through the second inventory's returned context slot. A missing, incoherent, or pre-baseline second snapshot prevents the scan from being considered complete for holder replay.

The deterministic legacy SPL replay then compares:
- The complete set of active reconstructed token accounts against the second RPC inventory's legacy SPL account set.
- Every account's raw integer token balance.
- Every account's token-account owner.

Any account-set, balance or owner mismatch blocks the reconstructed holder totals. The replay report records the later snapshot slot, number of accounts, and explicit independent-snapshot reconciliation status.

This is stronger than checking individual transaction deltas alone: it compares the final reconstructed ledger against a separate mint-wide account inventory. It still does **not** prove the RPC's `getProgramAccounts` response was complete, does not establish beneficial ownership, and does not calculate circulating supply. It is a reconciliation against the provider-returned snapshot, not a claim of complete holder enumeration.

Validation of the new path passed:
- Collector syntax and reconstruction validation run `53283366905`: success.
- Real-world replay evidence validation run `53283366924`: success.
- Holder-history scan bound and replay validation runs `53283357865` and `53283343446`: success.
- Parsed collector validation run `53283314421`: success for the minimum-context-slot snapshot capture and regression fixture.

These are code and fixture checks. No live Helius collection has been run, so there are no real-world snapshot reconciliation counts yet.


## Snapshot capture completion and shutdown safety

Holder inventory RPC calls now have a 15-second timeout. Both the launch-baseline inventory and post-decision reconciliation inventory are tracked as pending collector tasks. Shutdown waits for those tasks to settle before ending JSONL streams, so a late RPC result cannot be silently lost because the output stream was already closed.

The latest validation after this change passed:
- Collector validation `53283455137`: success.
- Parsed collector validation `53283455136`: success.
- Real-world replay evidence validation `53283455092`: success.

No live collection was triggered by these validation workflows.


## Independent inventory reconciliation hardening — 2027-01-02

A follow-up review found that the prior comparison could silently treat a missing `accounts` field as an empty inventory and skip rows tagged as Token-2022. That could produce a false account-set match in an empty or mixed-program response.

The replay now fails closed unless:
- the final snapshot explicitly contains an `accounts` array;
- both legacy SPL and Token-2022 program scan metadata are present;
- each program reports `getProgramAccounts`, the same context slot as the coherent snapshot, and a non-negative returned count;
- per-program returned counts exactly match the raw rows preserved in the snapshot;
- every final row is explicitly classified as legacy SPL or Token-2022;
- no non-legacy account row is silently discarded by the legacy-only replay;
- decoded legacy rows still pass program-owner and mint-byte checks, with duplicate account addresses rejected.

Regression tests cover missing account arrays, non-legacy rows, and per-program count mismatches. The existing success fixtures now include both program scan records.

This is an integrity hardening step, not an account-universe completeness proof. Even matching counts and a second RPC snapshot cannot independently establish that the provider returned every token account. The result remains conditional known-account reconciliation only; beneficial ownership, circulating supply, and production distribution eligibility remain UNKNOWN/BLOCKED.

Commits:
- Replay hardening: `a99b720bbd4ff5eb2b5143dea562079db8d07599`
- Regression tests: `65863c425af4f750c8eb2123da756d534456980e`

The validation workflow has not yet returned a run for the latest test commit at the time of this report update. No live Helius collection or new strategy replay was performed.


## Raw holder snapshot integrity hardening — 2027-01-02

A second review tightened the trust boundary around raw account rows.

The replay now recomputes SHA-256 over each final snapshot account's decoded base64 bytes and requires the recorded digest and byte length to match. Token-account data shorter than the legacy SPL base layout is rejected before decoding. A tampered or truncated row blocks reconciliation.

The collector now rejects malformed `getProgramAccounts` rows before writing a captured snapshot:
- account address must be present;
- account owner must equal the token program queried;
- account data must explicitly use base64 encoding and pass canonical base64 validation;
- decoded data must be non-empty;
- duplicate account addresses across the two program responses are rejected;
- byte length and SHA-256 are calculated from the exact stored bytes.

Regression coverage includes malformed program-owner and encoding responses, plus a replay fixture with a corrupted data hash.

Commits:
- Replay raw-byte verification: `e371431b5140e98a3241daa9fede3fc67624c6e8`
- Replay hash regression test: `376871177050071995cf5afd9331c520d020dc49`
- Collector row validation: `a2938aa0cee8f5d91cedc7e4dcdc22f14d7400d5`
- Collector malformed-row tests: `9b6eb2bce8f031abc314636ea2573e9c223f8799`

GitHub Actions has not returned a validation run for these newest commits yet. No test pass is claimed here. No live Helius collection, holder-history scan, or strategy replay was performed.

These checks validate consistency of returned bytes, not provider enumeration completeness. The holder-universe and production distribution gates remain UNKNOWN/BLOCKED.


## Validation result correction — 2027-01-02

The first full-repository validation after adding hash verification failed because its test fixtures had not yet been updated to include the newly required `data_sha256` field. The failure was in the fixtures, not a production replay result. The fixtures were updated to compute the digest from their exact raw account bytes, and a tampered-hash regression test was added.

Final validation after the fixture correction:
- `53285479983` — Validate collector / full repository validation: SUCCESS (head `7fb2d5580da205b832b537e9be2a05bd94a19b71`). This includes the full Python unit test suite and collector tests.
- `53285468253` — Validate real-world replay evidence: SUCCESS (head `9b6eb2bce8f031abc314636ea2573e9c223f8799`).

The earlier failed run `53285429958` is superseded by the successful full validation above. No live collection or strategy replay was performed.


## Independent Helius DAS holder inventory audit — 2027-01-02

Added `collector/das-token-account-inventory.mjs` as a second mint-scoped inventory path using Helius DAS `getTokenAccounts`. The collector uses documented page-based pagination (up to 1,000 rows per page), requests zero-balance accounts, rotates configured Helius API keys between page attempts, retries bounded transient failures, and records the DAS `last_indexed_slot`, reported total, page count, retry count and exact raw balances. Every page must retain the same reported total and index watermark. Duplicate addresses, wrong mint, malformed amounts, inconsistent page metadata, empty premature pages and page-limit exhaustion leave the inventory UNKNOWN.

The collector writes a compact audit JSONL and separate per-account JSONL so large inventories are not duplicated in the audit file. It is invoked only for first-stage-admitted launches, alongside the existing post-decision RPC inventory capture.

Added `analysis/compare_das_rpc_holder_inventories.py`. It always reports address-set differences diagnostically. It compares raw balances and decoded token-account owner authorities only when DAS `last_indexed_slot` exactly equals the coherent RPC `getProgramAccounts` context slot. If slots differ, it explicitly reports `not_slot_aligned_diagnostic_only` and does not treat account or balance differences as state mismatches. A slot-aligned match is still only agreement between two provider-returned views.

**Important limitation:** Helius documents `last_indexed_slot` as an indexing watermark, not as a bank-pinned atomic snapshot. Therefore even a full page-count match and a slot-aligned comparison do not prove either enumeration is complete, do not establish beneficial ownership, and do not calculate circulating supply. The production holder/security gate remains UNKNOWN until independent enumeration and ownership evidence exist.

Regression coverage includes multi-page pagination, zero-balance inclusion, inconsistent index slots, premature empty pages, duplicate addresses, wrong mint, malformed raw amounts, page-limit exhaustion, transient retry/key rotation, slot mismatch diagnostic-only behavior, exact slot-aligned balance match, balance mismatch and invalid RPC program counts.

Helius API references:
- https://helius.mintlify.app/docs/api-reference/das/gettokenaccounts
- https://helius.mintlify.app/docs/das/pagination

No live Helius DAS request or collection workflow was run as part of this code change. No new production-eligible mint, holder-completeness result, or strategy replay is claimed.


### DAS inventory validation and correction log

The first DAS collector fixture run failed because the synthetic response helper accidentally nested a `result` object. After correcting the response envelope, a second run exposed a separate fixture mismatch: the mocked response page size was 2 while the collector correctly requested its default of 1,000. The tests now explicitly request a page size of 2. These were test-fixture defects; neither failure was a live DAS response.

The later owner-reconciliation extension initially exposed a Python syntax error in the generated mismatch record. It was corrected, and the final validation runs passed:
- `53287414213` — Parsed Collector validation: SUCCESS (DAS collector tests included).
- `53287414144` — Real-world replay evidence validation: SUCCESS (DAS collector and comparator tests included).
- `53287414117` — Full collector validation: SUCCESS (repository Python unit tests and DAS tests included).
- `53287554148` — Real-world replay evidence validation after owner comparison: SUCCESS.
- `53287554134` — Full collector validation after owner comparison: SUCCESS.

The final comparator checks both raw token-account amount and token-account owner authority on slot-aligned rows. Slot-mismatched DAS/RPC views remain diagnostic only. Earlier failed validation runs are superseded by the successful runs above.

No collection workflow was dispatched. The new DAS output files have not yet been populated with real mint inventories; there are no observed DAS/RPC agreement rates or newly eligible mints.
