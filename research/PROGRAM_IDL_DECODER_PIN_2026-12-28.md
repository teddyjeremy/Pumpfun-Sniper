# Pinned Pump.fun and PumpSwap account IDLs — 2026-12-28

## Pin provenance

The decoder uses the public IDL files from `pump-fun/pump-public-docs`, pinned to repository commit:

`e244b35ba70864c029411e81ed1bbd4dee4d2926` (2026-11-27).

| Program | Program ID | IDL path | Git blob SHA |
|---|---|---|---|
| Pump.fun | `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P` | `idl/pump.json` | `62c20458667fe0f1e86bebb683ecb39984dd60b0` |
| PumpSwap | `pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA` | `idl/pump_amm.json` | `d907b16a91f035aeb3c3182bfa0972a91bf23a86` |

The lock manifest is `strategy/idl/pump-public-docs.lock.json`. Unit tests verify that the decoder's blob hashes and expected account lengths match this manifest.

## Pump.fun BondingCurve layout

Anchor discriminator: `17b7f83760d8ac60`.

Expected account length: 206 bytes including discriminator.

| Offset | Field | Type |
|---:|---|---|
| 8 | virtual_token_reserves | u64 |
| 16 | virtual_sol_reserves | u64 |
| 24 | real_token_reserves | u64 |
| 32 | real_sol_reserves | u64 |
| 40 | token_total_supply | u64 |
| 48 | complete | bool |
| 49 | creator | pubkey |
| 81 | is_mayhem_mode | bool |
| 82 | is_cashback_coin | bool |
| 83 | quote_mint | pubkey |
| 115 | creator_fee_bps | u64 |
| 123 | can_edit_creator_fee | bool |
| 124 | is_holder_reward | bool |
| 125 | creator_fee | u64 |
| 133 | protocol_fees | u64 |
| 141 | depth | u8 |
| 142 | initial_virtual_quote_reserves | u64 |
| 150 | post_complete_base_out | u64 |
| 158 | post_complete_quote_in | u64 |
| 166 | created_at_slot | u64 |
| 174 | tax_exempt_creator | pubkey |

The eight Run13 curve accounts are 206 bytes and now decode against this complete pinned layout. This resolves the former 81-byte unknown suffix for those records.

The separate official PumpSwap example's derived Pump.fun curve account is only 150 bytes. It decodes through `initial_virtual_quote_reserves`, but the remaining current-IDL fields are absent. It is marked partial; missing historical fields are not filled with assumed defaults.

## PumpSwap Pool layout

Anchor discriminator: `f19a6d0411b16dbc`.

Expected account length: 287 bytes including discriminator.

| Offset | Field | Type |
|---:|---|---|
| 8 | pool_bump | u8 |
| 9 | index | u16 |
| 11 | creator | pubkey |
| 43 | base_mint | pubkey |
| 75 | quote_mint | pubkey |
| 107 | lp_mint | pubkey |
| 139 | pool_base_token_account | pubkey |
| 171 | pool_quote_token_account | pubkey |
| 203 | lp_supply | u64 |
| 211 | coin_creator | pubkey |
| 243 | is_mayhem_mode | bool |
| 244 | is_cashback_coin | bool |
| 245 | virtual_quote_reserves | i128 |
| 261 | creator_fee_bps | u64 |
| 269 | can_edit_creator_fee | bool |
| 270 | is_holder_reward | bool |
| 271 | protocol_fees | u64 |
| 279 | creator_fees | u64 |

The captured official example Pool account is 300 bytes. The decoder now parses the 16 appended bytes for `protocol_fees` and `creator_fees`; the final 13 bytes are all zero and remain preserved as unassigned tail bytes.

## Decoder rules

- Verify account owner program and Anchor discriminator before parsing.
- Preserve raw bytes, SHA-256 and the pinned IDL blob SHA with every decode.
- Parse a field only when its entire byte range exists.
- Shorter historical accounts are partial; missing fields remain null/unknown.
- Longer accounts retain all bytes beyond the pinned IDL length. Do not assign meanings to unknown trailing bytes without a newer pinned IDL.
- A pinned public IDL does not prove the deployed program binary has not changed. Deployment/version provenance remains a separate check.
