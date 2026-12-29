# Creator and wallet evidence reconciliation — 2026-12-30

**Status:** evidence synthesis; no rule promoted  
**Scope:** reconcile existing creator-family, creator-crossing, and prior-wallet results before any further feature work.

## Executive decision

The existing research does **not** support a single generic “creator selling” or “bad wallet” veto. It supports keeping several distinct observations separate:

1. **Declared launch-creator net selling** has an exploratory association with continuous short-horizon net return in the S1–S5 feature-family study, but almost no winner-classification power in the only session with both positive and non-positive outcomes.
2. **A cumulative creator net-sell crossing** is associated with a sharply adverse immediate reserve-quote transition for a hypothetical buyer immediately before the crossing. Waiting until after the crossing removes exposure to that particular transition but does not establish positive continuation edge.
3. **Historical wallet sell fraction** did not replicate as a useful predictor when tested at actual entry against exact-chain v3 net outcomes.
4. **Prior-profiled wallet participation share** showed a weak positive association in one small session pair, but it is not evidence of wallet skill, profitable wallets, or causal benefit.

These are different variables, timestamps, cohorts and outcomes. They must not be collapsed into one creator/wallet score.

## Evidence ledger

### A. Declared creator family — S1–S5 prior-only feature ablation

Source: `research/ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md`.

- 110 resolved scored entries; 15 positive and 95 non-positive.
- Declared creator family weighted within-session Spearman rho: +0.270.
- Within-session permutation p: 0.0035; BH q across five families: 0.0175.
- Within-session AUC: 0.522, calculated only on the Dec 26 session (52 observations with both outcome classes).
- Association direction was positive in each of four scored sessions, but all positive outcomes in the scored cohort occurred in Dec 26.
- The family contains one feature: `launch_creator_net_sell`, signed so less creator selling scores more favourably.

**Interpretation:** possible association with less adverse continuous returns or reduced loss severity. It is not a reliable classifier of winners and not a validated entry signal. The 309 entered-but-unresolved paths in the larger cohort remain a major limitation.

### B. Creator crossing — matched reserve-chain states

Source: the cross-session creator-sell matched-state audit merged in PR #86 and the paired Session 5 / Run 13 archives.

| Session | State | n | Median fee-adjusted immediate successor bps | Positive |
|---|---|---:|---:|---:|
| Session 5 | Immediately before cumulative creator net-sell crossing | 56 | -906.56 | 0.0% |
| Session 5 | At crossing | 56 | -258.61 | 14.3% |
| Run 13 | Immediately before cumulative creator net-sell crossing | 157 | -1,146.83 | 0.0% |
| Run 13 | At crossing | 157 | -266.84 | 22.3% |

The predecessor state's immediate successor is the crossing state itself. Thus the pre-crossing observation measures the impact of the creator-crossing transition on a hypothetical buyer at the predecessor state. It is not a randomized or same-duration control. The outcome is a fee-adjusted reserve quote, not an executable fill or realized PnL.

**Interpretation:** creator selling is a potentially important adverse event-risk/context variable. This does not prove that a hard creator-sell veto, fixed crossing threshold, or post-crossing entry is profitable.

### C. Prior-wallet behaviour at actual entry

Source: `research/PRIOR_WALLET_EXACT_ENTRY_OUTCOME_AUDIT_2026-12-27.md`.

- 54 actual adaptive-combined-v3 entry attempts; 53 resolved and 1 unresolved.
- Historical sell fraction weighted by known-wallet pre-entry buy SOL: rho -0.016 (n=26); partial rho -0.059 after controlling for pre-entry net buy SOL and unique buyer count.
- Known-profile wallets' share of pre-entry buy SOL: rho +0.244 (n=53); partial rho +0.253.
- Baseline resolved cohort: 7 wins / 46 losses; mean net return -10.46%; median -10.94%.

**Interpretation:** historical observed sell fraction did not replicate as a predictor of exact-chain v3 outcome. The positive known-profile participation association is small, single-pair and selected by the baseline entry policy. It may represent repeat-participant coverage, not wallet quality.

## Reconciliation: what is and is not supported

| Variable | Evidence supported | Not supported |
|---|---|---|
| Declared launch-creator net sell | Exploratory association with continuous return severity in S1–S5 | Winner classification, universal cutoff, causal effect |
| Cumulative creator net-sell crossing | Adverse immediate reserve transition in matched states | Profitable post-crossing entry or hard veto threshold |
| Per-TradeEvent creator role | Must be tracked separately for correct event attribution | Substitution for immutable launch creator |
| Prior wallet sell fraction | Descriptive historical behaviour only | Bad-wallet label or entry veto |
| Known-profile wallet participation | Weak single-pair association | Wallet skill, insider identity, causal alpha |

## Required implementation semantics

- Keep immutable declared launch creator, per-TradeEvent creator, create payer, signer and fee payer as separate roles.
- Creator attribution must use the corrected role logic already implemented; never infer external flow solely from `user != current TradeEvent creator`.
- Keep unknown wallet history distinct from a zero sell fraction.
- Do not label a wallet as sniper, insider, bot, skilled or profitable without evidence that establishes that claim.
- Preserve point-in-time restrictions: no event at or after the decision slot/time may enter a feature. Same-slot ordering remains ambiguous unless transaction order is explicitly established.
- Do not turn a creator or wallet feature into a hard veto or positive authorization without a frozen, independent test and full candidate/abstention/unresolved accounting.

## Next discriminating experiment

Do not run another creator-only or wallet-only correlation sweep. If a new independent session is available and has not been inspected, preregister one test that compares:

1. a market-only baseline;
2. the same baseline plus declared launch-creator net selling as a continuous context feature;
3. the same baseline plus point-in-time wallet participation coverage;
4. both additions together.

Requirements:

- Freeze the candidate universe, entry timing, reserve-chain continuity, fee/slippage model and exit model before opening the session.
- Score every eligible candidate, not just baseline-entered trades; report abstentions, entries, unresolved and resolved outcomes.
- Report continuous return association and positive-outcome discrimination separately.
- Evaluate incremental value with paired per-mint outcomes and session-stratified inference; cluster or sensitivity-test repeated wallet/creator participation.
- Report tail loss, median, positive rate, cost sensitivity and resolution coverage—not mean alone.
- Use actual execution evidence where available; reserve-quote marks alone cannot satisfy the net-utility gate.
- No feature threshold fitting or rule selection on the confirmation session.

If no untouched independent session exists, stop inferential testing on these archives and identify the exact missing data required for the next collection. Do not relabel Run 13 as an untouched holdout; it has already been inspected.

## Final policy

No entry rule, creator veto, wallet-quality score, sizing adjustment or exit rule is approved by this synthesis. Existing integrated strategy security, evidence, execution-cost, utility and portfolio gates remain unchanged. This document does not authorize live trading or transaction signing.
