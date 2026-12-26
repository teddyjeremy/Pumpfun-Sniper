# Matched intelligence layers against exact-chain replay outcomes — 2026-12-26

## Research question

At a strictly pre-entry snapshot, which intelligence layer has measurable association with later exact-reserve-chain TP/SL outcomes: market/curve state, external flow, wallet history, or creator flow? Does wallet or creator information add rank information after controlling for basic external flow?

This is a diagnostic audit, not a strategy optimization or a promotion of any feature into a bot rule.

## Frozen comparison

- Data: five-session walk-forward archive, workflow artifact `17912755706`.
- Snapshot: exactly **2,000 ms**. Later 2.5s–10s snapshots are excluded because the replay's hypothetical entry may occur immediately after the first-two-second observation window. This avoids using post-entry information.
- Outcomes: existing strict exact linear-reserve-chain replay, `all-event-slippage-100bps.json`; entry cohort and exit rules are unchanged.
- Costs: event-specific protocol + creator fees, 100 bps adverse slippage on each side, fixed network fee and constant-product curve approximation.
- Outcome statuses: TP, SL or unresolved. Unresolved paths remain unresolved; no stale mark is substituted.
- The comparison is matched by mint within session: a row requires both the 2-second feature snapshot and a replay trade.
- Correlations are calculated on resolved trades only and are explicitly subject to selection bias. Partial rank correlations control for `net_buy_depth` and `unique_buyer_rate`.

## Cohort and coverage

| Session | Matched | No-entry abstentions | Entry attempts | Resolved | Unresolved after entry |
|---|---:|---:|---:|---:|---:|
| 1 | 349 | 239 | 110 | 10 | 100 |
| 2 | 238 | 166 | 72 | 10 | 62 |
| 3 | 366 | 245 | 121 | 26 | 95 |
| 4 | 246 | 173 | 73 | 22 | 51 |
| 5 | 109 | 56 | 53 | 52 | 1 |
| **Total** | **1,308** | **879** | **429** | **120** | **309** |

The session-5 replay has 112 trades but only 109 have the 2-second feature snapshot; those three are not silently imputed. Importantly, the replay labels both no-entry abstentions and entered-but-unresolved paths with status unresolved. Their reason fields separate them: 879 mints had no eligible external buy after the two-slot wait, so no position was opened; 309 mints were entered but had no continuous later reserve-chain state reaching TP or SL. The actual entry-attempt cohort is therefore 429, with 120 resolved and 309 unresolved after entry. The resolved cohort is still a small, highly selected subset.

### Why the 309 entered paths remain unresolved

| Session | Entered, zero later continuous states | Later states observed, but no TP/SL trigger | Total unresolved after entry |
|---|---:|---:|---:|
| 1 | 88 | 12 | 100 |
| 2 | 59 | 3 | 62 |
| 3 | 87 | 8 | 95 |
| 4 | 49 | 2 | 51 |
| 5 | 0 | 1 | 1 |
| **Total** | **283** | **26** | **309** |

Thus **283/309 (91.6%)** of entered-but-unresolved paths have no later continuous reserve-chain state at all. Only 26 have subsequent continuous states without reaching the fixed TP/SL trigger; their last observed executable-model marks have a median net return of approximately **-3.49%**. These marks are diagnostic only and are not realized exits.

This separates a data-continuity failure from a genuine observed no-trigger path. The 283 cases cannot be interpreted as a strategy failing to exit: the required later state is absent. Session 5's 53 entry attempts are much better covered (52 resolve, one has 14 later states but no trigger), while sessions 1–4 have substantial post-entry chain gaps.

## Results: resolved-only rank associations

Pooled across all five sessions, the strongest single-feature rank associations with net resolved return were:

| Feature | Spearman rho | n |
|---|---:|---:|
| Creator net sell (positive = net selling) | -0.267 | 120 |
| Wallet recurrence | +0.210 | 120 |
| Unique buyer rate | +0.206 | 120 |
| Same-slot buyer breadth | +0.193 | 120 |
| Effective buyers | +0.188 | 120 |
| Sell depth | -0.140 | 120 |
| Late net flow | +0.136 | 120 |
| Price reclaim | -0.118 | 120 |
| Buy depth | -0.108 | 120 |
| Net buy depth | -0.065 | 120 |
| Price impact | +0.008 | 120 |
| Top buyer share | +0.004 | 120 |

The sign of creator net sell means more observed creator selling is associated with worse resolved net return in the pooled sample. This contrasts with the earlier session-5 10-second reserve-mark result; the time snapshot and outcome definition differ. It is not evidence of a stable creator effect.

## Incremental rank information after basic external flow

Partial rank correlations controlling for `net_buy_depth` and `unique_buyer_rate`:

| Feature | Partial rho | n |
|---|---:|---:|
| Creator net sell | -0.128 | 120 |
| Wallet recurrence | +0.049 | 120 |
| Price impact | -0.075 | 120 |
| Price reclaim | -0.045 | 120 |
| Sell depth | -0.209 | 120 |
| Top buyer share | +0.136 | 120 |

The apparent pooled wallet recurrence association shrinks close to zero after basic flow controls. Creator net sell also weakens. Sell depth and top-buyer concentration retain more partial association, but these estimates remain exploratory and resolved-only.

## Session instability

The feature/return directions are not stable by session. For example, creator net sell rho was +0.320 in session 1 (n=10), then -0.419, -0.430, -0.538 and -0.153 in sessions 2–5. Net buy depth rho was +0.612 and +0.791 in sessions 1–2, then -0.166, -0.357 and -0.259 in sessions 3–5. Small resolved samples make individual session coefficients noisy, but the direction changes are enough to reject a pooled coefficient as a ready-made rule.

## Conclusions

1. **No wallet-history edge is established here.** Wallet recurrence's pooled rho is +0.210, but its partial rho falls to +0.049 after basic external-flow controls.
2. **No stable creator-flow rule is established.** Creator net sell has pooled rho -0.267, partial rho -0.128, and direction changes across sessions. Creator identity is still an observed TradeEvent field, not a reconciled beneficial-owner identity.
3. **Market/curve and flow features are not automatically better.** Their signs also vary across sessions; price impact has near-zero pooled association in resolved trades.
4. **The data coverage is the limiting factor.** Only 120 of 1,308 matched trades resolve. The unresolved majority cannot be discarded or assigned zero return. A resolved-only ranking is not an estimate of whole-cohort expectancy.
5. **No rule is promoted.** Do not convert these correlations into buy/sell filters, hard vetoes, or a fixed score. Keep staged abstention and unknown-data handling.

## Next experiments

- Improve exact-chain exit coverage and account for unresolved reasons before comparing whole-cohort expected utility.
- Extend creator history/funding/state and wallet funding/realized-sell histories using strictly prior evidence, not same-launch lookahead.
- Evaluate dynamic exits and size caps on the same entries with full unresolved exposure and worst-case marks.
- Keep session six untouched as an independent confirmation cohort. Do not tune thresholds on it.

## Reproduction

```bash
python analysis/matched_intelligence_executable_audit.py \
  --archive five-session-walkforward-data.zip \
  --output matched-intelligence-audit.json
python -m unittest tests.test_matched_intelligence_executable_audit
```

Machine-readable output is generated by the script. No new collection calls or live trading were performed.
