# Integrated archive readiness performance correction — 2026-12-31

## Problem found

The readiness audit built a deduplicated transaction-fee map once, but the prior-fee diagnostic rescanned every fee record for every decision. With 71,445 decisions and tens of thousands of fee-bearing signatures, the implementation had O(decisions × fee-records) work. It was not appropriate for the full cohort.

## Correction

- Added `build_fee_environment_slot_index` to group deduplicated fee records by chain slot once.
- Added a sorted slot list and a per-slot fee map.
- Added a `bisect_left` lookup to select only the most recent 32 strictly prior distinct slots for each decision.
- Same-slot and future transaction fees remain excluded.
- The existing unindexed call path remains for small standalone calls and backward compatibility.
- `integrated_archive_readiness_audit.run_audit` now builds the slot index once and passes it to every decision audit.

This changes the batch fee-environment lookup from repeated full scans to one index build plus bounded prior-slot lookups. Fee percentiles and authorization semantics are unchanged.

## Validation

GitHub Actions run **52992568632** passed **54 tests**, including:
- Existing deduplication and conflicting-signature behavior.
- Prior-slot window semantics and same/future-slot exclusion.
- Indexed-vs-reference output parity.
- Readiness-audit reporting of prior fee context without treating observed participant fees as a strategy execution quote or entry authorization.

## Safety boundary

Observed historical transaction fees remain context only. They do not substitute for the hypothetical strategy's route-specific priority fee, compute budget, account creation costs, protocol/creator fees, slippage, latency, or failed-transaction cost. This optimization changes performance, not strategy decisions.
