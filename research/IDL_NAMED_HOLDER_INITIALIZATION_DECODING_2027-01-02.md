# IDL-Named Holder Account Initialization Decoding — 2027-01-02

## Objective

The bounded mint-history scan previously preserved account initialization instructions but did not interpret generic account arrays. Helius Parsed Events documents a decoded instruction structure with `decoded.accounts[]` entries carrying named `name` and `pubkey` fields, and `decoded.args` for instruction arguments. The adapter now uses those named fields rather than positional account guesses.

Reference: https://helius.mintlify.app/docs/parsed-events/quickstart

## Implementation

Added `analysis/decode-holder-account-initializations.mjs`.

It accepts only:
- Legacy SPL Token or Token-2022 program IDs.
- `initialize_account`, `initialize_account2`, or `initialize_account3`.
- An IDL-decoded accounts array with exactly one unambiguous named token account, mint, and owner.
- For `initialize_account2/3`, owner may come from the decoded instruction argument when not present as a named account.

Each accepted row preserves mint, token account, token owner, token program, signature, slot, transaction index, top-level instruction index, inner instruction index, instruction name and source. Rows are marked balance-replay-usable only when chain slot, transaction index, instruction index and inner-instruction nullability are structurally present.

Unknown names, missing decoded data, conflicting duplicate role names, unsupported program IDs, and ambiguous fields are excluded rather than guessed.

## Important scope boundary

This is evidence of an explicit SPL Token account initialization instruction, not yet a complete holder ledger:
- Associated Token Program create/create_idempotent instructions are not treated as initialization proof by themselves. A subsequent step must reconcile them with the inner Token Program initialization and exact ATA derivation.
- This adapter does not initialize or replay balances.
- Helius `tokenTransfers[]` rows do not carry instruction indexes in the documented response shape. Transfer ordering within a transaction must therefore be independently matched to decoded transfer instructions before replay.
- Token account close/recreate handling, Token-2022 extensions, transfer-fee withheld amounts, and account state reconciliation remain outstanding.
- Provider history scan completion is not independent proof of archive/parser completeness.
- Beneficial ownership, circulating supply, and inventory completeness remain UNKNOWN.

No real-world history scan or strategy replay was run. This is a schema-aware decoder and fixture test only.

## Validation follow-up

The first automated validation attempt exposed a test import path typo (underscore versus hyphen in the module filename). The test import was corrected in commit `bc6b0ad0d2c81be87ab0b8cad381f7e5142a546a`. The earlier failed runs predate that correction and are not treated as validation of the corrected code. A fresh push validation is pending.
