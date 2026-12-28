# Security fixture findings — 2026-12-28

## Snapshot provenance

- Source: existing Run13 artifact from workflow run `52148521337`; no new trade-history collection.
- Helius workflow run: `52274597577`.
- Raw fixture artifact: `pumpfun-security-fixtures-52274597577-1`, artifact ID `18041098671`.
- Re-decoded artifact using the current decoder: `pumpfun-security-fixtures-decoded-52275213636-1`, artifact ID `18042081076`.
- RPC method: one `getMultipleAccounts` request, finalized commitment.
- Context slot: `486960762`.
- Request budget: 1/1 RPC request, 8/8 mints, 16/16 account entries, zero retries, no key rotation.
- Snapshot is current state at the capture slot. It is not state reconstructed at the original launch slots.

## Aggregate results

| Observation | Result |
|---|---:|
| Mint accounts requested / present | 8 / 8 |
| Bonding-curve accounts requested / present | 8 / 8 |
| Legacy SPL Token mints | 1 |
| Token-2022 mints | 7 |
| Mint authorities decoded as absent | 8 / 8 |
| Freeze authorities decoded as absent | 8 / 8 |
| Token-2022 mints with MetadataPointer + TokenMetadata | 7 / 7 |
| Token-2022 metadata pointer authorities absent | 7 / 7 |
| Token-2022 metadata update authorities absent | 7 / 7 |
| Embedded metadata mint matches containing mint | 7 / 7 |
| Bonding curves decoded as incomplete | 8 / 8 |
| Migrated PumpSwap pools captured | 0 |
| Curves with non-SOL quote mint | 1 |
| Curve account size | 206 bytes each |
| Uninterpreted curve bytes after known 125-byte prefix | 81 bytes each |

The authority observations describe decoded on-chain values only. They do not, by themselves, certify a token as safe or eligible to trade.

## Per-mint fixture matrix

| Mint | Token program | Mint/freeze authority | Metadata observations | Curve state |
|---|---|---|---|---|
| `26YvJoh7AJwub2RC68fw5fd6epmfvfBwRaZ3aqDvGsZf` | Legacy SPL | Both absent | No Token-2022 extensions; Metaplex metadata not fetched | Incomplete; SOL sentinel quote |
| `GECbL3ZzrFvvb5KvDuedxa5eci6j53YEi6WgS3grpump` | Token-2022 | Both absent | Pointer/update authority absent; pointer self; metadata mint matches | Incomplete; SOL sentinel quote |
| `FPFyYbGb6HDUpzQhocpKkDpaMRGpuR57qrwsPHCPJ3zH` | Token-2022 | Both absent | Pointer/update authority absent; pointer self; metadata mint matches | Incomplete; non-SOL quote `29G8UUE2HLJedHpjUmirfPurscr4ogf7Dn47YPRMpump` |
| `9eHH2ZLtcGiUpfoqdrCjPRfDdCpPzHJQdgDdaeUENsGf` | Token-2022 | Both absent | Pointer/update authority absent; pointer self; metadata mint matches | Incomplete; SOL sentinel quote |
| `6mKmnfyvtYuDGcwLBK2pxVKSsPhst1P1Gq5d5vwvpump` | Token-2022 | Both absent | Pointer/update authority absent; pointer self; metadata mint matches | Incomplete; SOL sentinel quote |
| `GzWUjEQDUxBjYuTXAoE6WpDZ14Jt3s4TGf3d9xeFpump` | Token-2022 | Both absent | Pointer/update authority absent; pointer self; metadata mint matches | Incomplete; SOL sentinel quote |
| `HC6E2HZjHNWNVg8ijDqpA5y9tcp5ezeZ1KhgKYqzpump` | Token-2022 | Both absent | Pointer/update authority absent; pointer self; metadata mint matches | Incomplete; SOL sentinel quote |
| `PhcSmSZNvnqJXaWuGyFd54mbBmUucQ5JLrvSf9Upump` | Token-2022 | Both absent | Pointer/update authority absent; pointer self; metadata mint matches | Incomplete; SOL sentinel quote |

The SOL sentinel is the all-zero/default quote-mint representation used by this Pump.fun curve layout and the existing Run13 data pipeline; do not replace it with wrapped SOL without preserving the original raw value and explicit normalization.

## What the decoder now understands

### SPL mint base state

The decoder validates the account owner program before parsing the 82-byte mint base and extracts:
- mint authority option;
- supply and decimals;
- initialized flag;
- freeze authority option.

The one legacy SPL mint has no mint/freeze authority. Its Metaplex metadata PDA and update authority remain unknown because that PDA/account was not included in the one-request capture.

### Token-2022 metadata

All seven Token-2022 mints contained:
- extension type 18: MetadataPointer (64-byte value);
- extension type 19: TokenMetadata (variable-length Borsh value).

For all seven:
- MetadataPointer authority decoded as absent.
- Metadata address points to the mint account itself.
- TokenMetadata update authority decoded as absent.
- TokenMetadata's embedded mint address matches the containing mint.
- Name, symbol, URI and additional metadata were parsed from the raw extension bytes.

The Token Metadata interface treats absent update authority as immutable metadata; this is an observed property of these seven current snapshots, not a blanket security verdict. See the official [Token Metadata processor](https://github.com/solana-program/token-2022/blob/main/program/src/extension/token_metadata/processor.rs) and [Solana Token Extensions documentation](https://solana.com/developers/docs/tokens/extensions).

Unknown Token-2022 extension types now force the overall mint decode status to unknown. Their raw bytes remain preserved; they are not silently treated as safe.

### Pump.fun bonding curves

The decoder verified the Pump program owner and account discriminator, parsed the stable five-reserve-field prefix and completion flag, and decoded the existing repository-supported appended offsets for creator, Mayhem/cashback flags, quote mint, creator fee and two boolean flags.

All eight sampled curves reported `complete=false`. One used a non-SOL quote mint and must not be included in SOL-only reserve calculations.

Each account was 206 bytes. After the currently interpreted 125-byte prefix, 81 bytes remain uninterpreted. A pinned current IDL/program version and additional historical account-length fixtures are still required before those bytes can be decoded safely.

## What this does not prove

- Historical mint/curve state at launch or at any past entry decision.
- Legacy Metaplex metadata authority.
- Semantics of any future/unknown Token-2022 extension.
- Complete meaning of the final 81 bytes in current Pump curve accounts.
- A completed-but-not-migrated curve or a migrated PumpSwap pool.
- PumpSwap LP mint supply/burn disposition or third-party LP lock.
- Liquidity depth, executable sellability, route availability or actual fills.
- Future rug risk or profitability.

No security evidence record is marked eligible from this fixture report. This work only validates that the decoder can extract specific state from the captured account bytes.

## Next bounded data requirement

A separate fixture batch is needed for a migrated PumpSwap pool, its LP mint and pool vaults, plus a legacy SPL Metaplex metadata PDA. The current one-request budget has been used and is not being expanded silently. Define the next batch's account list and one-request ceiling before executing it. Session 6 remains sealed; no trade-history backfill is required.


## Pinned IDL update

The exact Pump and PumpSwap IDL file hashes and field offsets are recorded in `strategy/idl/pump-public-docs.lock.json` and `research/PROGRAM_IDL_DECODER_PIN_2026-12-28.md`. The Run13 curves match the 206-byte Pump IDL layout. The separate PumpSwap example's older curve is only 150 bytes and remains partial rather than receiving assumed defaults.


## Additional Run13 curve fields decoded from the pinned IDL

All eight 206-byte Run13 curves now decode the complete pinned BondingCurve layout. The appended fields are actual account-state values, not inferred from trade events:

| Field | Observation across 8 curves |
|---|---|
| `creator_fee` | Nonzero on 3 curves: 146,619; 8,576; 617,934 raw |
| `protocol_fees` | Nonzero on 1 curve: 13,579 raw |
| `depth` | Nonzero on 1 curve: 1 |
| `initial_virtual_quote_reserves` | Seven SOL-sentinel curves: 30,000,000,000 raw; one non-SOL quote curve: 33,472,351,280,157 raw |
| `post_complete_base_out` | 0 on all 8 |
| `post_complete_quote_in` | 0 on all 8 |
| `created_at_slot` | Present on all 8 |
| `tax_exempt_creator` | Present on all 8 |

These fields are preserved as raw state. The raw `creator_fee` and `protocol_fees` values are not fee basis points, not necessarily fees paid during the observation window, and must not be conflated with the per-trade fee fields in TradeEvents. The initial virtual quote reserve for the non-SOL curve is in a different quote-asset denomination and must not be compared directly with SOL-sentinel curves.

The decoder now consumes the former 81-byte suffix entirely for these Run13 accounts; there are no unparsed trailing bytes after the pinned 206-byte IDL layout.
