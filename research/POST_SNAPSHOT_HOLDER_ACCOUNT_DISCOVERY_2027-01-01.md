# Post-Snapshot Holder Account Discovery — 2027-01-01

## Why this was added

The launch-time `getProgramAccounts` inventory only enumerates accounts present when the RPC snapshot is taken. A newly created buyer associated token account can therefore be absent from that inventory even though a later Pump.fun buy transaction transfers tokens into it.

This change adds a compact observation tape for provider-decoded token transfers associated with observed Pump.fun/PumpSwap transactions. It is intended to expose additional token-account addresses and the authority values Helius attaches to those transfers. It does not claim to reconstruct complete balances.

## Collector changes

Added:
- `collector/holder-transfer-events.mjs`
- `collector/test-holder-transfer-events.mjs`

The Parsed Streams collector now writes `holder_transfer_events.jsonl`. For each known normal-mode launch mint, it retains successful decoded token-transfer rows during that mint's configured capture window, including launches rejected by the first-stage entry filter.

Each row preserves:
- mint, signature, slot and transaction index when supplied;
- provider transfer-array index (not claimed to be instruction order);
- local notification receipt time and provider block time;
- source/destination token-account addresses;
- source/destination user-account authority values;
- UI and raw token amount fields, without converting or rounding them;
- token standard and transaction status.

The collector indexes candidate launch states by mint before processing transfers, rather than scanning every launch state for every transaction.

The existing collection workflow requests 1,800 seconds (30 minutes) of per-mint TradeEvent capture by default. This transfer tape uses that same per-mint capture window.

## Diagnostic changes

`analysis/build_holder_inventory_diagnostics.py` now accepts `--holder-transfers`.

For each valid launch-time inventory and decision boundary, it:
1. keeps only successful transfer rows for the same mint;
2. requires notification receipt no later than the decision timestamp;
3. requires the transfer slot to be strictly after the baseline inventory context slot and no later than the decision slot;
4. records token-account addresses not present in the baseline inventory;
5. records a single provider-observed authority only when all observed authority values for that account agree; conflicting or missing owner values remain unknown.

These discovered accounts are reported separately in `transfer_discovered_token_accounts`. They are **not** inserted into balance totals, top-holder concentration, creator share or circulating-supply calculations. No transfer amount is accumulated into a balance.

## Critical limitations

This remains a partial observation tape:
- Parsed Streams is subscribed to Pump.fun and PumpSwap programs, not every SPL Token or Token-2022 transfer. Ordinary wallet-to-wallet transfers outside those program-matched transactions are not guaranteed to appear.
- A transfer observation does not prove when a token account was initialized.
- A provider's `fromUserAccount`/`toUserAccount` is a transfer-associated authority value, not ultimate beneficial ownership.
- The transfer array index is not a substitute for exact instruction/inner-instruction ordering.
- The tape does not prove stream completeness, historical completeness, or that no transfer was missed.
- Existing token accounts missing from the baseline inventory cannot have their pre-observation balances reconstructed from these rows.

Accordingly, the new output is address-discovery evidence only. `inventory_completeness`, `beneficial_ownership_status`, `creator_distribution_status` and `circulating_supply_status` remain UNKNOWN. The production eligibility gate is unchanged and cannot be passed by this diagnostic.

## Validation

Added regression coverage for:
- mint-specific filtering;
- preservation of raw token amount and transfer authority fields;
- exclusion of transfer rows without token-account addresses;
- post-snapshot account discovery;
- exclusion of future-slot and baseline-slot observations;
- confirmation that discovered transfers do not alter baseline token balances.

The collector, holder diagnostic and workflow validation results are recorded in the subsequent repository Actions runs. No live Helius collection or strategy replay was initiated by this code change.


## Validation outcome

- The first full regression attempt exposed a fixture issue: the test's simulated curve source account was not part of its baseline inventory, so the correct diagnostic found both source and destination accounts. The fixture was corrected to use an actual baseline account as the source.
- `53186277154` — Validate real-world replay evidence: **success**.
- `53186277211` — Validate collector: **success**.
- Both successful runs include the holder transfer discovery tests. The collector validation also checks the new module's syntax and focused JavaScript tests.
- No live collection was run. The new output schema is validated with fixtures only.
