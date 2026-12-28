# Security evidence contract v1 — 2026-12-28

## Purpose

The Run13 archive does not prove mint/freeze authority state, Token-2022 extension state, metadata authority state, current bonding-curve account ownership/state, or migrated-pool liquidity disposition. This contract defines the shape and fail-closed interpretation of future point-in-time security evidence. It does not fetch account data and does not itself decide which decoded on-chain values are safe.

## Files

- `strategy/security-evidence-v1.schema.json`: Draft 2020-12 JSON Schema for a launch-level security evidence snapshot.
- `analysis/security_evidence_contract.py`: validates evidence completeness, source metadata, allowed statuses and causal time/slot bounds.
- `tests/test_security_evidence_contract.py`: tests pass, fail, unknown, stale, pre-migration liquidity, missing evidence, boolean slot rejection, future timestamp rejection and schema cross-field constraints.
- `.github/workflows/security-evidence-contract.yml`: dedicated CI job installs a Draft 2020-12 validator and validates the schema against representative records.

## Required checks

Every snapshot must include:
1. Mint authority.
2. Freeze authority.
3. Token program identity (from the mint account's program owner).
4. Token-2022 extension state, where applicable.
5. Metadata/update authority and metadata mutability.
6. Bonding-curve account owner, decoded state and quote mint.
7. Migration state.
8. Liquidity disposition: canonical PumpSwap LP burn proof, or a separately verified third-party LP lock; pre-migration liquidity may be explicitly not applicable.
9. Sellability / executable exit evidence.

Each check records status, observed time, observed slot, source provider/method, account/program identity and evidence payload. Failed, unknown, stale and not-applicable states carry explicit reasons. Passing checks require an evidence payload. Python validation additionally rejects boolean values as slot numbers and rejects evidence timestamps/slots later than the aggregate decision snapshot.

## Fail-closed evaluation

- Any verified `fail` check returns `reject`.
- Any `unknown`, `stale`, missing or malformed critical evidence returns `abstain`.
- `eligible_for_strategy_screen` is returned only when all required checks pass, except liquidity may be not-applicable only when a passing migration check explicitly proves `state=not_migrated`.
- JSON Schema now prohibits `not_applicable` for every check except liquidity, and requires the migration proof for that exception.
- Evidence with a slot or timestamp later than the aggregate decision snapshot is rejected as non-causal.
- The aggregate result means only that the token may proceed to strategy screening. It does not mean it is profitable or safe from market risk.

## Protocol-specific clarification

Pump.fun's published program documentation describes the canonical migration path as moving completed bonding-curve liquidity to PumpSwap and burning the LP tokens received. Therefore, a generic "LP lock" field is not sufficient for canonical PumpSwap pools: the verifier must prove the relevant LP mint, supply/burn disposition and pool linkage. For a non-canonical or third-party pool, a lock must be verified against the actual locker program/account, amount and unlock conditions. Do not infer a burn or lock from a migration event alone.

The same Pump.fun documentation describes each bonding-curve account as a PDA derived from `["bonding-curve", mint]`, and notes that later program upgrades appended fields; older accounts can be shorter. The decoder must therefore be tied to a pinned program/IDL version and support historical account lengths. It must not assume every account has the latest trailing fields.

Token-program dispatch must use the mint account's program owner. SPL Token and Token-2022 share the base mint representation, but Token-2022 can add extension state; an SPL-only parser is not enough to certify Token-2022 mints. See the official [Solana token documentation](https://solana.com/developers/docs/tokens), [Token Extensions documentation](https://solana.com/developers/docs/tokens/extensions), and [Pump.fun program documentation](https://github.com/pump-fun/pump-public-docs/blob/main/docs/PUMP_PROGRAM_README.md).

## Important separation

The contract does not hard-code that every mint authority must be null or that every token program/extension is inherently unsafe. A separately versioned policy must evaluate actual decoded values according to the correct Pump.fun, SPL Token and Token-2022 semantics. State decoding and policy decisions must remain separately versioned.

Direct transfer/funding relationships remain evidence edges, not proof of beneficial ownership. They must not substitute for token security checks.

## Not implemented

- The evidence contract validator itself performs no RPC fetch and makes no security-policy decision.
- Partial SPL mint/freeze authority decoder implemented for the legacy Token Program and Token-2022.
- Token-2022 TLV decoder implemented for MetadataPointer and TokenMetadata; other extension types remain unknown.
- Metaplex MetadataV1 prefix decoder implemented, including canonical PDA derivation and mint/account/program binding; newer trailing optional fields remain preserved but uninterpreted.
- Pump bonding-curve PDA derivation implemented and checked against the independent solders reference in dedicated CI.
- `analysis/security_evidence_builder.py` maps decoded snapshots into source-attributed evidence-contract records; migration, liquidity and sellability remain unknown unless separately proven.
- Pump.fun bonding-curve decoder is pinned to the public IDL and fully decodes 206-byte Run13 curve accounts; older 150-byte curve layouts remain partial.
- PumpSwap Pool decoder is pinned to the public IDL and decodes through `creator_fees`; the captured 300-byte account has 13 zero tail bytes preserved.
- No PumpSwap LP burn or third-party locker verifier.
- No live sell simulation or transaction submission.

A first bounded fixture capture is documented in `research/BOUNDED_SECURITY_FIXTURE_CAPTURE_2026-12-28.md`; its current-state findings are in `research/SECURITY_FIXTURE_FINDINGS_2026-12-28.md`. Missing security evidence remains unknown and fails closed.


The exact IDL lock and field offsets are documented in `strategy/idl/pump-public-docs.lock.json` and `research/PROGRAM_IDL_DECODER_PIN_2026-12-28.md`.
