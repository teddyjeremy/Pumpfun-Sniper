# Bounded PumpSwap fixture capture — 2026-12-28

## Purpose

The first eight-mint Run13 snapshot contained no completed/migrated curve and no PumpSwap pool. This separate fixture batch targets the example Pool account published in Pump.fun's official PumpSwap program documentation.

## Hard limits

- One Helius JSON-RPC request maximum.
- One `getMultipleAccounts` call at finalized commitment.
- Six accounts: documented Pool account, its documented LP mint, base and quote vaults, and base and quote mints.
- No retries, transaction scans, key rotation, or trade collection.
- Existing repository `HELIUS_API_KEY` secret only; never print or persist the key.

The capture is a separate batch. It does not expand or repeat the earlier eight-mint capture budget.

## Why all six accounts

The Pool account records the pool's base/quote mints, LP mint, vault addresses and recorded `lp_supply`. Pump.fun's documentation explicitly distinguishes `Pool::lp_supply` from current LP mint supply: it can remain at the original supply even when LP tokens have been burnt or locked. Therefore, current LP mint supply and the two vault token-account balances must be inspected separately. A pool record alone is not proof of LP burn or lock.

Official source: https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_SWAP_README.md (Pool account layout and `lp_supply` semantics).

## Decoder scope

The offline decoder verifies the PumpSwap program owner and Pool discriminator, parses the documented fields including optional appended values, and separately decodes the LP mint and token-account base balances. Token-2022 vault-account extensions remain partial/unknown unless semantically decoded.

## Limits

This is a current-state documentation example, not one of the eight Run13 launch mints. It does not establish historical state, a Pump.fun migration event, transaction-level LP burn provenance, a third-party locker, or sellability. If the sample's current LP supply and balances do not establish the intended disposition, a later targeted fixture must use a confirmed migrated Run13 token and its canonical pool.


## PumpSwap follow-up

A separate official PumpSwap example fixture and its derived Pump.fun curve were captured in two one-request batches. The second capture confirms the pool's base mint, index 0, complete curve and matching `coin_creator`. The earliest transaction history then verified the actual migration instruction and LP burn. See `research/PUMPSWAP_MIGRATION_LP_BURN_PROOF_2026-12-28.md`.
