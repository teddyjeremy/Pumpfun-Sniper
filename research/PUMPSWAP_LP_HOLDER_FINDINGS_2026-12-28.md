# PumpSwap LP holder and authority findings — 2026-12-28

## Snapshot provenance

- LP mint: `6dpnPD6UWDw5hbJEuPQwnCCMba1JYwHANKuL6GQ6otAH`.
- Pool: `GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J`.
- Initial Token-2022 `getProgramAccounts` scan: run `52276538207`, artifact ID `18041494086`, finalized slot `486964144`, one RPC request.
- Full token-account and authority snapshot: run `52276886177`, artifact ID `18040304729`, finalized slot `486964756`, one `getMultipleAccounts` request for seven fixed accounts.
- Bounded authority transaction history: run `52277198926`, artifact ID `18041579597`, one `getTransactionsForAddress` request, newest 100 successful transactions, no pagination.
- Corrected offline signer/program summary: run `52277393356`, artifact ID `18043475275`. No additional RPC request was made to correct the summary parser.

## LP token-account reconciliation

The Token-2022 mint scan found five token accounts. The full seven-account snapshot then retrieved all five token accounts, the nonzero authority account and the LP mint in the same finalized context slot.

| Measure | Result |
|---|---:|
| Token accounts | 5 |
| Nonzero token accounts | 1 |
| Zero-balance token accounts | 4 |
| Sum of all token-account balances | 919,287,139 raw |
| LP mint supply at the same slot | 919,287,139 raw |
| Unreconciled balance | 0 |

The five token accounts are:

| Token account | Authority | Balance (raw) |
|---|---|---:|
| `727mxvo5vjs9iZNoC2CpUxqC4Kdgipv4RnCu5bzKFkr1` | `241MmS5nJmiXUKDJpVbA8TU3gha6j1rgCXe3z9rkPT6j` | 0 |
| `BFMHgnfMvKTzLoFZ6SsQV3HtDVAKu1MXmvGAw7RKdt6Y` | `8vSWiiumWPf9Uum5P6wJ2nhnnMHDYbFFyqTyMEc765x6` | 0 |
| `DMnguEibWMTkeLwWW2xef7pAmbwMPfxTSy2BrBddqwm2` | `4mfejFGRr7YnN18Pyk6cnEE1DcngMQpuVmLLNE2gQVzw` | 0 |
| `ELsZUahaKiaF7EDYHfqYqSKiRMbgVBCcMbhjExJ8uBRy` | `6CZgQJMuaWmwS4GehwFTVDkTSYodBbTHEUDCxvJQyD3u` | 919,287,139 |
| `GSFCnhyZNdtnMvh1jvs9xyPrSi2UdFRQCtuHtwZja2UH` | `D49NPd1pyXwzqcKRCpsfn5aono6AUasbqdurvvna5YVE` | 0 |

All five accounts have 170-byte Token-2022 account layouts and contain extension type 7, `ImmutableOwner`, with a zero-length payload. The full-byte decoder confirms the extension. `ImmutableOwner` prevents changing the token-account owner authority; it does not itself freeze the balance or prevent the authority from transferring tokens.

The one nonzero account is initialized and has no delegate and no close authority. Its authority holds the entire outstanding LP mint supply. The other four accounts currently hold zero.

## Authority account and transaction history

The authority account `6CZgQJMuaWmwS4GehwFTVDkTSYodBbTHEUDCxvJQyD3u` is:
- owned by the System Program;
- non-executable;
- zero data bytes;
- funded with 7,888,536 lamports at the detail snapshot.

That account metadata alone could not distinguish a wallet from a PDA. The bounded transaction history resolves the key question: in **22 of the 100 returned transactions**, this address appears in a required transaction-signature position. It appears as an account key in 99 of the 100.

A PDA cannot supply a transaction-level signature. The 22 signer appearances establish that this address has direct key-based signing capability. The history includes System Program, Compute Budget, SPL Token, Token-2022, Associated Token, Jupiter and multiple AMM program interactions. It does not look like a program-owned locker authority.

The returned 100-transaction window spans slots 346,106,605 through 435,724,931 (2025-06-11 through 2026-07-28 UTC). Helius indicated more history exists; no pagination was performed. This is sufficient to establish key-based signing capability, but not beneficial identity.

## Comparison with Pool::lp_supply

The linked Pool account recorded `lp_supply=4,194,352,106,721` raw units, while current LP mint supply and all token-account balances reconcile to `919,287,139` raw units. The gap is 4,193,432,819,582 raw units, approximately 99.9781% of the recorded pool supply.

Pump.fun's PumpSwap documentation states that `Pool::lp_supply` is the recorded supply before direct LP-token burns and can remain unchanged when LP tokens are burnt directly. The large gap is consistent with extensive LP-token burning. The current outstanding supply is entirely in one key-controlled token account.

The earliest pool transaction page now proves a same-transaction Pump.fun `Migrate`, PumpSwap `CreatePool`, Token-2022 `MintTo` and equal-amount `Burn` for 4,193,388,284,700 raw LP units. The remaining 44,534,882 raw-unit residual is not attributed. Beneficial identity of the signing key remains unknown.

## Classification

- **PDA/locker authority:** not supported; the authority signed 22 ordinary transactions.
- **Program-owned locker account:** not supported; the authority account is System Program-owned and non-executable, and no locker program has been identified.
- **Key-controlled wallet authority:** supported by 22 required-signature appearances.
- **LP balance locked by Token-2022 extension:** not supported; only `ImmutableOwner` is present, which does not block transfers.
- **LP balance in a key-controlled account:** supported; one initialized token account holds all current LP mint supply, with no delegate or close authority.
- **Beneficial owner identity:** unknown.
- **Transferability:** strongly indicated by the token account and mint state, but no transfer simulation or transaction was performed.

Do not label this LP as time-locked. Current evidence indicates the remaining LP is held by a key-controlled wallet rather than a detected locker. It is not a proof of who owns that key.

## What remains

1. Attribute the residual 44,534,882 raw-unit difference through a bounded transaction-level analysis if it materially matters.
2. Keep beneficial ownership unknown unless supported by explicit on-chain attribution.
3. Do not send a transfer, burn, withdraw or sell transaction as part of this research.
