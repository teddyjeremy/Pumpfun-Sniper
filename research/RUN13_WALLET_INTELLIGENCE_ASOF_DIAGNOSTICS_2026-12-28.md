# Run 13 wallet-intelligence as-of diagnostic — 2026-12-28

**Source:** Existing Run 13 launch and TradeEvent archive, paired with exact reserve-chain decision positions. No new RPC, collection or historical backfill was performed.

## Coverage audit

The paired decision set contains 41,966 decision states. Reconstructing the external-wallet cohort from each decision's exact chain prefix produced:

| Measure | Result |
|---|---:|
| Decision states | 41,966 |
| Distinct external wallets observed | 6,314 |
| Decision-wallet associations | 5,179,278 |
| Associations with any prior archive trade before decision slot | 5,164,333 (99.71%) |
| Associations with prior activity on the current mint | 5,146,690 (99.37%) |
| Associations with prior activity on another mint | 1,919,567 (37.06%) |
| Decisions with external wallets | 41,504 |
| Decisions whose external wallets have no prior cross-mint history | 810 |

The high 99.71% any-history figure is mostly repeated activity on the same token. It must not be interpreted as 99.71% of wallets having independent prior trading histories. After excluding current-mint activity, only 37.06% of decision-wallet associations have observed cross-mint history in this archive.

Across decisions with at least one external wallet, the fraction with cross-mint history had:
- Mean: 50.14%
- Median: 54.55%
- P10: 8.70%
- P90: 90.74%

The join uses strict lower-slot history only. Every event in the decision slot is excluded because transaction_index is unavailable. A wallet with no earlier archive observation is not called new; its earlier activity may simply be outside the archive.

## Creator history coverage

The declared launch creator had at least one earlier observed launch on a different mint in this archive for 6,656 of 41,966 decision states (15.86%). Median prior other-mint launches was zero, P90 was one, and maximum was nine.

The current mint's own launch is excluded from the creator's prior-launch count. TradeEvent creator-role observations remain separate evidence and do not prove beneficial ownership.

## Interpretation

This is wallet-history coverage, not wallet quality. The module deliberately does not compute wallet win rates, profitability, insider status, bot labels or beneficial ownership. The archive contains one session, so lack of cross-mint history is not proof of a new or inexperienced wallet.

The first wallet context implementation separates:
- activity on the current mint before the decision;
- activity across other mints before the decision;
- prior launch count for the declared creator, excluding the current mint;
- history coverage and unknowns.

Funding/transfer relationships are not yet joined. The existing relationship graph is based on a partial raw-transaction subset and must be treated as incomplete evidence, with same-slot order ambiguity preserved.

## Next test

The next research question is whether cross-mint wallet context adds incremental information beyond the paired causal flow features (recent external net flow, top-buyer share and launch-creator selling). Evaluate this only with later chronological sessions, strict prior-slot joins, coverage-aware abstention and cluster-aware uncertainty. Do not turn these descriptive metrics into a wallet score or entry gate before that test.
