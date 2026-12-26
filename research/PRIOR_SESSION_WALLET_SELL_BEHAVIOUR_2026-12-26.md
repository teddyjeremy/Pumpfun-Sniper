# Prior-session wallet sell behaviour versus current launch outcomes — 2026-12-26

## Question

Does a wallet's earlier first-10-second selling behaviour provide useful context when it reappears on a new launch? The aim is not to copy historically profitable wallets. It is to detect wallets that repeatedly buy and then distribute quickly, and test whether their presence changes the risk of an early launch move.

## Reproducibility

- Analysis: \`analysis/test-prior-wallet-sell-behaviour.py\`
- Tests: \`tests/test_prior_wallet_sell_behaviour.py\`
- Workflow: [run 51962057363](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51962057363), successful.
- Artifact: [17917351638](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51962057363/artifacts/17917351638).
- Prior session: December 25 07:51 UTC, raw artifact from collection run \`51750382583\`.
- Current session: December 26 11:13 UTC, raw artifact from collection run \`51939600353\`.
- No new Helius collection calls were made.

## Method

1. Build each wallet's historical profile using only its first 10 seconds of observed SOL-quoted activity in the December 25 session.
2. Require at least one buy, at least two total events and nonzero token volume before a wallet receives a profile.
3. Define historical sell fraction as \`sold token amount / (bought token amount + sold token amount)\`. This is observed token-volume behaviour, not realised PnL or intent.
4. In the December 26 session, measure only the first 10 seconds of each normal-mode SOL-quoted mint.
5. Calculate the current mint's SOL net flow, early sell share, proportion of activity from previously profiled wallets, and SOL-volume-weighted historical sell fraction of those wallets.
6. As an outcome diagnostic, compare the last available virtual-reserve price mark in the first 10 seconds with the last recorded virtual-reserve price mark later in the session.

The future mark is not used as a feature. It is an outcome diagnostic only.

## Coverage

| Item | Result |
|---|---:|
| Prior-session wallets with usable early sell profiles | 187 |
| Current mints with a post-10-second mark | 86 |
| Current mints with at least one previously profiled wallet | 46 |
| Mints with at least one early event from a prior wallet whose historical sell fraction was at least 50% | 15 |

The 46-mint subset is the relevant sample for the historical-wallet comparison. This is a small sample, not a broad estimate of wallet skill.

## Results

| Relationship | Spearman rank correlation with post-10s reserve-mark return |
|---|---:|
| Historical sell fraction of current early wallets (SOL-volume weighted) | **-0.468** (46 mints) |
| Current first-10s net SOL flow | -0.765 (46 mints) |
| Historical sell fraction, controlling for first-10s net SOL flow (partial Spearman) | **-0.336** (46 mints) |

Among the 15 mints where at least one high-prior-sell wallet (historical sell fraction ≥50%) participated in the first 10 seconds, the median later reserve-mark return was **-38.80%**. For the 71 mints with no such participant, the median was **-6.35%**.

This is a notable adverse association. The partial rank correlation remains negative after controlling for early net SOL flow, suggesting the wallet-history feature may contain information beyond the aggregate net-flow measure in this small sample. It is not a causal estimate, significance test, or out-of-sample confirmation.

## Interpretation for dynamic rules

The finding supports a risk-context hypothesis, not a copy-trading signal:

- A launch can show positive early buying while the early buyer cohort contains wallets that historically sell a large fraction of their acquired tokens quickly.
- That combination may indicate fragile demand: observed early buy pressure could be inventory being accumulated for rapid distribution rather than durable participation.
- A future adaptive entry/risk model could test a penalty based on the share of early SOL volume contributed by historically fast-distributing wallets.
- The feature should be point-in-time, use only prior sessions, and decay as wallet evidence becomes stale. Unknown wallets must remain unknown, not be treated as low-risk.
- Do not use the 50% cut as an approved threshold. The continuous historical sell fraction is the primary research feature; the cut is shown only to make the cohort comparison readable.

## Limitations

- Only two sessions are used: one prior session and one current session.
- The outcome is a ratio of receipt-time virtual-reserve marks. It is not a continuous exact reserve-chain path, a sell quote, or an executable return.
- Session 5 contains some non-SOL quote candidates; the analysis excludes them.
- Receipt time is not block execution time. Archived TradeEvent transaction indexes are null, so same-slot order remains unresolved.
- Wallet profiles are based on first-10-second token amounts observed in one prior session. They do not include complete wallet history, token transfers, inventory carried into the window, or trades outside the capture.
- The 46 mints are not independent in the statistical sense if the same wallets recur across several mints.
- Creator attribution remains separate and unresolved as a time-varying field. This experiment does not label creator wallets as traders or infer common ownership.

## Decision and next experiment

**Do not promote this as an entry filter or exit rule.** Keep it as a candidate participant-risk feature.

Next:
1. Rebuild historical wallet sell profiles using all four sessions that precede the untouched sixth session, strictly as-of each candidate decision time.
2. Measure sell fraction, time-to-first-sell, partial versus near-full distribution, re-buy after sell, and cross-mint recurrence separately.
3. Compare market/flow-only, wallet-only and combined models on the same exact-chain executable outcome cohort, with coverage and unresolved paths retained.
4. Test whether the feature improves downside-risk detection and dynamic stop placement without simply rejecting every volatile launch.
5. Freeze the feature definition before evaluating it on the sixth session.