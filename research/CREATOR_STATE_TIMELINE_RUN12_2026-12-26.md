# Creator-state timeline: archived session 5 — 2026-12-26

## Purpose

This report separates three evidence sources that must not be collapsed into one immutable "creator" label:

1. The creator address declared on the launch/create record.
2. The creator value observed on Pump TradeEvent rows.
3. Explicit creator-update instruction observations, which are only transition signals until successful execution and subsequent state confirmation are available.

The builder preserves unknown and ambiguous states. It does not infer beneficial ownership, wallet identity or creator quality.

## Reproducibility

- Builder: \`analysis/build-creator-state-timeline.py\`
- Inputs: archived session-5 \`launches.jsonl\`, \`trade_events.jsonl\`, and \`events.jsonl\`.
- Workflow: [Replay existing Pump.fun dataset run 51954491227](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51954491227), artifact ID \`17914642404\`.
- CI validation: [run 51954343619](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51954343619) and the later creator-parser validation runs succeeded.
- The replay uses the existing archive only; it made no Helius collection calls.

## Coverage and observations

| Metric | Result |
|---|---:|
| Launch records | 532 |
| TradeEvent rows | 10,569 |
| Launch mints with declared creator argument | 532 |
| Launch mints with TradeEvent rows carrying creator values | 135 |
| Launch mints with no TradeEvent rows in this archive | 397 |
| First observed TradeEvent.creator matches declared create creator | 119 / 135 |
| First observed TradeEvent.creator differs from declared create creator | 16 / 135 |
| Mints with multiple TradeEvent.creator values | 26 |
| Mints with multiple distinct known creator-state intervals | 23 |
| Same-slot ambiguous creator intervals | 4 |
| Creator-update instruction observations in this archive | 0 |
| Receipt-time as-of feature rows | 10,569 |

The 119/135 match and 16/135 mismatch comparison is based on the first TradeEvent creator value ordered by slot, then local receipt time. Because transaction indexes are absent, this is not proof of exact within-slot execution order. A mismatch is an identity/semantic discrepancy to investigate, not proof of a creator change or common ownership.

Of the 532 launch mints, 397 have no TradeEvent rows in this archived session. This is missing observed trade coverage for those mints, not evidence that no trading occurred elsewhere.

The timeline contains 162 slot-bucket intervals: 158 unambiguous TradeEvent creator observations and four same-slot conflicts. Twenty-three mints show multiple distinct known creator values across observed intervals. Four same-slot conflicts remain unknown because no transaction index can order the competing creator values.

## Point-in-time features

The builder generated 10,569 receipt-time as-of rows. Each TradeEvent row receives only the prior creator state strictly before its receipt timestamp; events sharing the same receipt timestamp see the same prior state before that batch is applied.

- 10,367 rows have a prior confirmed TradeEvent creator value.
- Two rows are marked ambiguous because conflicting creator values shared a receipt-time batch.
- The remaining rows have no prior state yet.
- The maximum same-receipt-time batch contained 15 rows.

These are receipt-time features, not block-time causal features. Same-slot execution order remains unresolved when transaction_index is null.

## Creator-update instruction coverage gap

The archived session-5 events file contains zero \`creator_update_instruction_observed\` records. This session was collected before the new IDL-aware collector parser was committed. Therefore the timeline can show observed TradeEvent creator values and changes, but it cannot attribute those changes to a specific update instruction.

The collector now:
- extracts mint from the decoded named account role;
- records transaction success/failure;
- keeps explicit set_creator arguments separate from instructions without creator arguments;
- treats set_metaplex_creator and migrate_bonding_curve_creator as pending until a later TradeEvent/state observation confirms the value;
- preserves admin_set_creator as legacy-only evidence.

The next collection after the strategy candidate is frozen should validate real update-instruction payloads. The sixth session remains reserved as untouched strategy confirmation; do not tune strategy rules on it.

## Files produced

- \`creator_state_observations.csv\`: create-argument, TradeEvent creator and creator-update instruction observations with provenance.
- \`creator_state_intervals_by_slot.csv\`: known, pending and ambiguous creator intervals.
- \`creator_state_asof_receipt_time.csv\`: strict-prior receipt-time creator features for each TradeEvent.
- \`creator_state_timeline_summary.json\`: coverage and ambiguity counts.

## Interpretation

The archived evidence supports treating the TradeEvent creator field as a time-varying observed state rather than an immutable launch identity. The 16 initial mismatches and 23 mints with multiple distinct observed creator states require further semantic and instruction-level analysis. They do not establish beneficial ownership, creator-wallet control, manipulation or creator quality.

Next step is to merge the new successful creator-update instruction observations with subsequent TradeEvent creator values, produce point-in-time state transitions, and test whether creator-state features add predictive value beyond market and flow baselines.