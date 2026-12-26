# Five-Session Wallet and Creator Participant Profiles

Date: 2026-12-26
Input: five archived Parsed Streams sessions from 2026-12-22 through 2026-12-26
Reproducible builder: analysis/build-participant-profiles.py

## Scope and data

The profile builder processes the five archived session directories and their launches.jsonl and trade_events.jsonl files. It creates retrospective wallet and declared-creator profiles, per-mint creator observations, and a receipt-time-as-of wallet feature table.

Coverage:
- 24,422 compact TradeEvent rows.
- 4,365 launch records.
- 6,364 distinct wallets observed as TradeEvent users.
- 6,657 distinct wallet addresses when launch create-payers are also included (payer-only wallets are not necessarily traders in these files).
- 1,249 distinct launch-record creator addresses (legacy field; treated as the declared creator argument for this archive pending exact source-version confirmation).

## Wallet recurrence

- 471 of 6,364 trade wallets appeared in at least two sessions.
- 151 appeared in at least three sessions.
- 25 appeared in all five sessions.
- 1,825 wallets traded at least two distinct mints.
- 378 wallets traded at least five distinct mints.
- 140 wallets traded at least ten distinct mints.

These are recurrence and activity measures only. They do not establish profitable performance, skill, capital size, common ownership, or future predictive value. Gross quote/SOL amounts in the profile CSV are raw event amounts and are explicitly not PnL.

## Declared creator recurrence

- 1,249 distinct creator addresses appeared in launch records.
- 124 appeared in at least two sessions.
- 40 appeared in at least three sessions.
- 6 appeared in all five sessions.

Creator recurrence gives us a practical cohort for follow-up work, but it is not a creator-quality or rug-risk score. A creator that repeatedly launches many coins may be a service, deployer, automation wallet, or another role; the present data does not identify which.

## Launch payer versus declared creator

Across the 4,365 launch records where both fields were available:
- 32 launch records had a create payer different from the declared creator argument.
- 4,333 had the same value.

This is consistent with Pump.fun's documented ability for the create instruction's user/payer and creator argument to differ. Do not collapse them into one identity.

## TradeEvent creator versus launch creator: mint-level diagnostics

Across 24,422 TradeEvent rows:
- 15,273 rows (62.53%) matched the launch-record creator field.
- 9,149 rows (37.47%) differed.

At mint level, 1,593 session/mint pairs had at least one TradeEvent:
- 1,220 had a first observed TradeEvent creator matching the launch creator field.
- 373 had a first observed TradeEvent creator that differed.
- 186 mints had more than one distinct TradeEvent creator value during the observed session.
- 185 mints began with a TradeEvent creator matching the launch creator field and later showed a different value.
- 372 of the 373 first-observed mismatches had only one distinct TradeEvent creator value in the captured rows.

The 185 observed within-capture changes strongly support treating the TradeEvent creator as a time-varying field. The 372 first-observed mismatches cannot be resolved from these archived files alone: possible explanations include a creator update before the first captured trade, incomplete observation, or an unresolved decoding/field-semantic issue. Do not label them as parser errors or fraud.

Per-session row-level equality rates:
| Session | TradeEvent rows | Mismatch rows | Equality rate |
|---|---:|---:|---:|
| 2026-12-22 14:35 UTC | 2,757 | 804 | 70.84% |
| 2026-12-22 16:19 UTC | 1,981 | 551 | 72.18% |
| 2026-12-22 17:19 UTC | 2,895 | 1,289 | 55.46% |
| 2026-12-25 07:51 UTC | 6,220 | 2,281 | 63.33% |
| 2026-12-26 11:13 UTC | 10,569 | 4,224 | 60.04% |

The equality rates are diagnostics only, not a correctness score.

## Generated outputs

The builder writes:
- wallet_profiles_retrospective.csv — per-wallet activity, recurrence, buy/sell counts, first/last receipt time, creator-value diversity and session counts.
- declared_creator_profiles_retrospective.csv — per-declared-creator launch recurrence, mint count, first/last receipt time and payer diversity.
- mint_creator_observations.csv — per session/mint launch creator, create payer and all observed TradeEvent creator values.
- wallet_event_features_asof_receipt_time.csv — per-event wallet history features using only events with strictly earlier local notification receipt times.
- participant_profile_summary.json — machine-readable coverage and summary metrics.

## Leakage and evidence controls

- The as-of table batches all events with the same receipt timestamp and computes their features from strictly earlier receipt timestamps. It does not sequence events that share a timestamp.
- Receipt time is not block time and is not guaranteed execution order.
- Archived TradeEvent transaction_index values are null, so same-slot ordering is unresolved. Do not use receipt-time ordering to infer same-slot execution sequence.
- The as-of features are a safer starting point for participant-history experiments, but they are still receipt-time features, not perfect chain-time features.
- The retrospective profile tables include the full observed future of each wallet/creator and must not be used as point-in-time model inputs.
- No realized PnL is computed. No beneficial ownership, wallet skill, creator quality, or causal relationships are inferred.
- Raw transaction detail was selectively retained in the collector. Absence of a transfer/funding edge in raw_transactions.jsonl is not evidence that no such edge exists.

## What this changes in the research plan

We now have a reproducible, multi-session participant profile layer rather than only aggregate recurrence counts. The strongest current findings are:
1. A non-trivial repeat-wallet cohort exists across sessions (471 wallets in at least two sessions).
2. A smaller repeat-deployer cohort exists (124 declared creators in at least two sessions).
3. Creator identities must be modeled as multiple roles and a time-varying state, not a single canonical wallet.
4. Wallet and creator recurrence are candidate features to test, not edges to assume.

## Next experiments

1. Validate the updated collector syntax and schema, then run a short capture to confirm the explicit creator_arg, create_payer and trade_event_creator fields.
2. Validate creator-update instruction capture against successful transactions and corresponding SetCreator / AdminSetCreator / migration / CTO events. Never apply failed instructions.
3. Build point-in-time creator-history features analogous to the wallet as-of table.
4. Join direct funding/transfer edges only from transactions actually present in the selective raw subset; label coverage and confidence.
5. Reconstruct wallet outcomes only on exact reserve paths with event-specific fees and realistic execution delay. Do not rank wallets using raw gross volume.
6. Test wallet recurrence, declared creator recurrence, creator-state changes, funding graph, and trade-flow features separately and in combination on chronological holdouts with cold-start controls.

## Status

- Five-session descriptive profiles: completed.
- Receipt-time-as-of wallet feature export: completed, with ordering caveats.
- Creator identity semantics: documented in the separate creator semantics report.
- Creator update event reconstruction: pending fresh-run validation and decoder coverage.
- Wallet profitability / skill ranking: not established.
- Creator quality / risk ranking: not established.
