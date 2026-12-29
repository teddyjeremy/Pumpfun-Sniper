# Wallet source-native intelligence diagnostics v1

## Why this is a separate contract

The paired collector emits `pumpfun-wallet-asof-context-v1`, not the older
`pumpfun-wallet-intelligence-v1` contract. They are not interchangeable.
Renaming fields would imply measurements the collector never made.

This adapter validates the actual source schema and preserves its source-native
semantics. It does not claim to make the integrated entry facade wallet-ready.

## Validated point-in-time rules

- Exact decision ID and mint binding.
- Wallet context slot must not be later than the decision slot.
- History basis must be `strictly_lower_slot_only`.
- Same-slot activity must be excluded because transaction ordering is ambiguous.
- Ratios must be finite and in [0, 1]; counts must be non-negative integers.
- Missing values remain null and are reported as unknown.

## Exposed diagnostics

- External-wallet prior archive-history coverage and cross-mint-history coverage.
- Share of history wallets active across multiple other mints.
- Share of cross-mint-history wallets whose prior other-mint sells exceed buys.
- Share with prior creator-role observations on other mints.
- Largest indexed wallet's share of observed prior other-mint gross volume.
- Launch creator's prior launch count and prior other-mint trade-event count.

These are descriptive cohort signals. A high sell-heavy share is not proof of
a coordinated dump; gross volume is not PnL; creator-role observations are not
beneficial-ownership proof; missing archive history is not proof of a fresh
wallet. No diagnostic is currently a hard entry veto.

## Deliberately unavailable

The source does not establish linked creator wallet count, graph cluster count,
known sniper share, fresh-wallet buy share, repeat-wallet buy share, early
wallet concentration, creator sell-pressure ratio, or a complete creator net
sell measurement in this wallet context. Those remain unavailable in this
adapter. They must not be populated from approximate or similarly named fields.

## Integration status

The per-launch wallet intelligence report now embeds these diagnostics under
`wallet_source_diagnostics` and reports available/unknown diagnostic counts.
This makes the source evidence visible alongside the existing replay outcomes.

This remains a diagnostic adapter only. The integrated policy's strict wallet
snapshot and independent security, execution, portfolio and utility gates remain
unchanged. It cannot authorize ENTER.
