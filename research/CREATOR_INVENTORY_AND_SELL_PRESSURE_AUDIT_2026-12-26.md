# Creator inventory and sell-pressure audit — gated sessions 4–5 (2026-12-26)

## Executive conclusion

The gated portfolio replay exposed a participant-behaviour feature that the current external-flow logic deliberately excludes: **the launch creator's own token inventory and sells**.

Across the gated entry cohorts, seven resolved positions had a creator sell after entry and at or before the adaptive-v3 trigger. In all seven cases, the creator's sell was the trigger event in the unique reserve chain. Six positions lost money; one session-5 position still exited profitably. Creator sells were often the dominant sell-side flow in the trigger slot.

This is a strong reason to keep creator flow separate from external trader flow. It is not yet a validated veto or entry rule: the cohort is tiny, and a creator sale can itself cause the price gap before a bot can react.

## Reproducibility

- Workflow [51996822538](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51996822538) succeeded.
- Artifact [17931031920](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51996822538/artifacts/17931031920).
- Script: `analysis/creator_inventory_sell_pressure_audit.py`.
- Tests: `tests/test_creator_inventory_sell_pressure_audit.py`.
- Inputs:
  - Session-4 launch metadata from raw artifact 17836143698.
  - Session-4 final recovered combined TradeEvents and exact reserve chains from artifact 17929202744.
  - Session-5 launch metadata and TradeEvents from raw artifact run 51939600353.
  - Session-5 exact reserve chains from artifact 17929278445.
  - Gated portfolio outcomes from artifact 17929079997.
- Creator identity is considered confirmed only when the launch record's `creator` and `create_user` fields match. The TradeEvent creator field alone is not treated as canonical.

## Creator identity and selling coverage

| Metric | Session 4 | Session 5 |
|---|---:|---:|
| Launch records | 992 | 532 |
| Creator / create_user matches | 978 | 528 |
| Identity mismatches | 14 | 4 |
| Launches with at least one creator trade | 265 | 126 |
| Launches with at least one creator sell | 80 | 90 |

Among gated entry attempts, 26/28 session-4 entries and all 6 session-5 entries had a confirmed creator launch-buy event. Median creator launch-buy amount was 12.20 SOL in session 4 and 9.88 SOL in session 5. This launch-time buy is part of the create transaction; it is not automatically evidence of discretionary accumulation or skill.

## Creator sells at the adaptive-v3 trigger

| Session | Resolved entries with creator sell after entry through trigger | Wins | Losses | Mean net return | Median net return | Worst |
|---|---:|---:|---:|---:|---:|---:|
| 4 | 5 | 0 | 5 | -19.31% | -10.84% | -54.54% |
| 5 | 2 | 1 | 1 | +3.00% | +3.00% | -7.03% |
| Combined | 7 | 1 | 6 | -12.94% | -9.95% | -54.54% |

In all seven cases:
- The trigger event itself was a sell by the confirmed launch creator.
- The creator accounted for 57.0%–100% of the SOL sold in that trigger slot; six of seven accounted for 100%.
- The creator sell moved the reserve-derived price down by approximately 2.19%–50.11% in the trigger event.

The no-creator-sell-through-trigger group had 11 resolved exits (3 wins / 8 losses), mean -3.27%, median -6.73%. This is descriptive only; the sample is small and selection-biased.

## Detailed case: creator-originated liquidity shock

Mint: `6Fd5qru6UkchBHQggaabYDWBy46FNDNz97EtgTBhpump`

The raw launch record confirms the same wallet as both `creator` and `create_user`. Its launch-time create transaction included a buy:

- Creator bought 310,230,569 tokens for 12.201481480 SOL.
- This represented approximately 28.9% of the initial 1.073 quadrillion virtual token reserve and 40.7% of the initial 30 SOL virtual SOL reserve.
- The bot's entry occurred later, while this creator inventory remained unsold.
- The creator subsequently sold the same 310,230,569 tokens for 12.667833173 SOL gross, approximately 0.46635 SOL more than the launch-time buy amount before fees and other costs.
- The creator's sell represented 99.4% of all SOL sold in the trigger slot.
- The creator's sell event moved the reserve-derived price down approximately 50.11%.
- Adaptive v3's observed net mark moved from -6.11% to -54.53% across the reserve-state gap; the final exit was -54.54%.
- On the same gated entry, fixed +8/-5 exited earlier at approximately -6.85%, before the creator's large sale. V3's adaptive protective boundary remained looser than the fixed stop and did not exit before the shock.

This is a documented creator inventory exit, not an inference from a wallet cluster. It does not prove malicious intent.

## What this says about creator inventory versus creator selling

The seven sell-trigger cases had creator launch buys ranging from roughly 1.95 to 16 SOL and pre-entry token positions from approximately 4.4% to 34.8% of the initial virtual token reserve.

The median creator launch-buy amount was similar in the sell-trigger group and the group without a creator sell at trigger. Therefore, **creator inventory size alone did not separate the groups in this small sample**. The observable sell event and its share of contemporaneous sell flow were more directly associated with the adverse trigger.

This suggests two distinct research features:
1. **Creator inventory exposure:** how much unsold token inventory the creator holds when the bot considers entry.
2. **Creator sell-pressure event:** whether the creator begins selling after entry, how much they sell relative to reserve depth, and what share of the trigger-slot sell flow they account for.

Do not merge creator sells into the external-wallet net-flow feature. Keep the streams separate so their incremental value can be tested.

## Strategy implications — hypotheses, not approved rules

- Add a separate creator inventory state to the participant-intelligence layer, with confidence based on matching launch creator fields.
- Track creator token balance from launch-time buy and subsequent creator sells, rather than treating every create-transaction buy as ordinary discretionary buying.
- When a creator sell begins, update the risk state, prohibit adding exposure until flow stabilizes, and test an immediate next-successor exit on matched entries.
- Test whether creator inventory concentration plus historical creator sell behaviour adds value beyond market/curve and external-flow features.
- Do not hard-veto every creator buy or creator sell. One of the seven creator-sell trigger cases still exited profitably, and the sample is small.
- For large creator inventory at entry, test dynamic size reduction / confirmation requirements rather than assuming the creator will sell.

## Next experiments

1. Reproduce creator inventory and sell-event features on more sessions, preserving launch identity mismatches as unknown.
2. Build point-in-time creator profiles from earlier launches only: prior sell frequency, time-to-first-sell, sold-token fraction, and repeat-launch behaviour.
3. Compare creator sell pressure with external sell flow and reserve depth on identical entries; report incremental value and false alarms.
4. Test a creator-sell-aware exit against fixed and v3 exits on matched entries, including trigger-to-fill gaps and cases where creator selling starts only at the price shock.
5. Keep session 6 untouched until feature definitions and evaluation metrics are frozen.

## Limitations

- Only gated sessions 4 and 5; seven creator-sell trigger cases.
- Session 4 has 3 unresolved positions and 11 capacity abstentions; session 5 has 2 unresolved positions.
- Same-slot ordering relies on unique reserve-chain continuity where transaction_index is missing; exact wall-clock ordering is unavailable for some recovered events.
- Creator / create_user mismatch remains for 14 session-4 and 4 session-5 launch records; those identities are not treated as confirmed.
- A creator sell can itself create the price shock; a reactive stop cannot guarantee avoidance of that first impact.
- Constant-product reserve quote approximation, not official Pump SDK quote.
- No live signing or real-money execution.
