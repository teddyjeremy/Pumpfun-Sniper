# Matched creator-sell pre/post state audit — 2026-12-30

## Purpose

This audit directly compares same-mint, adjacent reserve-chain states immediately before and after the first observed cumulative creator net-sell crossing. It then compares the first and second subsequent external-flow changes. It reuses the paired Run 13 and Session 5 archives; no new collection or threshold fitting is performed.

The chronological split is Session 5 (session index 5) as the earlier development sample and Run 13 (session index 13) as the later replication/holdout sample. No strategy parameter was fitted on Session 5, so this is a descriptive chronological replication, not a trained-model holdout.

## Exact comparison

For each mint's first linear reserve component:

1. Find the first observed transition of cumulative `launch_creator_net_sell_sol` from non-positive to positive. A positive first observation without an observed non-positive predecessor is not treated as a crossing.
2. Take the immediately preceding chain decision as the pre-crossing state.
3. Calculate the fee-adjusted constant-product sell quote at the immediate successor for the pre-crossing state, the creator-net-sell crossing state, and the first two later states where cumulative `external_net_sol` changes.
4. Apply the recorded protocol+creator fee schedule. Keep each mint matched across its available states.
5. Classify the first two later external-flow changes by the sign of the cumulative external net-SOL delta.

The pre-crossing state's immediate successor is the creator-crossing state itself. Therefore, the pre-crossing quote captures the immediate reserve-price impact of the creator-net-sell crossing. This is an event-impact decomposition, not a same-duration treatment/control comparison.

## Coverage

| Session | First components | Matched creator crossings | At least 1 later external change | 2 later external changes |
|---|---:|---:|---:|---:|
| Session 5 | 116 | 56 | 52 | 52 |
| Run 13 | 337 | 157 | 145 | 145 |

The 4 Session 5 and 12 Run 13 matched crossings without a second external-flow change remain in the overall matched sample but are not included in two-event sequence groups. Components without an observed non-positive-to-positive creator net-sell crossing are not assigned a creator-sell state. Missing successor quotes are excluded from the affected metric rather than filled with zero.

## Overall matched successor quote results

All figures are **fee-adjusted immediate-successor reserve-quote bps**, not executable PnL.

| Session | State | n | Median bps | Positive |
|---|---|---:|---:|---:|
| Session 5 | Immediately before creator net-sell crossing | 56 | -906.56 | 0.0% |
| Session 5 | At creator net-sell crossing | 56 | -258.61 | 14.3% |
| Session 5 | After first external-flow change | 52 | -259.86 | 21.2% |
| Session 5 | After second external-flow change | 47 | -261.11 | 8.5% |
| Run 13 | Immediately before creator net-sell crossing | 157 | -1,146.83 | 0.0% |
| Run 13 | At creator net-sell crossing | 157 | -266.84 | 22.3% |
| Run 13 | After first external-flow change | 146 | -264.84 | 13.7% |
| Run 13 | After second external-flow change | 137 | -264.47 | 14.6% |

The large negative pre-crossing quote is the creator-sell event's immediate impact on a hypothetical buyer who entered just before it. It must not be interpreted as evidence that waiting for creator selling creates a positive strategy edge. After the crossing, the immediate successor quote remains negative on median in both sessions.

## Two-event sequence results

### Session 5 — earlier development sample

| External sequence | Mints | Pre-crossing median | After first change | After second change |
|---|---:|---:|---:|---:|
| Buy → buy | 20 | -968.63 | -20.78 | -208.49 |
| Buy → sell | 4 | -1,030.96 | -406.27 | -321.18 |
| Sell → buy | 3 | -666.93 | -218.28 | -234.85 |
| Sell → sell | 25 | -884.37 | -350.33 | -362.83 |

### Run 13 — later chronological replication

| External sequence | Mints | Pre-crossing median | After first change | After second change |
|---|---:|---:|---:|---:|
| Buy → buy | 55 | -1,356.74 | -61.46 | -145.57 |
| Buy → sell | 17 | -1,097.63 | -416.25 | -356.54 |
| Sell → buy | 18 | -3,618.30 | -239.44 | -264.87 |
| Sell → sell | 55 | -964.29 | -381.09 | -374.49 |

The buy→buy sequence is the least adverse post-crossing sequence by median in both sessions. But its second-event median remains negative in both the earlier sample (-208.49 bps) and later replication (-145.57 bps). Positive external flow does not, by itself, establish positive immediate successor economics.

## Interpretation

1. **Creator selling has an immediate adverse impact.** The hypothetical pre-crossing entry's immediate successor quote is deeply negative in both sessions. This is consistent with the creator sell moving the reserve state against a buyer already in the position.
2. **Waiting until after the crossing avoids that specific event impact, but does not create a positive edge.** The crossing-state and post-event medians remain negative.
3. **Two external buys are still insufficient confirmation.** Buy→buy is relatively better than sequences containing external sells, but the second-event median remains negative in both chronological samples.
4. **Do not promote an entry rule from these results.** The analysis is a matched event decomposition. It does not establish future 60-second or five-minute returns, executable fills, or net portfolio expectancy.

## Limitations

- `launch_creator_net_sell_sol` is cumulative creator net selling, not a single isolated sell transaction.
- `external_net_sol` is cumulative external flow from the existing causal feature builder. A positive delta is classified as buy-side net flow and a negative delta as sell-side net flow; this does not prove wallet identity or intent.
- Each metric is an immediate next-chain-successor reserve quote, not a live executable fill. Network/priority fees, slippage, latency, failed transactions, and sellability are excluded.
- The pre-crossing successor is the crossing state itself. This comparison deliberately measures the immediate creator-sell event impact and is not a same-duration control.
- Session 5 and Run 13 provide two archived sessions, not broad market-regime coverage.
- No threshold was fitted, no policy was changed, and no trade was authorized.

## Strategy consequence

Keep post-sell absorption as an unapproved candidate family. Do not enter solely because creator net selling has occurred or because one or two external net-buy changes follow. A future promotion would require later-horizon outcomes, execution-cost evidence, and independent chronological validation.

## Reproduction

```bash
python analysis/cross_session_creator_sell_matched_state_audit.py \
  --session5-dir artifacts/session5 \
  --run13-dir artifacts/run13 \
  --output matched-creator-sell-pre-post.json
```
