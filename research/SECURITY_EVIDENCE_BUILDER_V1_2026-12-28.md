# Security evidence builder v1 — 2026-12-28

## Purpose

`analysis/security_evidence_builder.py` connects decoded point-in-time account snapshots to the existing evidence contract and the separately versioned security policy. It is a normalization layer; it does not fetch RPC data, infer missing facts, or make profitability decisions.

## Record construction

For each selected mint, the builder:
1. Locates the decoded mint, bonding-curve and optional Metaplex metadata items by mint and role.
2. Uses the decoded Pump curve PDA match, when present, as the curve-linkage fact.
3. Runs `evaluate_security_facts` from `analysis/security_policy_v1.py`.
4. Maps each policy check to the evidence contract's required check fields, retaining provider, RPC method, account, program ID, snapshot timestamp, slot, decoder version and observation scope.
5. Carries the capture kind and launch signature forward so current-state snapshots cannot be mistaken for historical launch-state evidence.
6. Evaluates the normalized record with `analysis/security_evidence_contract.py`.

## Deliberate abstentions

An account-only snapshot can prove a narrow pre-migration state only when the full Pump curve layout and PDA are verified and the curve has `complete=false` with positive real token reserves, under the pinned Pump protocol semantics. A completed curve does not prove whether migration has happened; it remains unknown until a linked PumpSwap pool is verified. LP burn/lock disposition and executable sellability are not inferred from curve state.

Missing mint, curve or metadata items never create a pass. A missing source is represented explicitly as not observed; no account or program identity is fabricated.

## PDA verification

The decoder now derives Pump bonding-curve PDAs from `["bonding-curve", mint]` using the Pump program ID and the same pure-Python Ed25519 off-curve check used for Metaplex Metadata PDAs. The dedicated security CI test compares this result against `solders`; the production decoder does not depend on solders. `decode_snapshot` records the expected address, bump and match result. The policy only passes the curve check when the full pinned IDL layout and PDA match are both proven.

## Validation

`tests/test_security_evidence_builder.py` verifies:
- a contract-valid record is built from decoded facts;
- metadata and curve PDA proofs can pass;
- migration, liquidity and sellability remain unknown without their own proof;
- missing metadata or mint/curve facts do not create passes;
- the overall record abstains while any critical domain remains unknown.

The dedicated `security-evidence-contract` workflow runs the builder tests alongside the schema, policy and decoder tests. No live trading, wallet signing, Session 6 access or historical trade collection is part of this implementation.



## Real-fixture result

The PR-only re-decode of capture run `52281661712` (workflow run `52282744576`, artifact `18044137729`) built 8 records from the 17 account-role items. All 8 passed `validate_record`; all 8 aggregate policy decisions were `abstain`. Mint authority, freeze authority, token program, extension and metadata checks passed for all eight. Seven bonding-curve checks passed; one remained unknown because its fully decoded curve used a non-SOL quote mint. Migration, liquidity and sellability remained unknown for all eight. This is the expected fail-closed outcome and demonstrates the builder does not convert account-level passes into a full clearance.



## Workflow integration

Both the bounded capture's push path and the PR-only re-decode path now call the evidence builder after decoding. The push path uses the raw snapshot it just captured and writes `security_evidence_records.json` into the same artifact; it does not make another RPC request. The PR path downloads the pinned existing artifact and performs the same normalization with zero RPC calls. The workflow reports record count, contract-valid count and aggregate policy decisions.


## Migration-state verification update

The builder now invokes `verify_curve_migration_state` using the decoded curve, its program owner, full pinned IDL status and derived PDA match. The verifier follows the Pump program README pinned to commit `e244b35ba70864c029411e81ed1bbd4dee4d2926`: `complete` becomes true only when real token reserves reach zero, and the migration instruction requires that completed state.

A full, correctly linked curve with `complete=false` and positive real token reserves proves **not migrated at that observed slot**. The evidence records the exact flag, reserve amount and pinned protocol source. A completed curve (`complete=true`, zero real tokens) is not enough to claim migration; the verifier abstains until the corresponding PumpSwap pool linkage is established. Missing pool account evidence is never interpreted as not migrated.

The builder fixture now verifies that the strict pre-migration result causes liquidity to be marked `not_applicable`, while the overall record still abstains because sellability is unproven. This is point-in-time account evidence, not historical launch-state proof.


## Canonical migrated-pool verifier

The offline decoder derives the Pump-owned pool-authority PDA from `["pool-authority", mint]`, then the PumpSwap-owned migration pool PDA from `["pool", u16(0), pool_authority, mint, WSOL]`, matching the pinned Pump `migrate` instruction and PumpSwap IDL. The migration verifier requires the canonical pool address, full PumpSwap account layout, matching base/quote mints, expected pool-authority creator, a completed and PDA-verified curve, and a successful Pump `migrate` instruction proof linked to the same mint, curve and pool. The Pump migration discriminator is `9beae792ec9ea21e`.

The verifier deliberately does not treat an arbitrary pool, a pool account's mere existence, or `complete=true` as migration proof. It is not yet wired into the account-only snapshot builder because the builder currently has no parsed transaction proof input. Until that integration exists, completed curves remain unknown. LP burn/lock disposition and sellability remain separate requirements.
