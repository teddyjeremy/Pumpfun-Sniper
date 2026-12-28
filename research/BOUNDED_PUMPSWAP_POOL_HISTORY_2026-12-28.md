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
