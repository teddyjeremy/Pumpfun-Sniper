# Point-in-time token supply diagnostics — 2027-01-01

## Purpose

The raw pre-decision account snapshot already contains the mint account, Pump bonding-curve account, and associated curve token account. This adapter decodes those records and checks their consistency at the actual RPC context slot.

## Checks

- Snapshot response time must be no later than the launch decision timestamp.
- RPC context slot must be no later than the decision slot.
- SPL Token or Token-2022 mint account must decode completely.
- Pump curve account must decode and its PDA must verify against the mint.
- Associated curve token account must decode, reference the same mint, and be owned by the verified curve account.
- Mint supply must match Pump curve \`token_total_supply\`.
- Pump curve \`real_token_reserves\` must match the associated curve token account balance.

## What the result means

The output records total mint supply, decimals, curve-held token balance, and the residual outside the curve account. The residual is explicitly **not** called circulating supply.

It may include creator-held, treasury, locked, vesting, or otherwise non-circulating balances. The current snapshot does not classify those balances or prove beneficial ownership. Consequently every output has \`circulating_supply_status: unknown\` and \`market_cap_usd: null\`.

No row is promoted into the production market-cap evidence source.

## Files

- \`analysis/build_token_supply_diagnostics.py\`
- \`tests/test_token_supply_diagnostics.py\`
- Output: \`token_supply_diagnostics.jsonl\`
- Audit: \`token_supply_diagnostics_audit.json\`

## Validation

Tests cover consistent account state, future snapshot time, future RPC context slot, mint/curve supply mismatch, curve reserve/token-account mismatch, and missing decision boundary.

## Workflow integration and validation

The collection workflow now runs this adapter after raw account snapshots and launch decision events have been collected. It writes `token_supply_diagnostics.jsonl` and `token_supply_diagnostics_audit.json` into each collection directory, and the existing artifact upload retains both.

- [Replay evidence validation — run 53182045787](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53182045787): successful; syntax and evidence contract tests passed.
- [Collector validation — run 53182045804](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53182045804): successful; source syntax and reconstruction tests passed.

An earlier validation attempt exposed a literal newline in the USD-volume test module. That was corrected before these final successful runs. The current validation includes both the USD-volume and token-supply diagnostic test suites.

No fresh live collection was performed. These runs validate code and fixtures, not actual Helius snapshot availability or real token supply records.

## Time-comparison hardening

Snapshot response time and decision time are now parsed as timezone-aware instants rather than compared as ISO strings. This prevents equivalent timestamps with different UTC offsets from being misordered.

- [Replay evidence validation — run 53182137421](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53182137421): successful.
- [Collector validation — run 53182137468](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53182137468): successful.
- The timezone-offset regression test passed in both workflows.

One intermediate collector run failed because the new test file contained a literal newline escape before its `__main__` guard. The test file was corrected; the two successful runs above are from the corrected commit.
