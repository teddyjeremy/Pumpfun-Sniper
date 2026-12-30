# Two-cohort strict-pressure loss attribution — 2026-12-30

## Scope and method

This is a post-replay diagnostic of the strict-pressure trades from raw cohorts `18183172109` and `18179381228`. It joins each strict-pressure trade to its entry decision at chain position 1 and compares only fields present in that entry decision. It does not use future features to construct a gate.

The existing replay definition is unchanged: first entry at position 1 when external net SOL / post-event virtual SOL reserve > 0.10; exit at the first later exact five-event window with non-positive external net SOL and at least two external sells. Net results are reserve-quote proxies with recorded fees and 65,000 lamports network fee on each side, not executable fills.

## Baseline across the two independent cohorts

| Cohort | Resolved | Wins | Losses | W/L | Trades >= +50% |
|---|---:|---:|---:|---:|---:|
| 18183172109 | 18 | 11 | 7 | 1.57:1 | 7 |
| 18179381228 | 18 | 10 | 8 | 1.25:1 | 6 |
| Combined | 36 | 21 | 15 | 1.40:1 | 13 |

The 3:1 target is not met. The two cohorts have different pressure/feature relationships, so a threshold that looks good pooled may be cohort-specific.

## Entry-feature findings

Median values, split by net outcome:

| Entry feature | Cohort 1 wins | Cohort 1 losses | Cohort 2 wins | Cohort 2 losses |
|---|---:|---:|---:|---:|
| Pressure ratio | 0.1745 | 0.1439 | 0.1442 | 0.1525 |
| External buy SOL | 4.784 | 4.890 | 5.255 | 6.333 |
| Creator net sell SOL field | -0.543 | -0.034 | -0.189 | -3.457 |
| Reserve spot price change | 0.440 | 0.371 | 0.476 | 0.909 |

Buyer count and top-buyer share are almost constant: the median is one buyer and 100% top-buyer share in both outcome groups. They do not separate winners from losers in this small sample.

No simple pressure, buy-size, buyer-count, or reserve-momentum threshold has a stable direction across both cohorts. In particular, pressure is higher among winners in cohort 1 but slightly lower among winners in cohort 2. Reserve momentum is more elevated among losses in cohort 2, but does not separate outcomes in cohort 1.

## A tempting but unvalidated creator-field cut

A retrospective pooled cut of creator-net-sell-field >= -0.9877 leaves 26 trades: 18 wins and 8 losses (2.25:1), retaining 11 of the 13 +50% trades. By cohort it yields:

- Cohort 1: 10W / 5L, 7 trades >= +50%.
- Cohort 2: 8W / 3L, 4 trades >= +50%.

This does not reach 3:1 and is an in-sample threshold selected after seeing outcomes. The field's sign/units and causal interpretation must be verified against the feature builder before it can be considered a meaningful rule. Do not deploy it.

## Decision

1. Keep strict pressure >10% as a research baseline only.
2. Do not add buyer-count, top-buyer-share, pressure-ranking, or creator-field gates from this sample.
3. Do not combine pressure and pullback routes; prior combined-union results were materially worse.
4. Next required work is to verify creator-flow feature semantics and reconstruct entry-time event-level flow/creator activity on these exact 36 trades, then test any candidate gate on a later untouched cohort.
5. Execution validation remains mandatory: SDK-sized quotes, impact, delay, priority/network fees, failed transactions, and gap-through exits are not represented by this replay.

## Reproducibility

Source replay artifacts:
- Cohort 1: `18244485065` (run `52757325779`)
- Cohort 2: `18244193867` (run `52759110969`)

This report records diagnostics from the archived `latest-combined-family-replay.json` and `latest-paired-dataset/decision_examples.jsonl` files in those artifacts.
