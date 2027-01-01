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
