# Market source-native diagnostics v1

## Purpose

The paired archive emits `pumpfun-chain-paired-example-v1` decisions. These
rows contain useful causal flow and reserve-chain measurements, but they are
not a complete `pumpfun-market-state-v1` snapshot. This adapter validates and
exposes only the source-native measurements.

## Point-in-time and schema validation

- Exact decision ID and mint binding.
- Source slot must not be later than the consuming decision slot.
- Exact feature basis must be `exact_linear_reserve_chain_order`.
- Feature schema version must be 1.
- SOL amounts must be finite and non-negative for buy/sell totals; net amounts
  may be signed. Counts are non-negative integers and shares are in [0, 1].
- Post-event virtual reserve values must be positive unsigned 64-bit integers.
- A missing optional reserve-spot-change value remains null.

## Measurements exposed

- Cumulative external buy, sell and net SOL.
- Net SOL and buy/sell counts in the last five external events in the exact
  reserve-chain order.
- Cumulative unique external buyer count and top-buyer share.
- Cumulative launch-creator net sell SOL.
- Reserve spot-price change from the first state in this chain component.
- Post-event virtual SOL and token reserves, with original integer units.

## Not available from this source contract

USD market cap, USD volume, 30-second USD volume, normalized net-flow ratios,
30-second price change or volatility, typed recent-five buy/sell count fields,
generic quote/token reserve fields, curve progress, event-time launch age and
point-in-time USD conversion are not supplied by this decision row.

In particular, cumulative features are not renamed as 30-second metrics, and
the recent-five external event counts are not presented as the market
snapshot's typed recent-five fields. Virtual reserves are not represented as
USD valuation or migrated-pool liquidity.

## Policy effect

This adapter is diagnostic only. It does not populate or bypass
`market_state_v1`, the selective market-cap/volume screen, security gates,
execution gates, portfolio controls or the independent net-utility approval
registry. It cannot authorize ENTER.

## Readiness-audit integration

The integrated archive readiness audit now emits
`market_source_diagnostics` for every decision and counts available/unknown
source diagnostics in its summary. This join is by the decision row's exact
identity and slot. The strict `market_snapshot_v1` completeness calculation
is unchanged: source-native diagnostics do not fill missing contract fields.

## Combined readiness-audit integration

The integrated readiness audit emits both market and wallet source-native
diagnostics for each exact decision. Wallet diagnostics validate decision ID,
mint, non-future slot, strictly-lower-slot history basis and same-slot
exclusion. Summary status counts distinguish available from unknown source
diagnostics. The strict wallet snapshot v1 contract remains unchanged; source
diagnostics do not invent graph, sniper, linked-creator or concentration
features and do not authorize entries.
