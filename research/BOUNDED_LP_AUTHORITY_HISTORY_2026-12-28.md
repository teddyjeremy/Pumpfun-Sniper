# Bounded LP authority history request — 2026-12-28

## Purpose

The only nonzero LP token account is controlled by token authority `6CZgQJMuaWmwS4GehwFTVDkTSYodBbTHEUDCxvJQyD3u`. Its account metadata shows System Program ownership, no executable code and no data. This cannot distinguish an ordinary wallet from a program-derived address.

## Hard limits

- One Helius `getTransactionsForAddress` request maximum.
- One authority address only.
- Full transaction detail, newest first, up to 100 successful transactions.
- Include token-account activity; do not paginate.
- No retries or key rotation.

Helius documents `getTransactionsForAddress` as a single-call method that can return full transaction data, including associated token-account activity, with a maximum of 1,000 full transactions per call. This request deliberately limits the result to 100. See https://www.helius.dev/docs/rpc/gettransactionsforaddress.

## What it can establish

If the authority appears as a transaction signer, that is evidence it can sign directly with a key. The returned full transactions also let us inspect program IDs and instructions touching the authority. If it never appears as a signer in this bounded 100-transaction window, that does not prove it is a PDA or a locker; older transactions may exist, and the account may be a wallet that has not signed recently.

## Limits

No transaction is submitted. This does not reveal beneficial ownership or prove a locker unless the corresponding program, PDA derivation and lock state are identified and verified.
