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

## Session-5 creator-field transitions and complete signer verification

The archived session-5 raw TradeEvents show a specific pattern beyond generic identity ambiguity:

- 26 mints have two distinct TradeEvent creator-field values, with exactly one observed transition per mint.
- For all 26, the first creator-field value matches the earliest create TradeEvent creator (the launch creator).
- On 127 events, the user is the launch creator while the current TradeEvent creator field is different. This includes 121 sells across 24 mints and 19 launch-creator wallets.
- Those 121 mismatch sells total 147,526,103,100 lamports (147.5261031 SOL).
- The original raw transaction archive contained 20 of the 121 sell transactions. A targeted Helius RPC backfill retrieved the other 101 signatures. **All 121/121 transactions identify the launch creator wallet as both the fee payer and an explicit signer.**
- The final targeted fetch covered 103 signatures: 101 mismatch-sell signatures plus four first-post-transition TradeEvent signatures. It reused 31 previously fetched transactions, retrieved the remaining 72, and completed with zero RPC errors and zero missing transactions.
- The four first-post-transition trade transactions contained no explicit creator-update instruction in their logs. A separate transaction was found between the old-creator and new-creator event slots for one mint: Pump instruction **MigrateBondingCurveCreator**, at slot 486180371, for mint `HogErz5odGwja393kYo6urLATiF8a1NB391dwhkKpump`. It falls between the last old-creator TradeEvent at slot 486180209 and the first new-creator TradeEvent at slot 486180464.
- The transaction was paid for and explicitly signed by launch creator `3GiHuGGMKFq1nzymH4gSMR5Yf672MQCHHgBnsHqscmFu`. The instruction's third account is the fee-sharing `sharing_config` account (not a creator-wallet account); the emitted `MigrateBondingCurveCreatorEvent` was decoded from the transaction's Program data. Its `old_creator` is the launch creator, and in this transaction `new_creator == sharing_config == 8tMjf7qdkSPPeof13vN8nEA1VZRkdM8mKERM5DDdzmuw`, matching the subsequent TradeEvent creator field. The transaction also invokes fee-sharing configuration and fee-share update instructions. This confirms an on-chain creator migration and that the post-migration TradeEvent creator field can represent the fee-sharing config address rather than the original creator wallet.
- This example mint had only two TradeEvents in the captured tape and no launch-creator sells, so it proves the migration mechanism exists but does not directly establish that every one of the 121 mismatch sells on the other 24 mints followed the same instruction.
- First-pass history scan: 52 address queries, 50 returned the 1,000-signature page limit, one bonding-curve query was rate-limited, and 11 transaction lookups failed. One migration instruction was found; 24 intervals had no separate non-TradeEvent candidate in the returned window. These are coverage limitations, not evidence that the other 25 transitions did not migrate. A paginated retry is underway.

This is direct transaction evidence, not merely a creator-field association: every sell in the mismatch set was signed by the original launch creator wallet even though the current TradeEvent creator field had changed. The separate MigrateBondingCurveCreator example shows one concrete on-chain mechanism: the emitted event maps the old creator to a new creator value that, in this sample, is the fee-sharing config address. Whether the same migration instruction explains all other transitions remains under investigation. It does not prove common beneficial ownership for any other wallet. Keep launch creator, fee-sharing config, current creator field, transaction signer, and beneficial-control inference as separate evidence classes.

## Interpretation

The old rule user != current TradeEvent creator overstates independent external selling when the creator field changes after launch. Session 5 is materially affected: 3/17 v3 and 7/28 v5 rolling-flow flags disappear when launch creator and already-observed creator identities are excluded. The complete signer check confirms that all 121 mismatch sells in the session-5 sample were signed by the original launch creator.

This is a data attribution correction, not a trading edge. Preserve three separate measures in future experiments:
- raw row-level external flow (the historical baseline);
- launch-creator-only external flow; and
- point-in-time launch-plus-observed-creator-filtered external flow.

Do not use the flow flag as a standalone entry filter or exit trigger. Do not infer that all wallets sharing a funding source or creator-field relationship are commonly controlled. Keep launch identity, current creator identity, transaction signer, funding provenance, and beneficial-control inference as separate evidence classes.

## Reproducibility

- Flow audit: `analysis/adaptive_v5_creator_flow_window_audit.py`
- Archived + targeted signer audit: `analysis/session5_creator_identity_signer_audit.py`
- Targeted transaction fetch: `analysis/fetch_session5_creator_transition_transactions.mjs`
- Creator-migration event decoder: `analysis/trace_session5_creator_update_transactions.mjs` (decodes the Pump event's mint, bonding curve, sharing config, old creator and new creator fields; see [Pump.fun instruction account schema](https://carbon.sevenlabs.org/decoders/pumpfun) and [Helius event schema](https://www.helius.dev/parsed-data/pump-fun/program)).
- Tests: `tests/test_adaptive_v5_creator_flow_window_audit.py`, `tests/test_session5_creator_identity_signer_audit.py`, and `analysis/test-session5-creator-transition-rpc.mjs`
- Session 4 workflow: [52073383714](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52073383714)
- Session 5 workflow including full targeted signer check: [52075095294](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52075095294)
- First creator-transition history scan: [52076262396](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52076262396) and filtered repeat [52076610388](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52076610388); both found the same single MigrateBondingCurveCreator candidate with the coverage limits described above.
- Validation: [52077571627](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52077571627), 188 Python tests plus Node parser tests passed.

No strategy rule is promoted. Session 6 remains sealed; live signing/trading remain disabled.
