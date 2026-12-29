# Bounded PumpSwap LP-holder fixture — 2026-12-28

## Purpose

The documented PumpSwap example's Pool::lp_supply is much larger than its current LP Token-2022 mint supply. The linked snapshot suggests substantial direct LP-token burns, but the remaining LP supply has not yet been mapped to token accounts and authorities.

## Hard limits

- One Helius `getProgramAccounts` request maximum.
- One LP mint: `6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH`.
- Filter Token-2022 program accounts by the mint at byte offset 0.
- Finalized commitment; no retries, pagination or key rotation.
- Return at most 1,000 account records. If the response exceeds the ceiling, fail without pagination.
- Request only the first 165 bytes of each token account. The original account `space` is retained so accounts with Token-2022 extensions are marked partial.

## What it can establish

It enumerates token-account addresses, token authority, raw LP amount, account state, delegate and close authority from the common token-account base. The aggregate raw amount can be compared with the LP mint supply captured in the linked PumpSwap fixture. Different context slots must be acknowledged; this scan does not guarantee an atomic same-slot comparison with the prior LP mint snapshot.

An authority address is not proof of beneficial ownership. If it is a program PDA, the corresponding locker/program state must be decoded before labelling tokens locked. If account extension bytes were sliced off, those extensions remain unknown.

## No strategy or security verdict

This scan does not decide whether the remaining LP is locked, whether a wallet controls it, whether the pool is safe, or whether the token is profitable. It does not send transactions or perform a sell simulation.
