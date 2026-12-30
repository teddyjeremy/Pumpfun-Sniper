# Frozen Strategy V1 — Strict Pressure Continuation

Date frozen: 2026-12-30

This is the single candidate to replay on the next genuinely new raw cohort. Thresholds and exit logic must not be tuned on the validation cohort.

## Evidence used

Two independent raw collector cohorts were replayed with the same paired-dataset builder and combined-family replay:

| Cohort | Strict-pressure resolved | Wins | Losses | W/L |
|---|---:|---:|---:|---:|
| 18183172109 | 18 | 11 | 7 | 1.57:1 |
| 18179381228 | 18 | 10 | 8 | 1.25:1 |
| Combined | 36 | 21 | 15 | 1.40:1 |

Strict pressure was the most selective established family with the best combined win/loss ratio among the pressure and pullback families. It did not achieve the 3:1 target. This is a candidate for prospective validation, not a profitability claim.

## Entry — frozen

1. Use the earliest eligible component for each mint.
2. Entry decision is chain position 1.
3. Compute `external_net_sol / (post_virtual_sol_reserves / 1e9)`.
4. Enter only when the ratio is strictly greater than 0.10.
5. One entry per mint. Do not add buyer-count, top-buyer-share, creator, or momentum gates.

## Exit — frozen

After entry, scan later decision positions in chronological chain order. Exit at the first position satisfying all of:

- `recent_5_event_external_count == 5`
- `recent_5_event_external_net_sol <= 0`
- `recent_5_event_external_sell_count >= 2`
- an exact corresponding chain state exists.

If no qualifying exit is observed, classify the trade unresolved. Do not silently mark it as a win, loss, or filled stop.

## Cost and execution assumptions

Use the existing replay's recorded per-record entry/exit `fee_bps`, `fee_adjusted_entry_token_quote`, constant-product reserve exit quote, and 65,000 lamports network fee per side. Report this as a reserve-quote proxy. Do not describe it as executable PnL or measured slippage. No SDK-sized quote, priority fee, failed transaction, latency, or gap-through fill model is included.

## Validation protocol

- Freeze this contract before inspecting the new cohort's outcomes.
- Collect a new cohort with `collect-data.yml`, Parsed mode, 30-minute discovery window and 1,800-second per-mint capture.
- Replay the resulting raw artifact with `latest-raw-combined-strategy-replay.yml`.
- Extract the `pressure_strict` variant only for the primary decision. Other families may be shown as diagnostics but must not be merged into the strategy.
- Report candidate, resolved and unresolved counts; wins/losses and W/L; mean, median, P10, worst and CVaR10; +20/+30/+40/+50% counts; cohort coverage and data-quality exclusions.
- Also report 1%, 3%, 5%, 7.5% and 10% flat haircut stress as sensitivities, not actual slippage.
- Pass condition for the stated target: at least 3:1 wins/losses on resolved trades, with meaningful trade count and no unexplained data-quality failure. Separately inspect whether +50% winners were preserved.
- Do not change thresholds after seeing the validation results. Any changed version becomes V2 and requires another untouched cohort.

## Existing implementation

The frozen rule is implemented by `analysis/run16_combined_family_replay.py` in the `pressure_strict` variant. Its entry condition is ratio > 0.10 and its exit predicate is the exact five-event flow exhaustion condition above.
