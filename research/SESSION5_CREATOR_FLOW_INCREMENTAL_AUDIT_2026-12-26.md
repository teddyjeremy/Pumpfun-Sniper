# Session-5 creator-flow incremental-value audit — 2026-12-26

## Question

Does the creator's observed net buying/selling during the first 10 seconds add useful information about the subsequent reserve-mark return, beyond the external early-flow baseline?

This is a participant-behaviour diagnostic, not a proposed trading indicator or creator-quality score.

## Data and method

- Session: 2026-12-26 11:13:48 UTC (session 5).
- The 10-second feature snapshot comes from the five-session walk-forward archive, artifact 17912755706, at `snapshot_ms=10000`.
- The outcome cohort is the existing session-5 86-mint later-mark dataset used in the four-session wallet-intelligence work. The outcome is a subsequent receipt-time reserve-mark return, not an executable fill or realized PnL.
- Joined by mint: 86/86 rows.
- Feature definition from `analysis/dynamic_first10_features.py`: `creator_net_sell = (creator sells SOL - creator buys SOL) / 30 SOL`. Positive means net creator selling; negative means net creator buying.
- Creator classification uses `TradeEvent.creator` and the observed trader wallet. Earlier creator-timeline research found creator-field discrepancies and multiple observed values, so this is provisional event-field classification, not a canonical beneficial-owner identity.
- Association uses Spearman rank correlation. The partial rank correlation residualizes both ranked variables against ranked early external net SOL flow. This is exploratory, not a causal estimate.
- No threshold was optimized and no sixth-session data was used.

## Results

| Feature | n | Spearman vs subsequent mark return |
|---|---:|---:|
| Creator net sell (positive = net selling) | 86 | +0.444 |
| External early net SOL | 86 | -0.818 |
| External unique-buyer rate | 86 | -0.778 |
| Effective external buyers | 86 | -0.763 |
| Largest-chain price impact | 86 | -0.615 |
| Prior-wallet recurrence count | 86 | -0.556 |
| Prior-session wallet sell fraction | 52 | -0.399 |

The raw creator-flow association is positive: in this cohort, more observed creator net selling is associated with a less-negative/larger subsequent mark return. That is not evidence that creator selling is bullish. Creator net sell is also correlated with early external net flow (Spearman -0.496), and the association collapses after controlling for ranked early external net SOL:

- Partial rank correlation: **+0.078** (n=86).

Creator-flow direction groups are small and unbalanced:

| First-10s creator flow | Mints | Median subsequent mark return |
|---|---:|---:|
| Net selling | 10 | -0.97% |
| Net buying | 65 | -17.17% |
| No net flow | 11 | -8.47% |

These group medians are descriptive only. The net-selling group has just 10 mints; the cohort is one session and the outcome is a reserve mark, not an executable exit. A few extreme observations also make means unstable.

## Interpretation

1. **No incremental creator-flow edge is established.** The raw rank association is largely redundant with early external net SOL flow; the partial rank correlation is close to zero.
2. **Do not use creator net selling as a bullish signal or a hard veto.** The observed association is not causal and the field identity is provisional.
3. **Keep creator intelligence broader than a single flow feature.** Historical creator launch outcomes, funding sources, fee-payer relationships, creator state changes and post-launch behaviour need separate point-in-time tests.
4. **Unknown creator identity remains unknown.** Do not silently treat a mismatched or absent TradeEvent creator as the launch creator.
5. The strongest session-5 univariate associations remain market/flow features, especially early external net SOL and unique-buyer rate. They are still exploratory and are not approved entry filters.

## Limitations

- One session and 86 mints; no independent holdout.
- Receipt-time ordering is not exact block-time ordering; transaction indexes are unavailable.
- Creator field semantics are not fully resolved. The timeline archive showed 16 first-observation mismatches among 135 mints with both creator sources, plus multiple observed creator values for some mints.
- Mark return is not executable PnL; fees, latency, sellability and unresolved paths are not represented by this correlation.
- Correlation and partial correlation do not prove causation or predictive stability.
- The 86-mint cohort overlaps the prior wallet-intelligence session-5 analysis; this is a new feature audit, not independent validation.

## Reproduction

Run:

```bash
python analysis/creator_flow_incremental_audit.py \
  --features-csv path/to/current_mint_features.csv \
  --dynamic-features path/to/dynamic_features.jsonl \
  --output /tmp/creator-flow-audit.json
```

The dynamic feature file must contain the 10,000 ms rows for session 5. The script joins by mint and fails closed if there are duplicate 10,000 ms rows for a mint.

## Decision

**Research status: descriptive association only; no rule promotion.** Retain creator-flow as a research dimension, but evaluate it only as an incremental feature over market/flow baselines on later independent sessions after creator identity and chain-time coverage improve.
