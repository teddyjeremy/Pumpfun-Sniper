# Creator identity and external-flow attribution audit — 2026-12-27

## Scope

Research-only diagnostic of the last five reserve-chain events through adaptive v3 and fee-independent v5 exit triggers, with each event mapped back to its original raw TradeEvent row. The audit separates the current TradeEvent creator field, the launch creator, creator identities observed earlier in the same component, confirmed row-level external participants, and missing/unattributed identities.

The audit does not alter entry/exit rules or replay PnL. It does not promote a creator veto or an external-flow trigger. Session 6 was not accessed; live signing/trading remain disabled.

## Identity method and lookahead control

The launch creator is anchored to the **creator field on the earliest observed create TradeEvent for that mint**. The transaction's user field is not substituted: a create transaction can include additional bundled TradeEvents from other users. The current row creator and the original launch creator are retained as distinct identities.

For each historical trigger, the candidate creator-wallet set contains:
1. the launch creator identified from the create TradeEvent; and
2. creator-field values observed in the reserve-chain prefix no later than that trigger.

No later event in the component is used to classify a past trigger. A regression test explicitly excludes creator identities first appearing after the trigger.

A row is classified as creator-related when its user equals the current row creator, the launch creator, or another creator identity already observed in the prefix. It is counted as confirmed external only when the user is not in that point-in-time set and the row has a creator value. The separate launch-creator-only flow calculation excludes only the original launch creator. Because both sell count and net flow are recomputed, the candidate-union and launch-only flags need not be identical.

## Trigger-window results

All measured windows reconstructed completely: zero missing raw event rows and zero ambiguous-creator events.

| Session / policy | Trigger windows | Row-level external flow flags | After launch + prefix creator filter | Launch-creator-only flags | Creator-identity-variant sell events |
|---|---:|---:|---:|---:|---:|
| Session 4 v3 | 67 | 38 | 37 | 33 | 6 |
| Session 4 v5 | 65 | 45 | 44 | 40 | 5 |
| Session 5 v3 | 52 | 17 | 14 | 14 | 10 |
| Session 5 v5 | 52 | 28 | 21 | 21 | 13 |

Further detail:

- Launch-creator identity was available for 63/67 session-4 v3 triggers, 61/65 session-4 v5 triggers, and 51/52 triggers in each session-5 policy. The other triggers still retain row-level and prefix-identity diagnostics but have no canonical launch creator.
- Session 4: five row-level flow flags were absent in the launch-creator-only calculation. The broader launch-plus-prefix filter changed one row-level flag; four other row-level flags remained under the union filter because removing both original and subsequently observed creator identities changes the net-flow balance as well as sell count.
- Session 5: the broader point-in-time creator filter removed 3/17 v3 flags and 7/28 v5 flags. In these samples, the launch-creator-only flags equal the broader filter flags.
- Session 5 median top-seller share after the broader filter was 100% for v3 and 85.3% for v5. This is descriptive concentration within a five-event window, not evidence that each wallet is an independent beneficial owner.

## Session-5 creator-field transitions and signer verification

The archived session-5 raw TradeEvents show a specific pattern beyond generic identity ambiguity:

- 26 mints have two distinct TradeEvent creator-field values, with exactly one observed transition per mint.
- For all 26, the first creator-field value matches the earliest create TradeEvent creator (the launch creator).
- On 127 events, the user is the launch creator while the current TradeEvent creator field is different. This includes 121 sells across 24 mints and 19 launch-creator wallets.
- Those 121 mismatch sells total 147,526,103,100 lamports (147.5261031 SOL).
- Raw transaction records were available for 20 of the 121 sells. **All 20/20 matched transactions identify the launch creator wallet as both the fee payer and an explicit transaction signer.**
- The other 101 sells have no corresponding raw transaction in this capture. Missing transaction detail is not evidence that the wallet did not sign.

This is strong direct evidence that at least some sells previously counted as external were actually signed by the original launch creator, even though the current TradeEvent creator field had changed. It does not establish why the creator field changed, nor does it prove common beneficial ownership for any other wallet. The launch creator and later creator-field value must remain separate entities in the data model.

## Interpretation

The old rule user != current TradeEvent creator overstates independent external selling when the creator field changes after launch. Session 5 is materially affected: 3/17 v3 and 7/28 v5 rolling-flow flags disappear when launch creator and already-observed creator identities are excluded. The raw transaction signer cross-check confirms the launch creator personally signed every matched mismatch sell in the available transaction subset.

This is a data attribution correction, not a trading edge. Preserve three separate measures in future experiments:
- raw row-level external flow (the historical baseline);
- launch-creator-only external flow; and
- point-in-time launch-plus-observed-creator-filtered external flow.

Do not use the flow flag as a standalone entry filter or exit trigger. Do not infer that all wallets sharing a funding source or creator-field relationship are commonly controlled. Keep launch identity, current creator identity, transaction signer, funding provenance, and beneficial-control inference as separate evidence classes.

## Reproducibility

- Flow audit: analysis/adaptive_v5_creator_flow_window_audit.py
- Signer audit: analysis/session5_creator_identity_signer_audit.py
- Tests: tests/test_adaptive_v5_creator_flow_window_audit.py and tests/test_session5_creator_identity_signer_audit.py
- Session 4 workflow: [52073383714](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52073383714)
- Session 5 workflow including raw-transaction signer check: [52073383791](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52073383791)
- Validation: [52073383732](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52073383732), 185 tests passed.

No strategy rule is promoted. Session 6 remains sealed; live signing/trading remain disabled.
