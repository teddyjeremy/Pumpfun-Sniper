# Run 15 creator-sell state-transition replay — 2026-12-29

## Purpose

This audit extends the Run 15 creator-sell absorption and persistence work. It separates the first original-creator sell response into observable states instead of treating all positive post-sell buying as one absorption signal. It is descriptive research only: no thresholds are promoted, no policy decision is authorized, and no trade is simulated.

## Source and cohort

- GitHub Actions collection run: [#15](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52605413809).
- Non-Mayhem launch records: **1,231**.
- Launch-filter decisions: **1,068**.
- Mints with valid native-SOL TradeEvent reserve paths: **496**.
- Included with a usable last-observed-at-or-before-10s reference: **492**.
- Excluded from this analysis: 572 decisions without both a launch record and valid native-SOL event path; 4 otherwise usable mints without a 10-second reference.
- Creator identity: original launch `creator_arg` (fallback `creator`); create payer is separately excluded from external flow.
- Quote: native-SOL sentinel only. Other quote assets are not converted to SOL.

## Classification

For the first original-creator sell observed within the first 10 seconds:

1. Compute external net SOL in the strictly later receipt-time windows 0–5s and 5–15s after that sell. Creator and create payer are excluded. Events in the creator-sell slot are excluded because transaction ordering is unavailable.
2. If both windows have positive net external flow, classify the reserve response using the last observed reserve-ratio state at or before +15s, provided the event stream extends to at least +15s.
3. Split sustained positive flow into stable/improving reserve proxy (change >= 0) and deteriorating reserve proxy (change < 0).
4. If first 0–5s flow is positive but 5–15s flow is non-positive, classify as immediate absorption that fades. If first 0–5s flow is non-positive, classify separately.
5. Coins with no creator sell within 10s form a separate outcome comparator; they do not receive a creator-sell-anchored flow label. Two mints with tied first creator-sell receipt times are marked ambiguous and excluded from the flow-state interpretation.

## Results

All returns below are **reserve-ratio proxy changes**, not executable prices or net PnL. Outcome is the last observed reserve state at or before 60s/300s relative to the last state at or before 10s, only when the event stream contains an event at or beyond the horizon.

| State | Mints | Passed / rejected | 60s n | 60s median | 5m n | 5m median |
|---|---:|---:|---:|---:|---:|---:|
| Creator sell: immediate absorption fades | 43 | 5 / 38 | 27 | -27.57% | 14 | -53.67% |
| Creator sell: non-positive immediate flow | 127 | 4 / 123 | 54 | -2.52% | 23 | -3.31% |
| Creator sell: sustained flow, deteriorating reserve | 12 | 0 / 12 | 10 | -58.14% | 8 | -63.71% |
| Creator sell: sustained flow, stable/improving reserve | 48 | 13 / 35 | 45 | -3.05% | 29 | -56.08% |
| No creator sell within 10s | 260 | 35 / 225 | 198 | 0.00% | 116 | 0.00% |
| Ambiguous first creator-sell receipt time | 2 | 0 / 2 | 1 | 0.24% | 0 | n/a |

### Key state details

**Sustained external buying with stable/improving reserves (48 mints):** external net SOL was positive in both 0–5s and 5–15s windows by definition. Median reserve-proxy change from creator sell to the +15s observation was **+34.94%**. Despite that, the group’s 60s median return was **−3.05%** (45 observations), and its 5-minute median was **−56.08%** (29 observations).

- Passed subset: 13 mints; 60s median **−52.36%** (13), 5-minute median **−67.97%** (10).
- Rejected subset: 35 mints; 60s median **−1.53%** (32), 5-minute median **−36.39%** (19).

**Sustained external buying with deteriorating reserves (12 mints):** all 12 were rejected by the launch filter. Median reserve-proxy change through +15s was **−26.27%**. The 60s median was **−58.14%** (10 observations); the 5-minute median was **−63.71%** (8). This is a small descriptive cohort, not a validated veto rule.

**Immediate absorption that fades (43 mints):** all 43 had positive net external flow in the first 5 seconds, but all 43 had non-positive net flow in the following 5–15 second window. The 60s median was **−27.57%** (27 observations), and the 5-minute median was **−53.67%** (14).

**Non-positive immediate flow (127 mints):** 60s median **−2.52%** (54 observations), 5-minute median **−3.31%** (23).

**No creator sell within 10 seconds (260 mints):** 60s and 5-minute medians were both 0.00%, which can reflect unchanged reserve states between trades; it is not evidence of executable flat prices.

## Interpretation

1. The most important separation is not simply “creator sold” versus “creator did not sell.” Among creator-sell cases, positive external flow can coexist with a falling reserve-price proxy.
2. Even the stronger observed state—positive external net SOL in both windows plus a non-negative reserve response through the 15-second observation—did not establish durable support. Its median 5-minute reserve-proxy return remained deeply negative, especially in the launch-filter-passed subset.
3. Reserve deterioration while net flow is positive is a distinct failure mode: buys are occurring, but they are not preserving the reserve-price proxy. That may reflect adverse flow composition, price impact, timing, or other market mechanics; this audit cannot identify the cause.
4. These results do **not** justify an absorption entry, a creator-sell veto, or a new numerical threshold. Small subgroups and observation gaps remain material.

## Data and inference limitations

- `elapsed_ms` is local confirmed-notification receipt time, not exact chain execution time.
- `transaction_index` is null in the archived TradeEvent rows. Intra-slot order is therefore unknown; same-slot events after the creator sell are excluded. Two mints with tied earliest creator-sell receipt times are explicitly marked ambiguous.
- `virtual_sol_reserves / virtual_token_reserves` is a reserve-ratio proxy, not a quote, fill, sellability proof, or net return.
- Horizon values use the last observed event at or before the horizon and require an event at or beyond the horizon. A flat median may reflect sparse event updates.
- This is one collection run. It is not an out-of-sample or chronological walk-forward validation and does not establish a predictive edge.
- No USD market-cap, volume, exact execution costs, historical security clearance, or sellability evidence is added by this audit.

## Next research step

Freeze these descriptive states and test whether they add information across already collected independent sessions using the existing paired archive and integrated strategy components. The next test must be point-in-time, split chronologically by session, preserve unresolved coverage, and compare the state labels against a baseline using identical candidate timestamps. Do not tune thresholds on Run 15 and report them as validated.

## Reproduction

```bash
python analysis/run15_creator_sell_state_transition_audit.py artifacts/run15/2026-12-29T20-18-27-692Z \
  --output run15-creator-sell-state-transition.json
```

Unit tests cover all state-classification branches. The audit is research-only and does not invoke the integrated policy or enable execution.
