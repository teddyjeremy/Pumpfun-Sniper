# Bounded PumpSwap pool history request — 2026-12-28

## Purpose

The official PumpSwap example pool is structurally linked to a completed Pump.fun bonding curve: the base mint matches, the pool index is 0, and Pool::coin_creator matches the curve creator. This one-page history query seeks the earliest pool transactions to verify whether the pool was created by the Pump.fun migration instruction.

## Hard limits

- One Helius `getTransactionsForAddress` request maximum.
- Pool address only.
- Full transaction detail, ascending order, at most 100 successful transactions.
- No pagination, retries or key rotation.

## What it can establish

The earliest transaction may expose Pump.fun migration and PumpSwap pool-creation instructions in its top-level or inner instructions/logs. If the earliest 100 do not include pool creation, the result remains inconclusive; no pagination will be performed.

No transaction is submitted. This does not change the LP token account or pool.


## Capture result

- Workflow run: `52277681048`.
- Artifact ID: `18041398590`.
- One request returned the earliest 100 successful transactions; a pagination token was present and no further page was fetched.
- The successful migration transaction is signature `3xP4ZANkJexrT75PmWKEAA5bjhNnzJcK6JkV1pxwkHJZmMtt4KpB9tj3aw9fK6N7wRCCPGakkzYzhB76TRLXPGHN`, slot 330423899, 2025-03-31 17:27:39 UTC.
- Logs and inner instructions show Pump.fun `Migrate`, PumpSwap `CreatePool`, Token-2022 `MintTo` and Token-2022 `Burn`; the MintTo and Burn amounts are both 4,193,388,284,700 raw LP units for the same LP mint.
- This is transaction-level migration/burn evidence. Full reconciliation is documented in `research/PUMPSWAP_MIGRATION_LP_BURN_PROOF_2026-12-28.md`.
