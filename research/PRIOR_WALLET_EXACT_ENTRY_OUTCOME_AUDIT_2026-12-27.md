# Prior-wallet behaviour at actual entry versus exact-chain outcomes — 2026-12-27

## Executive result

I re-tested the prior-session wallet sell-behaviour hypothesis on the actual session-5 adaptive-combined-v3 entry cohort. This is stricter than the earlier post-10-second reserve-mark study: session-4 wallet histories are built first, current-session wallet and market features use only TradeEvents with receipt elapsed time strictly earlier than each actual entry, and the outcome is that same entry's exact reserve-chain v3 net exit return.

**The earlier adverse wallet-sell-fraction association did not replicate on executable-model outcomes.** Among the 26 resolved entries with at least one prior-profiled wallet buying before entry, the SOL-buy-weighted historical sell fraction had essentially zero rank association with v3 net return (Spearman rho -0.016). After controlling for pre-entry net buy SOL and unique buyer count, its partial rank association was -0.059.

A different weak pattern appeared: the share of pre-entry buy SOL contributed by any previously profiled wallet had rho +0.244 (n=53), and partial rho +0.253 after controlling for net buy SOL and buyer count. This is a small single-session association, not a validated wallet-quality edge. It may reflect repeat-participant coverage or other unmeasured differences rather than historical selling skill.

**No wallet feature, cutoff, entry filter, sizing adjustment or dynamic-exit rule is promoted.**

## Reproducibility and inputs

- Prior session raw TradeEvents: artifact 17836143698 (2026-12-25 capture).
- Current session raw TradeEvents: artifact 17908963578 (2026-12-26 capture).
- Exact-chain adaptive-v3 replay and reserve chains: artifact 17929278445, policy adaptive_combined_v3, delay 0.
- Script: analysis/prior_wallet_exact_entry_audit.py.
- Tests: tests/test_prior_wallet_exact_entry_audit.py.

The analysis builds prior wallet profiles from successful SOL-quoted, non-Mayhem session-4 TradeEvents in each mint's first 10 seconds. A wallet needs at least one buy, at least two total events and nonzero observed token volume. Its observed historical sell fraction is:

observed sell token amount / (observed buy token amount + observed sell token amount)

For each actual session-5 v3 entry, current features include only successful SOL-quoted, non-Mayhem events with elapsed_ms strictly less than entry_ms. The entry-time event and all later events are excluded. Features are joined to the same mint's existing exact-chain v3 outcome. No new chain collection was performed.

## Coverage

| Measure | Result |
|---|---:|
| Prior-session TradeEvents | 6,220 |
| Current-session TradeEvents | 10,569 |
| Wallets with a qualifying prior profile | 187 |
| Prior-profile wallets with observed sell fraction >= 50% | 72 |
| Actual v3 entry attempts | 54 |
| Resolved | 53 |
| Unresolved | 1 |
| Resolved entries with prior-profiled wallet buys before entry | 26 / 53 |

The resolved cohort had 7 wins and 46 losses, mean net return -10.46%, median -10.94%. The one unresolved position remains unresolved; it is not assigned a zero return or counted as a loss.

## Point-in-time associations with exact-chain v3 net return

| Feature at actual entry | n | Spearman rho |
|---|---:|---:|
| Historical sell fraction, weighted by known-wallet pre-entry buy SOL | 26 | -0.016 |
| High-prior-seller share of pre-entry buy SOL (50% descriptive split) | 53 | +0.193 |
| Known-profile wallets' share of pre-entry buy SOL | 53 | +0.244 |
| Known-profile wallets' share of pre-entry sell SOL | 41 | +0.205 |
| Pre-entry net buy SOL | 53 | +0.114 |
| Pre-entry sell share | 53 | +0.014 |
| Pre-entry unique buyer count | 53 | +0.192 |
| Pre-entry top-buyer share | 53 | +0.026 |

Partial rank associations controlling for pre-entry net buy SOL and unique buyer count:

| Feature | n | Partial rho |
|---|---:|---:|
| Historical sell fraction, buy-weighted | 26 | -0.059 |
| Known-profile share of buy SOL | 53 | +0.253 |
| High-prior-seller share of buy SOL | 53 | +0.171 |
| Known-profile share of sell SOL | 41 | +0.236 |

The historical sell-fraction feature is nearly unrelated to the executable-model outcome in this entry sample. The positive known-profile participation association is more consistent, but it is not the same thing as wallet skill or profitability. The profile coverage is sparse and only 26 trades have a non-null sell-fraction feature.

## Descriptive cohorts — not proposed cutoffs

| Pre-entry cohort | Resolved | Wins / losses | Mean v3 net | Median v3 net |
|---|---:|---:|---:|---:|
| At least one buy from a wallet with prior sell fraction >= 50% | 10 | 3 / 7 | -5.70% | -8.57% |
| No such high-prior-seller buy | 43 | 4 / 39 | -11.57% | -10.94% |
| At least one prior-profiled wallet buy | 26 | 6 / 20 | -6.55% | -9.28% |
| No prior-profiled wallet buy | 27 | 1 / 26 | -14.24% | -14.28% |

These groups are heavily selected by the baseline entry policy and are not randomized. The 50% split is included only to describe the cohort; it is not a fitted or approved threshold. The less-negative results in the known-wallet groups do not establish that such wallets improve returns.

## What changed versus the earlier wallet study

The earlier two-session report found that high historical wallet sell fraction among first-10-second participants was negatively associated with a later receipt-time reserve-mark return (rho -0.468 across 46 mints). That result used the whole first-10-second current-mint window and a later spot reserve mark.

This audit asks a different, more execution-relevant question:
- only information strictly before the actual v3 entry is used;
- the cohort is the actual 54-entry v3 replay, not all mints with later marks;
- the outcome is the exact-chain v3 net exit result, not a later spot-mark ratio.

The negative association did not survive that change in feature timestamp and outcome definition. This is precisely why the earlier spot-mark finding must not be promoted into an entry veto.

## Decision

1. Do not penalize a launch simply because historically fast-selling wallets appear among early buyers.
2. Do not treat a known wallet as safe or profitable merely because it has prior history.
3. Keep prior sell fraction, profile coverage and current participant mix as separate continuous research fields; keep unknown wallets explicitly unknown.
4. Do not use the 50% split as a cutoff.
5. The weak known-wallet participation association needs another independent chronological session and a frozen definition before any portfolio replay. Session 6 remains untouched.

## Limitations

- Only one prior/current session pair and 53 resolved entries.
- Prior profiles cover one prior session's first 10 seconds, not complete wallet histories or token-account balances.
- Sell fraction is observed token volume, not realized PnL, intent, or beneficial ownership.
- Same-slot transaction order is unavailable; receipt-time order is not chain execution order.
- The sample contains only baseline-admitted entries. It does not estimate results for capacity-abstained or rejected launches.
- Resolved-only associations remain subject to selection bias.
- No causal effect, generalizable wallet skill or executable strategy edge is established.
- No live signing or real-money execution.
