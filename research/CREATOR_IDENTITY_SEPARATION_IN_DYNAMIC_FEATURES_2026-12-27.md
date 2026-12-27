# Creator identity separation in first-10-second features — 2026-12-27

## Problem found

`analysis/dynamic_first10_features.py` previously treated the per-TradeEvent `creator` value as the immutable launch creator. Pump.fun's creator field is mutable: a launch creator can remain the trader while the TradeEvent creator field changes to a fee-sharing / CTO address. The previous feature builder could therefore count an original launch creator's later sells as external flow and conflate two different creator roles.

This is a feature attribution defect, not proof that every historical event was misclassified.

## Change

Feature schema version 2 now reads the declared creator from launch metadata (`creator_arg`, falling back to the older launch `creator` field). It keeps these identities separate:

- `launch_creator_net_sell`: declared creator's own buy/sell flow.
- `trade_event_creator_net_sell`: wallet matching the creator value on each TradeEvent.
- `creator_identity_coverage`: share of observed rows whose mint has a known declared launch creator.
- `creator_net_sell`: retained as a backward-compatible alias for the mutable per-TradeEvent creator role.

The external buy/sell flow features exclude both the declared launch creator and the per-TradeEvent creator role when the launch creator is known. The create payer is retained as metadata only and is never substituted for the creator argument.

The chronological walk-forward schema now carries the three explicit features. The current regime experts do not assign them new weights, and no thresholds, entry timing, exit policy, stake sizing or portfolio rules were changed.

## Compatibility and limitations

- Historical feature artifacts are not rewritten. They retain their original schema and must be rebuilt from the raw session archive to obtain schema version 2.
- Older launch records use the legacy `creator` field as the declared creator argument. This is based on the collector's create-instruction extraction; missing values remain unknown.
- If launch metadata is unavailable, external flow falls back to excluding only the per-TradeEvent creator, and `creator_identity_coverage` is zero.
- Both creator identities can legitimately be the same wallet; their role-specific flows are reported independently.
- Receipt-time chronology and same-slot ordering limitations remain unchanged.
- This is not a beneficial-ownership inference. A create payer, declared creator and fee recipient are separate on-chain roles.

## Validation plan

The new unit tests construct a creator-field transition where the launch creator sells after the TradeEvent creator changes. They assert that the launch creator's sale is no longer counted as external, the fee-recipient's own sale remains separately attributed, and an unrelated buyer remains external.

The existing dynamic walk-forward workflow rebuilds all five archived sessions from their raw artifacts without Helius calls. It will regenerate version-2 features on the next main-branch run. Its results are a schema-correction diagnostic only; do not compare them as a strategy improvement without holding the entry cohort, outcomes and policy fixed.

No Helius calls, wallet signing or live trades are part of this change. Session 6 remains untouched.
