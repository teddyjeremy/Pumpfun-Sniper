# PumpSwap linked fixture findings — 2026-12-28

## Snapshot provenance

- Source: Pump.fun's official PumpSwap program documentation example Pool account: `GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J`.
- First linked-account capture: workflow run `52275844109`, artifact ID `18040234171`, finalized slot `486962913`; one `getMultipleAccounts` request, six accounts.
- Curve-linked capture: workflow run `52276169941`, artifact ID `18040398833`, finalized slot `486963528`; one `getMultipleAccounts` request, seven accounts.
- The second batch derives the Pump.fun bonding-curve PDA from `["bonding-curve", base_mint]` using the Pump program ID, then fetches it with the pool and five linked accounts in one call.
- No trade-history collection, wallet-history backfill, Session 6 access, signing or trading.

## Structural linkage

| Field | Observed value |
|---|---|
| PumpSwap pool | `GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J` |
| Pump.fun base mint | `7LSsEoJGhLeZzGvDofTdNg7M3JttxQqGWNLo6vWMpump` |
| Derived bonding curve | `3MUkKMbuornHohtAtzrToSzqkj1gEEhQqYVz8sZnmQg1` |
| Pool index | 0 |
| Curve complete | true |
| Curve creator | `5L5k7gtNLbeXdzpvNrFshg1E1id1ceUDfc6vPUTxp98q` |
| Pool coin_creator | `5L5k7gtNLbeXdzpvNrFshg1E1id1ceUDfc6vPUTxp98q` |
| Curve quote mint | System/default SOL sentinel |
| Pool quote mint | Wrapped SOL `So11111111111111111111111111111111111111112` |

The base mint matches, the curve is complete, the Pool index is 0, and `Pool::coin_creator` exactly matches the Pump.fun curve creator. The curve's default SOL quote sentinel becoming wrapped SOL in PumpSwap is consistent with the canonical migration path. Pump.fun's PumpSwap documentation states that the canonical migration uses pool index 0.

The earliest pool-history page has now captured the successful migration transaction. It contains Pump.fun `Migrate`, PumpSwap `CreatePool`, and Token-2022 `MintTo` and `Burn` instructions for the same LP mint and exact same amount. This is transaction-level proof; see `research/PUMPSWAP_MIGRATION_LP_BURN_PROOF_2026-12-28.md`.

## LP supply and disposition

| Field | Raw value | Human-scale value |
|---|---:|---:|
| Pool recorded `lp_supply` | 4,194,352,106,721 | 4,194.352106721 LP |
| Current LP mint supply | 919,287,139 | 0.919287139 LP |
| Difference | 4,193,432,919,582 | 4,193.432819582 LP |
| Difference / recorded supply | 99.9780827% | — |

The LP mint is Token-2022. Its mint authority is the PumpSwap pool PDA; its freeze authority is absent. Pump.fun's documentation explicitly distinguishes the Pool's recorded `lp_supply` from current LP mint supply: the Pool field can remain at the original value after direct LP-token burns. The observed gap is therefore consistent with substantial direct LP-token burning.

It does **not** identify which instruction or actor burned those tokens, prove that the original migration LP tokens were the tokens burned, or reveal who controls the remaining 0.919287139 LP. The remaining supply must be mapped to its token accounts and authorities before describing the pool's outstanding LP as locked, unlocked or held by a particular party.

## Vaults and quote calculation

- Base vault: `5jMpkf4JF4noHftLgNKyPNh6roVfPSGSjuEk3U4eLKRa`, initialized, authority is the Pool PDA, amount `676050302841300` raw base units. Base mint has 6 decimals, so this is 676,050,302.8413 base tokens.
- Quote vault: `43DVcZR4kQFjh4Xm2i3DcneRxNjZp7HMud8yDrJWrDr8`, initialized, authority is the Pool PDA, amount `122521092389` raw wrapped-SOL units.
- `virtual_quote_reserves` decoded as signed i128 `-140358` raw units.
- Pinned PumpSwap IDL fields: `protocol_fees=0` and `creator_fees=140358` raw units.
- The 300-byte Pool account matches the 287-byte pinned IDL through `creator_fees`; its final 13 bytes are all zero and remain unassigned.
- Effective quote reserves per the official PumpSwap formula are `122521092389 + (-140358) = 122520952031` raw units, or 122.520952031 WSOL.

Do not quote this pool from the raw quote-vault amount alone; use effective quote reserves. The observed negative virtual reserve is preserved as signed data, not clamped to zero.

## Account layout observation

The Pool account is 300 bytes. The pinned PumpSwap IDL layout is 287 bytes and includes `protocol_fees` and `creator_fees`; the final 13 bytes are preserved and all zero. The derived Pump.fun curve account is 150 bytes, shorter than the pinned 206-byte current IDL, so later fields remain unavailable. Do not assign semantics to those bytes until the current PumpSwap IDL/program version is pinned.

## Current interpretation

- The pool, LP mint, base/quote vaults, base/quote mints and derived bonding curve all existed at the finalized snapshot.
- Pool and curve linkage is structurally consistent with a canonical migration.
- The Pool's recorded LP supply greatly exceeds the current LP mint supply, consistent with extensive direct LP burns.
- Current outstanding LP token accounts have not yet been enumerated.
- No third-party locker is involved in this official example fixture, but remaining LP custody/authority is not yet known.
- No live sell simulation or route execution was performed.

This fixture does not certify the pool as safe or the token as profitable. The next bounded read should enumerate Token-2022 token accounts for the LP mint, then reconcile account balances to the current LP mint supply. See the official [PumpSwap program documentation](https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_SWAP_README.md), especially Pool layout, canonical index 0, `lp_supply` semantics and effective quote reserves.


The exact Pump/PumpSwap IDL pins and offsets are documented in `research/PROGRAM_IDL_DECODER_PIN_2026-12-28.md`.
