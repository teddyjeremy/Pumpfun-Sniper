# Security evidence contract v1 — 2026-12-28

## Purpose

The Run13 archive does not prove mint/freeze authority state, Token-2022 extension safety, metadata authority state or migrated-pool liquidity locks. This contract defines the shape and fail-closed interpretation of future point-in-time security evidence. It does not fetch account data and does not itself decide which on-chain values are safe.

## Files added

- `strategy/security-evidence-v1.schema.json`: JSON Schema for a launch-level security evidence snapshot.
- `analysis/security_evidence_contract.py`: validates required evidence and evaluates the aggregate result.
- `tests/test_security_evidence_contract.py`: tests pass, fail, unknown, stale, pre-migration liquidity, missing evidence and causal timestamp/slot constraints.

## Required checks

Every snapshot must include:
1. Mint authority.
2. Freeze authority.
3. Token program.
4. Token extensions.
5. Metadata/update authority.
6. Bonding-curve account and state.
7. Migration state.
8. Liquidity and lock proof (or an explicit pre-migration not-applicable state).
9. Sellability evidence.

Each check records status, observed time, observed slot, source provider/method, account/program identity and evidence payload. Failed, unknown, stale and not-applicable states carry explicit reasons. Passing checks require an evidence payload.

## Fail-closed evaluation

- Any verified `fail` check returns `reject`.
- Any `unknown`, `stale`, missing or malformed critical evidence returns `abstain`.
- `eligible_for_strategy_screen` is returned only when all required checks pass, except liquidity may be not-applicable only when a passing migration check explicitly proves `state=not_migrated`.
- Evidence with a slot or timestamp later than the aggregate decision snapshot is rejected as non-causal.
- The aggregate result means only that the token may proceed to strategy screening. It does not mean it is profitable or safe from market risk.

## Important separation

The contract does not hard-code that every mint authority must be null or that every token program/extension is inherently unsafe. The policy must evaluate actual decoded values according to the correct Pump.fun, SPL Token and Token-2022 semantics. State decoding and policy decisions must be separately versioned.

Direct transfer/funding relationships remain evidence edges, not proof of beneficial ownership. They must not substitute for token security checks.

## Not implemented

- No RPC or Helius account-state fetch.
- No mint/freeze authority decoder.
- No Token-2022 extension decoder.
- No metadata account fetch.
- No migrated-pool LP-lock verifier.
- No live sell simulation or transaction submission.

These integrations require source/program-specific implementation, bounded request budgets, caching/resume semantics and explicit approval before any new Helius/RPC collection. Until then, absent security evidence stays unknown and fails closed.
