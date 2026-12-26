# Entry-time market and participant context alignment audit — sessions 4–5 (2026-12-27)

## Executive conclusion

I joined the existing 17 receipt-time causal dynamic features to the actual session-4 and session-5 adaptive-v3 entry attempts. For each entry, the feature snapshot was selected strictly before the recorded entry time; the entry-time snapshot itself was excluded to prevent the entry event leaking into its own predictors.

**No feature or combined score is promoted.** The most encouraging descriptive pattern is that broader participation (effective buyer count / unique-buyer rate) has a weak positive rank association with subsequent v3 return after ranking within each session. The association is small, does not survive multiple-testing correction, and does not turn the underlying trades profitable. Net-buy-depth itself is essentially uncorrelated after session stratification. Several apparent single-session relationships reverse or disappear in the other session.

This is a feature-alignment diagnostic on entries already admitted by the baseline, not a causal model, an independent holdout, or proof that adding a feature improves portfolio PnL.

## Inputs and reproducibility

- Five-session dynamic-feature / walk-forward artifact: 17912755706, specifically the imported session-4 and session-5 dynamic_features.jsonl files.
- Ungated point-in-time creator-history entry artifact: 17931775348, creator-prior-sell-history-ungated.json.
- Creator-history workflow: [51998047473](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51998047473).
- Script: analysis/entry_context_incremental_audit.py.
- Tests: tests/test_entry_context_incremental_audit.py.

The audit takes the latest 500-ms receipt_time_causal feature snapshot with snapshot_ms strictly less than entry_ms. It does not use future snapshots or the snapshot at the exact entry timestamp. Feature correlations are computed only on resolved entries. Unresolved positions and capacity abstentions remain separately counted; they are not silently converted into losses, wins, or flat positions.

## Coverage and outcome quality

| Session | Entry attempts | Joined to prior snapshot | Resolved joined | Wins / losses | Unresolved joined | Capacity abstentions |
|---|---:|---:|---:|---:|---:|---:|
| Session 4 | 73 | 72 | 31 | 1 / 30 | 3 | 38 |
| Session 5 | 54 | 53 | 52 | 7 / 45 | 1 | 0 |
| **Total** | **127** | **125** | **83** | **8 / 75** | **4** | **38** |

Two entries had no eligible prior feature snapshot and were excluded from feature correlations. Among the 83 resolved feature-joined entries, the weighted mean v3 return was **-9.70%**. This is a very weak underlying outcome cohort; rank associations should not be mistaken for a profitable selection rule.

## Session-specific associations

Spearman correlation between each feature at the last strictly pre-entry snapshot and the subsequent adaptive-v3 net return:

| Feature | Session 4 (n=31) | Session 5 (n=52) |
|---|---:|---:|
| Net buy depth | -0.185 | -0.141 |
| Unique buyer rate | +0.233 | +0.080 |
| Effective buyers | +0.309 | +0.096 |
| Top buyer share | -0.398 | -0.074 |
| Largest buyer depth | -0.308 | -0.183 |
| Sell acceleration | -0.368 | -0.163 |
| Buy-flow decay | -0.132 | -0.333 |
| Creator net sell | -0.284 | -0.178 |
| Price impact | +0.227 | -0.079 |
| Same-slot buyer breadth | +0.123 | +0.138 |
| Wallet recurrence | +0.013 | -0.072 |

The table shows why single-session feature selection is dangerous: top-buyer concentration looks adverse in session 4 but nearly disappears in session 5; price impact changes sign; the most negative buy-flow-decay association is concentrated in session 5. The weakly positive direction for effective buyers, unique buyer rate and same-slot breadth is more consistent, but still not decisive.

## Session-stratified pooled check

To avoid session-level differences dominating the result, I ranked each feature and the outcome within each session, then pooled those within-session ranks. This is not a fully independent out-of-sample test, but it is a useful check against a simple between-session location/scale effect.

| Feature | Stratified pooled Spearman (n=83) |
|---|---:|
| Effective buyers | +0.240 |
| Unique buyer rate | +0.208 |
| Same-slot buyer breadth | +0.207 |
| Buy acceleration | +0.186 |
| Net buy depth | -0.016 |
| Top buyer share | -0.038 |
| Sell acceleration | -0.028 |
| Buy-flow decay | -0.051 |
| Wallet recurrence | +0.087 |
| Creator net sell | -0.061 |

Effective buyers had a nominal two-sided Spearman p-value of about 0.029 and negative-net-flow had about 0.023, but after Benjamini–Hochberg correction across the 17 feature tests the smallest adjusted q-value was about **0.223**. No feature survives the multiple-testing screen. The weak breadth pattern is a candidate for future confirmation only.

## Creator history and wallet recurrence interpretation

The prior-seller creator flag was also joined at entry time. In session 5, prior-seller creators accounted for 12 resolved entries (1 win / 11 losses, mean -12.42%); first-time creators accounted for 40 resolved joined entries (6 wins / 34 losses, mean -9.30%), with one additional first-time entry unresolved. Session 4 had only one resolved prior-seller entry and 30 resolved first-time entries in the feature-joined subset. These small, session-dependent differences do not establish a creator-history PnL edge.

The wallet-recurrence feature showed little rank association with v3 return in either session (+0.013 session 4; -0.072 session 5; stratified pooled +0.087). This does not disprove wallet intelligence generally: this one aggregate recurrence measure is not wallet skill, historical sell fraction, direct funding evidence, or beneficial ownership.

## Decision

1. **Do not add a fixed buyer-count threshold, top-buyer-share veto, creator-history veto, or recurrence bonus.**
2. Keep effective buyer count, unique buyer rate and same-slot breadth as candidate continuous context features, not as entry signals. They need an independent chronological confirmation and an executable portfolio replay before any sizing or risk-control change.
3. Do not interpret net buy depth as a standalone edge. Its session-stratified pooled association is effectively zero in this admitted-entry sample.
4. Keep creator intelligence, wallet history, market/curve flow and direct funding-network evidence as separate feature families until their incremental contributions can be measured without leakage.
5. The next experiment should compare a frozen market/curve-flow baseline with one added feature family at a time on the same chronological exact-chain entry universe, while carrying unresolved outcomes and capacity-abstained candidates separately. Do not open session 6 for tuning; preserve it for later confirmation.

## Limitations

- Only two strategy sessions and 83 resolved feature-joined entries; the same wallets and creators can recur, so observations are dependent.
- Entries were already selected by the baseline. This sample cannot estimate how abstained candidates would have performed or whether a new filter improves the full portfolio.
- Adaptive-v3 exit returns are the outcome label. They are not independent market outcomes and can reflect the existing exit policy.
- Feature and entry timestamps are receipt-time based, not exact transaction execution order. The strict prior-snapshot rule reduces leakage but cannot eliminate receipt-time ordering uncertainty.
- Seventeen features were screened. No multiplicity-adjusted association was statistically persuasive.
- No causality, wallet ownership, creator intent, or executable edge is established.
- Session 6 remains untouched. No live signing or real-money execution.
