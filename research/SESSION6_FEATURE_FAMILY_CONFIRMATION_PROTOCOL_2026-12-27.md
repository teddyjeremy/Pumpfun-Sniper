# Session 6 feature-family confirmation — preregistered protocol

**Protocol version:** 1.0  
**Frozen before opening Session 6:** 2026-12-27  
**Status:** Do not execute until the creator-aware strict-chain replay correction is merged and the S1–S5 development replay has completed successfully.

## Purpose and scope

Session 6 is one independent confirmation session. This protocol tests whether the five already-defined, prior-only feature families retain their association with short-horizon executable replay outcomes after correcting external-wallet attribution.

This is **not** a strategy or live-trading approval. A replicated association is not sufficient to select coins or authorize entries. No threshold, feature combination, or new rule may be fitted to Session 6.

## Mandatory prerequisite: creator-aware outcome labels

The earlier `strict-chain-curve-replay.py` classified an external wallet by comparing it only with the per-TradeEvent creator field. That could misclassify the immutable declared launch creator after the TradeEvent creator role changes.

The corrected replay must:
- load `launches.jsonl`;
- use `creator_arg`, with the legacy launch `creator` field as fallback;
- never substitute the create payer for the declared creator;
- exclude both the declared launch creator and the per-TradeEvent creator role from external buys/sells;
- fail closed for a mint with no declared launch creator when a launch file is supplied;
- report known and missing launch-creator identity counts.

The same correction must be applied to the S1–S5 replay labels before Session 6 is opened. Historical feature snapshots remain unchanged; prior outcome labels and derived results are considered provisional until rebuilt.

## Frozen candidate universe

- Use every normal-mode mint with a valid first-2-second observation in the session.
- Use `screen_mode=all`; do not apply the frozen early impulse or v0.2 collection screen as an entry filter.
- Retain every candidate, including no-entry abstentions, missing/fragmented chain paths, entered-unresolved paths and resolved outcomes.
- Mayhem launches are excluded fail-closed.
- Do not stitch disconnected reserve components or infer order across gaps.
- Reconstruct the full exact-reserve chain first, then collapse same-signature events to the final same-mint transaction state for executable marks.

## Frozen entry and execution model

Use the same model as the S1–S5 prior-only feature-family experiment, with corrected launch-creator identity:

- Feature snapshot: 2,000ms after launch notification receipt.
- Entry: first successful external buy after the latest observed first-2s slot plus at least two slots, strictly before 10,000ms after launch.
- Entry quote: post-reserve state of the selected trigger event.
- Stake: $1, converted at $58/SOL.
- Pump fees: protocol plus creator fee basis points from the corresponding TradeEvent.
- Adverse slippage: 100 bps on each side.
- Network fee: fixed 65,000 lamports per entry and exit transaction, matching the prior S1–S5 feature-family replay.
- Exit: first later-slot state in the same exact linear reserve component reaching +8% net TP or -5% net SL before the hard deadline.
- Hard maximum hold: 60,000ms from entry. If neither TP nor SL has occurred, exit at the first observed later-slot state at or after entry + 60,000ms (`--max-hold-ms 60000`).
- The hard time exit takes priority over TP/SL if the first observed mark at or after the deadline also crosses a threshold.
- Exit observation horizon: use all available events in the retained session tape (`--exit-horizon-ms 0`) to locate the 60-second mark. No stale marks or disconnected states are used.
- Missing entry/exit fee schedules, entry quotes or a valid later-slot mark at/after the deadline remain unresolved. They are never converted to zero returns or losses.

This is a reserve-based constant-product paper approximation, not a Pump SDK quote, actual fill, or latency simulation. It does not model priority-fee variability, ATA/rent, failed landing, or all Pump fee components.

## Frozen feature families and directions

Use the exact definitions and directions in `analysis/entry_feature_family_walkforward.py`. No feature may be added, removed, renamed or reweighted for this holdout.

| Family | Features | Favourable direction |
|---|---|---|
| Market / curve | `price_impact`, `price_reclaim` | Higher |
| External flow | `net_buy_depth`, `buy_depth`, `sell_depth`, `buy_acceleration`, `late_net_flow`, `sell_acceleration`, `buy_flow_decay`, `negative_net_flow` | Demand/acceleration higher; selling/decay/negative flow lower |
| Participant | `unique_buyer_rate`, `effective_buyers`, `same_slot_buyer_breadth`, `top_buyer_share` | Breadth/diversity higher; concentration lower |
| Creator | `launch_creator_net_sell` | Lower declared launch-creator net selling |
| Chain observability | `connected_event_coverage`, `largest_chain_events`, `creator_identity_coverage` | Higher coverage |

The creator family is the declared launch creator only. The per-TradeEvent creator role remains separate. Wallet and creator addresses are observed roles, not claims about beneficial ownership.

## Prior-only normalization and holdout isolation

- Manifest order must be S1, S2, S3, S4, S5, then Session 6 as the final entry.
- S1–S5 are used only to calculate prior-session feature medians and robust scales.
- Minimum prior observations per feature: 30.
- Scale: 1.4826 × MAD; if zero, use IQR / 1.349; if still zero, use 1.0.
- Clip normalized values to [-4, +4].
- Family score: unweighted mean of available signed normalized features.
- Session 6 contributes no values to its own normalizer and is never pooled with S1–S5 for inferential statistics.
- Run the evaluator with `--evaluation-session` set to the exact Session 6 ID. The evaluator must report inferential results for Session 6 only.

## Statistical evaluation

For each of the five families, report:
- resolved sample size and positive/non-positive outcome counts;
- within-session Spearman correlation between family score and resolved net return (TP, SL and TIME exits);
- two-sided within-session permutation p-value using 2,000 permutations and the fixed per-family seeds in the evaluator;
- Benjamini–Hochberg q-value across all five family tests;
- within-session AUC only if both positive and non-positive net outcomes are present;
- feature-score coverage and the complete candidate / abstention / entry / unresolved / resolved accounting.

All five family tests are evaluated together. A family association is considered replicated only if its direction is positive, its two-sided permutation p-value is below 0.05, and its BH q-value is below 0.05. This is a feature-association result only; it does not prove that the family identifies winners or produces positive portfolio returns.

Resolved-only statistics are selected outcomes. No-entry and entered-unresolved cases must remain visible in the denominator and must not be treated as flat or profitable.

## Stop conditions and prohibited actions

Do not open Session 6 if:
- the corrected S1–S5 replay has not completed and been audited;
- the launch file is missing or creator identity coverage is not reported;
- reserve-chain reconstruction is ambiguous or the same-signature final-state rule is not applied;
- the holdout evaluator pools Session 6 outcomes with development-session outcomes;
- the artifact is incomplete or any required input is missing.

After Session 6 is evaluated once:
- do not change feature definitions, directions, normalization, entry timing, fees, slippage, TP/SL or sample inclusion;
- do not tune thresholds or combinations on Session 6;
- do not rerun variants to select a favourable result;
- record a failed or inconclusive result as such.

No new Helius/RPC collection, historical backfill, wallet signing or live trading is authorized by this protocol.

## Execution commands

The corrected strict-chain outcome replay must be run for each session with its matching launch file:

```bash
python analysis/strict-chain-curve-replay.py \
  --trade-events "$SESSION_DIR/trade_events.jsonl" \
  --reserve-chains "$SESSION_DIR/reserve-transition/reserve_chains.jsonl" \
  --launches "$SESSION_DIR/launches.jsonl" \
  --stake-usd 1 --sol-usd 58 --network-fee-lamports 65000 \
  --fee-bps 95 --fee-mode event --slippage-bps 100 \
  --screen-mode all --exit-horizon-ms 0 --max-hold-ms 60000 \
  --output "$SESSION_DIR/strict-chain-replay/all-event-slippage-100bps.json"
```

Build the manifest with S1–S5 first and Session 6 last, then run:

```bash
python analysis/entry_feature_family_walkforward.py \
  --manifest sessions-event-100bps-with-session6.json \
  --evaluation-session SESSION6_ID \
  --output session6-feature-family-confirmation.json
```

The output must state `scoring_scope=holdout_session_only` and `evaluation_session=SESSION6_ID`. Do not execute these commands against Session 6 until the prerequisite correction and S1–S5 rebuild are complete.
