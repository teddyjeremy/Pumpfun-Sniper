# Bounded PumpSwap LP detail fixture — 2026-12-28

## Purpose

The one-request LP-holder scan found five Token-2022 token accounts. Four had zero balance; one held the full observed current LP mint supply. All five had account space 170 bytes, while the scan returned only the 165-byte common base. A second bounded read fetches the full five token accounts, the single nonzero authority account and the LP mint.

## Hard limits

- One Helius `getMultipleAccounts` request maximum.
- Exactly seven fixed accounts: five previously enumerated LP token accounts, their one nonzero token authority account, and the LP mint.
- Finalized commitment, no retries, pagination or key rotation.
- No new account scan and no trade collection.

## Purpose of the full bytes

The five-byte Token-2022 extension suffix is now available. The decoder supports the common ImmutableOwner extension (type 7, zero-length payload); unknown account extension types remain partial/unknown. The authority account is recorded with owner program, lamports, executable flag and data size, but a system-owned non-executable account can still be either an ordinary wallet or a PDA. It cannot be labelled a wallet or locker from account metadata alone.

The LP mint is included again so its supply and authority can be compared at the same context slot as the full token-account balances.

## Limits

This fixture still does not prove beneficial ownership, identify a locker without program-specific evidence, or establish that remaining LP tokens are withdrawable. It does not submit transactions or test a sell.
