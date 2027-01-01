# Decision-time eligibility hardening — 2027-01-01

## Summary

The full eligibility gate previously selected the latest market and security record per mint without constraining those records to the strategy decision boundary. That allowed future evidence to be used to justify an earlier decision. This is a look-ahead defect and has been corrected.

The gate now requires:
- an explicit `launch_filter_decision.decision_at`;
- an explicit non-negative `decision_slot`;
- market and security evidence with a parseable `observed_at` no later than `decision_at`;
- when a decision slot is available, an integer `observed_slot` no later than that slot;
- a launch `block_time` anchor to calculate age at the recorded decision;
- explicit 30-second USD volume metadata (`volume_window_seconds=30`, `volume_unit=USD`).

Evidence without a timestamp or required slot is not eligible. Evidence captured after the decision is not selected. Missing decision boundary data blocks the mint.

## Collector changes

The Parsed Streams collector now writes the following fields in each `launch_filter_decision` event:
- `launch_signature`, `launch_slot`, `launch_notification_received_at`;
- `decision_at`, `decision_slot`;
- `decision_slot_basis`, explicitly identifying the slot as the last delivered Parsed Streams slot at the local decision boundary.

The first-stage account snapshot now receives the same recorded decision slot, rather than independently sampling a later global slot. RPC snapshots whose returned context is later than the decision remain rejected by the existing snapshot validation.

The recorded decision slot is a conservative stream-observation boundary, not a guarantee that the provider stream has no gaps. Stream completeness and slot-watermark coverage remain separate evidence requirements.

## Tests

Added regression tests proving:
1. evidence captured after the decision cannot leak backwards;
2. missing decision timestamp or slot blocks eligibility;
3. complete pre-decision evidence can pass the synthetic fixture;
4. unknown security and market evidence still blocks.

Successful validations:
- Full eligibility gate workflow: [53150872028](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53150872028).
- Collector/full Python regression workflow: [53150872059](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53150872059).
- Parsed collector workflow: [53150809413](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53150809413).
- Real-world replay evidence workflow: [53150809407](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53150809407).

Relevant commits:
- Gate hardening: `c82d77351c2cb054f599aeab698650a1efd88820`.
- Collector decision-boundary fields: `64203c302e1e99986a854c20bb1c8f7dbfa8d409`.
- Regression tests and fixes: `b480def19bcb9c9c7698fa8bea2c0d554ef1cee0`.

## Interpretation and remaining limitations

This is an integrity correction, not a new performance result. The Run16 production audit remains unchanged: its archive cannot prove the required point-in-time route, market cap, rolling USD volume, security, creator distribution, exact-size quotes or executable impact conditions. The earlier Run16 strategy results remain conditional reserve-chain research.

The current collector still does not itself create a complete production eligibility record. In particular:
- market-window metrics measure observed gross native-SOL volume, not USD volume, and explicitly report unknown stream completeness;
- the collector does not yet establish token supply plus contemporaneous SOL/USD for market cap;
- security snapshots are asynchronous RPC observations and must be rejected when their context is after the decision;
- exact-size official-route quote and sellability evidence still need a decision-boundary capture and freshness policy;
- verified creator/early-holder distribution still needs a source-attributed ledger.

No strategy threshold was retuned and no live trading was enabled.
