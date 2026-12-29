# Security policy v1 — conservative fact mapping

Status: implemented as an offline, deterministic evaluator; not integrated into a live bot or collector.

## Policy contract

`analysis/security_policy_v1.py` accepts already-decoded mint/curve facts plus explicit migration, liquidity and sell-simulation proofs. It does not call RPC, derive PDAs, infer missing fields, or manufacture provenance. The caller must separately retain the evidence contract's source, account, provider, timestamp and slot metadata.

- A verified mint or freeze authority is a hard reject.
- Only the original SPL Token and Token-2022 program owners are recognized. Unsupported/malformed token state abstains.
- Token-2022 extensions are allowlisted only when their complete semantic decoders exist: MetadataPointer (18) and TokenMetadata (19). Every other extension currently abstains, not passes. Token-2022 supports behavior-changing extensions including permanent delegate, transfer fees, transfer hooks and pausing.
- Token-2022 metadata must point to the mint itself, match the mint, and have no pointer or update authority. Legacy SPL metadata can now be decoded through the Metaplex MetadataV1 prefix decoder. It passes only when the account owner, canonical PDA, embedded mint and immutable flag are verified.
- A curve passes only when the pinned full IDL layout is decoded, PDA derivation was independently verified, native SOL is the quote asset, and reserves are positive.
- Migration passes only with explicit verified curve or pool linkage. Pre-migration liquidity is `not_applicable` only with verified `not_migrated` state and curve linkage.
- Canonical LP burn requires both transaction-level burn proof and supply reconciliation. A third-party lock requires supported program, verified lock account, full LP-supply coverage, and verified withdrawal restrictions.
- Sellability requires a successful simulation with route, exact input size and simulation slot. A pass means only that this instruction path simulated at that snapshot; it does not guarantee a future fill.
- Any unknown required check abstains. No profitability signal is emitted.

## Why the allowlist is narrow

Solana documents Token-2022 extensions that can alter transfer behavior, supply control, holder balances or transfer availability. Permanent Delegate can move or burn any holder's tokens; transfer-fee, transfer-hook and pausable extensions also affect execution. Until each extension has a decoder, semantics and tests, it cannot be silently accepted. See [Solana Permanent Delegate](https://solana.com/developers/docs/tokens/extensions/permanent-delegate), [Metadata Pointer and Token Metadata](https://solana.com/developers/docs/tokens/extensions/metadata), and [Token-2022 extensions overview](https://solana.com/developers/docs/tokens/extensions).

## Current limitations

This evaluator is not yet wired to raw fixtures or candidate screening. Current Run13 snapshots are later than launch, so they cannot establish historical entry-time security state. The Metaplex decoder is implemented but not yet included in the existing Run13 raw fixtures or a historical launch-time snapshot. Additional extension decoders, historical pool/locker proofs and executable sell simulation remain separate tasks. The bounded PumpSwap example's LP residual is unreconciled, so it must abstain under this policy.

No live trading, wallet signing, Session 6 access, or new RPC collection is involved.

## Metaplex decoder follow-up

The offline decoder now derives the canonical Metadata PDA from the exact seeds `["metadata", metadata_program_id, mint]`, searches bumps from 255 downward, and checks off-curve validity with a pure-Python Ed25519 compressed-point decompression check. It decodes the stable MetadataV1 prefix through the seller-fee, creators option, primary-sale and mutability fields; verifies account owner, supplied account address, and embedded mint; and preserves the raw account hash/base64. It intentionally does not decode newer optional trailing metadata fields because the security policy only relies on the fully decoded prefix.

The decoder can be invoked directly or through the `metaplex_metadata` role in `decode_snapshot`. A wrong owner, wrong PDA, malformed Borsh prefix or mint mismatch returns unknown. The unit test compares the locally derived PDA against the independent `solders` implementation, installed only in CI as a test reference; production decoder code has no solders dependency.



## Evidence builder and Pump curve PDA verification

The decoder now derives the Pump bonding-curve PDA from `["bonding-curve", mint]` and records the expected address, bump and exact match. The dedicated security CI checks both Pump and Metaplex PDA derivation against the independent solders implementation; production code has no solders runtime dependency.

`analysis/security_evidence_builder.py` converts decoded snapshot items into contract-shaped records with source account/program, provider, method, timestamp, slot, decoder version and capture kind. Migration is now derived only where the pinned Pump state-transition semantics and a complete, PDA-verified curve prove the curve is incomplete with positive real token reserves. Completed curves still require linked PumpSwap pool proof. LP disposition and sellability remain unknown until their own evidence is supplied. See `research/SECURITY_EVIDENCE_BUILDER_V1_2026-12-28.md`.


## Verified pre-migration state from pinned Pump semantics

The migration verifier uses the Pump program documentation pinned to the same commit as the account-layout IDL (`e244b35ba70864c029411e81ed1bbd4dee4d2926`). That source states: `complete` starts false and is set true when `real_token_reserves == 0`; the `migrate` instruction accepts a completed curve with `complete == true` and `real_token_reserves == 0`.

Accordingly, a snapshot is classified as **verified not_migrated at its observed slot** only when all of the following hold: Pump program ownership, full pinned BondingCurve layout, exact derived curve PDA match, `complete == false`, and `real_token_reserves > 0`. The source reference is retained in the migration evidence. This is not launch-time proof when the snapshot was captured later.

A curve with `complete == true` and zero real token reserves is only classified as **completed**; it may be awaiting migration or already migrated. It remains unknown until a linked PumpSwap pool is verified. Missing pool data alone is never used as evidence of non-migration. Inconsistent flag/reserve combinations also remain unknown.

Pre-migration liquidity becomes `not_applicable` only from that strict verifier result. Migrated liquidity still requires LP burn/supply reconciliation or a fully verified supported third-party lock. Sellability remains unknown until a successful, sized sell simulation exists.

Protocol source: [Pinned Pump program README](https://github.com/pump-fun/pump-public-docs/blob/e244b35ba70864c029411e81ed1bbd4dee4d2926/docs/PUMP_PROGRAM_README.md).


## Canonical migrated PumpSwap pool proof

The pinned Pump IDL defines the migration pool using the Pump-owned pool-authority PDA `["pool-authority", mint]`, then the PumpSwap-owned pool PDA `["pool", u16(0), pool_authority, mint, WSOL]`. This distinction matters: the pool authority is derived under the Pump program; the pool account is derived under PumpSwap. The pinned Pump migration instruction discriminator is `9beae792ec9ea21e`.

`verify_pumpswap_migration_pool` requires all of the following before it returns migrated: a complete, PDA-verified Pump curve with `complete=true` and zero real token reserves; native-SOL quote semantics; a full PumpSwap pool account owned by PumpSwap; the canonical pool address and expected Pump-owned pool-authority creator; matching base mint and WSOL quote mint; and a successful transaction proof for the exact Pump `migrate` instruction that links the mint, curve and pool addresses, signature and slot. A generic PumpSwap pool or `complete=true` alone is insufficient.

The new PDA derivation is cross-checked against `solders` in dedicated security CI and anchored to the captured PumpSwap example pool `GseMAnNDvntR5uFePZ51yZBXzNSn7GdFPkfHwfr6d77J`. This verifier is currently an offline policy primitive; the account-only evidence builder does not have transaction proof input and therefore continues to abstain on completed curves. LP disposition still requires complete supply reconciliation and burn/lock proof.


## Sell-simulation amount validation hardening

A policy audit found that Python's `int()` conversion accepted `true` as amount `1` and silently truncated floating-point values. That could let malformed sell-simulation input evidence appear to have a positive token size if this policy function were called directly.

The sellability policy now accepts only an exact positive integer or a digit-only base-10 string. Booleans, floats, decimal strings, signed strings, whitespace-padded strings, zero, and negative values abstain. The simulation slot remains a strict non-negative integer (booleans rejected). Tests cover these malformed cases and the valid integer forms.

This closes an input-validation defect; it does not make sellability production-ready. The evidence builder still supplies no simulation and therefore correctly leaves sellability unknown. A future simulation provider must additionally bind the result to the intended mint, token account, quote asset, exact position size, route/programs, simulation context slot, and all relevant transfer/fee behavior, then pass independent provider approval.
