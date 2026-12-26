# Cross-session wallet and creator recurrence — five archived sessions

Date: 2026-12-26  
Sessions: Dec 22 14:35 UTC, Dec 22 16:19 UTC, Dec 22 17:19 UTC, Dec 25 07:51 UTC, Dec 26 11:13 UTC.  
This is a descriptive identity-recurrence audit of the five available compact TradeEvent tapes and launch files. It is not a profitability or common-ownership analysis.

## 1. Combined coverage

| Session | TradeEvent rows | Launch records | Unique trader wallets | Unique traded mints |
|---|---:|---:|---:|---:|
| Dec 22 14:35 | 2,757 | 874 | 1,218 | 411 |
| Dec 22 16:19 | 1,981 | 629 | 906 | 324 |
| Dec 22 17:19 | 2,895 | 1,338 | 1,279 | 445 |
| Dec 25 07:51 | 6,220 | 992 | 1,705 | 278 |
| Dec 26 11:13 | 10,569 | 532 | 1,967 | 135 |
| **Total rows/records** | **24,422** | **4,365** | — | — |

Across the five sessions:

- 6,364 distinct trader wallets.
- 471 wallets appear in at least two sessions; 151 appear in at least three; 25 appear in all five.
- 1,825 wallets trade at least two distinct mints; 378 trade at least five; 140 trade at least ten.
- 1,249 distinct creator values occur in launch records.
- 124 creator values appear in at least two sessions; 40 in at least three; 6 in all five.
- 59 creator values appear on more than one launch record within the latest 15-minute session alone.

These recurring wallets and creators are now a concrete longitudinal research cohort. They should be profiled by launch sequence, not assigned a permanent reputation from raw frequency.

## 2. Wallet intelligence interpretation

The repeated-wallet cohort allows us to ask questions that a single 15-minute tape cannot answer:

- Does a wallet repeatedly enter early, or does it usually follow an established move?
- Does it scale in, distribute in stages, fully exit quickly, or hold through drawdowns?
- Does its buy/sell behaviour differ by creator, launch type, reserve depth, or market regime?
- Does it repeatedly participate in launches from the same creator cohort?
- Are its observed returns robust after reconstructing executable entry/exit quotes, event fees and realistic latency?
- Does its behaviour change between Dec 22, Dec 25 and Dec 26?

The event-level sums of `sol_amount` are gross observed flow, not wallet capital, balance, profit or loss. A wallet with 100 SOL of turnover may have recycled the same capital repeatedly. Do not rank wallets by gross turnover or buy/sell count as a proxy for skill.

A preliminary recurrence table can be generated from the five session files, but a proper wallet skill score must use only events and outcomes available before each decision time. The Dec 26 tape has full-session compact capture, while earlier tapes have different capture horizons and metadata; comparisons must include a per-session coverage flag.

## 3. Creator intelligence interpretation

Creator recurrence is a distinct and useful dimension. Six creator values appear in all five sessions, and 40 appear in at least three sessions. This gives a stable candidate set for creator-history research.

For each recurring creator, the next audit should reconstruct:
- launches per session and inter-launch spacing;
- normal versus Mayhem/unknown launch modes;
- initial distribution and early holder concentration where source data supports it;
- creator-associated wallet and funding relationships from direct transaction evidence;
- creator/associated-wallet selling relative to demand, reserves and launch age;
- lifecycle outcomes and migration where observable;
- false attribution risk caused by the unresolved difference between launch creator fields and TradeEvent creator fields.

The creator value in the launch record and the creator value in TradeEvent are not yet proven to mean the same thing. Across sessions, exact equality rates were:

| Session | TradeEvent rows | Exact creator match to launch record |
|---|---:|---:|
| Dec 22 14:35 | 2,757 | 70.8% |
| Dec 22 16:19 | 1,981 | 72.2% |
| Dec 22 17:19 | 2,895 | 55.5% |
| Dec 25 07:51 | 6,220 | 63.3% |
| Dec 26 11:13 | 10,569 | 60.0% |

This repeated mismatch is not a one-off in the latest collector. Preserve the two source fields separately and investigate their IDL semantics before using either as canonical creator attribution. A mismatch may reflect different role semantics rather than a bad wallet identity; the available evidence does not settle that question.

## 4. Important causal and data-quality controls

- Session recurrence is retrospective descriptive evidence. For a historical decision, a wallet/creator profile may include only sessions and events that occurred before that decision.
- The sessions have different capture horizons and raw transaction retention policies. A missing wallet or relationship in one session is not proof of absence.
- TradeEvent `transaction_index` is null in all five tapes. Do not infer exact same-slot order from line order or receipt timestamp.
- All timestamps are local confirmed-notification receipt times, not execution timestamps.
- The raw transaction subset is selective. Funding/transfer edges are positive evidence only when directly observed; absence is not negative evidence.
- Co-arrival, repeated co-buying, similar sizing and shared timing are behavioural correlations, not proof of common ownership or control.
- No wallet P&L or creator success score is established by this recurrence audit.

## 5. Next experiments

1. Build reproducible wallet and creator profile tables across the five sessions, with first/last seen, sessions observed, distinct mints, buy/sell counts, size distributions, and data-coverage flags.
2. Create chronological as-of profiles: replay each session in order and calculate wallet/creator features without future-session leakage.
3. For wallets with repeated launches, reconstruct per-mint executable outcomes only where exact reserve paths and fee fields support them; keep unresolved outcomes separate.
4. Compare returning-wallet behaviour against cold-start wallets on unseen launches.
5. Build creator launch cohorts and test whether creator history improves prediction of launch survival, distribution, sell pressure and executable outcomes.
6. Add typed wallet-to-wallet and wallet-to-creator funding/transfer edges only from observed transaction evidence; keep behavioural edges separate.
7. Test incremental value of wallet-only, creator-only, relationship-graph-only and combined features against the market-flow-only baseline.

## Conclusion

We now have a measurable longitudinal cohort: 471 wallets recur across at least two sessions, and 124 creator values recur across at least two sessions. This is enough to begin structured wallet and creator histories. It is not enough to declare any wallet profitable or any creator trustworthy. The next stage is point-in-time profiling and outcome reconstruction, with explicit treatment of creator-field semantics, event ordering and uneven capture coverage.
