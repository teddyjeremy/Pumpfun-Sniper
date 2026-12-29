# Cross-session creator-sell response persistence replay — 2026-12-29

## Purpose

This replay tests whether the first two external trades after a launch creator first becomes a net seller provide useful confirmation. It uses the already collected Run 13 and Session 5 paired datasets, exact linear reserve-chain positions, and point-in-time cumulative features. It does not collect new data or change the integrated strategy.

## Method

- Restrict to the first reconstructed linear reserve component for each mint (component suffix `:1`) so each mint contributes at most one creator-sell crossing.
- Find the first decision where cumulative `launch_creator_net_sell_sol` crosses from non-positive to positive. This identifies the first observed net-creator-sell state, not a guaranteed single isolated sell.
- Starting after that state, identify the first two later chain positions where cumulative `external_net_sol` changes. The sign of each exact delta classifies that external trade as a buy or sell.
- For each of those two external-event states, calculate the fee-adjusted constant-product sell quote at its immediate next chain successor. The quote applies the recorded entry and successor protocol+creator fee schedules.
- Compare buy→buy, buy→sell, sell→buy, and sell→sell sequences. Each mint is counted once per session.

## Coverage

- **Run 13**: 337 first-component mints; 145 had two later external events. Exclusions: no_first_external_event_after_creator_sell=14, no_positive_creator_net_sell_crossing=166, no_second_external_event_after_creator_sell=12, second_response_successor_fee_unresolved=8.
- **Session 5**: 116 first-component mints; 52 had two later external events. Exclusions: no_first_external_event_after_creator_sell=2, no_positive_creator_net_sell_crossing=58, no_second_external_event_after_creator_sell=4, second_response_successor_fee_unresolved=5.

## Results

All outcomes are **fee-adjusted first-successor reserve-quote bps**, not executable PnL. They include the recorded protocol+creator fee schedule but exclude network/priority fees, slippage, quote latency, and adverse selection.

### Run 13

| External events after creator net-sell crossing | Mints | After first external event: median bps | Positive | After second external event: median bps | Positive | Paired change median bps |
|---|---:|---:|---:|---:|---:|---:|
| buy → buy | 55 | -61.46 (n=55) | 32.7% | -145.57 (n=55) | 23.6% | -96.66 (n=55) |
| buy → sell | 17 | -416.25 (n=17) | 0.0% | -356.54 (n=17) | 17.6% | 0.01 (n=17) |
| sell → buy | 18 | -239.44 (n=18) | 11.1% | -264.87 (n=17) | 5.9% | -27.56 (n=17) |
| sell → sell | 55 | -381.09 (n=55) | 0.0% | -374.49 (n=48) | 6.2% | 19.72 (n=48) |

### Session 5

| External events after creator net-sell crossing | Mints | After first external event: median bps | Positive | After second external event: median bps | Positive | Paired change median bps |
|---|---:|---:|---:|---:|---:|---:|
| buy → buy | 20 | -20.78 (n=20) | 50.0% | -208.49 (n=20) | 20.0% | -148.03 (n=20) |
| buy → sell | 4 | -406.27 (n=4) | 0.0% | -321.18 (n=4) | 0.0% | 13.71 (n=4) |
| sell → buy | 3 | -218.28 (n=3) | 33.3% | -234.85 (n=3) | 0.0% | -117.94 (n=3) |
| sell → sell | 25 | -350.33 (n=25) | 0.0% | -362.83 (n=20) | 0.0% | 0.00 (n=20) |

### Combined sessions

| External event sequence | Mints | After first event: median bps | Positive | After second event: median bps | Positive | Paired change median bps |
|---|---:|---:|---:|---:|---:|---:|
| buy → buy | 75 | -47.51 (n=75) | 37.3% | -153.00 (n=75) | 22.7% | -109.63 (n=75) |
| buy → sell | 21 | -416.25 (n=21) | 0.0% | -356.54 (n=21) | 14.3% | 0.01 (n=21) |
| sell → buy | 21 | -238.79 (n=21) | 14.3% | -264.67 (n=20) | 5.0% | -30.39 (n=20) |
| sell → sell | 80 | -380.25 (n=80) | 0.0% | -373.61 (n=68) | 4.4% | 18.35 (n=68) |

## Main finding

**Two consecutive external buys did not establish positive immediate successor economics in either session.** In Run 13, the median fee-adjusted first-successor edge was −61.46 bps after the first external buy and −145.57 bps after the second; in Session 5 it was −20.78 bps and then −208.49 bps. The paired median change from the first-event state to the second-event state was −96.66 bps in Run 13 and −148.03 bps in Session 5.

The combined buy→buy cohort had 75 mints: median edge −47.51 bps after the first external buy, −153.00 bps after the second, with a paired median deterioration of −109.63 bps. Only 22.7% of second-event observations had positive first-successor quote edge.

Sell→sell was materially worse in level: combined median edge −380.25 bps after the first external sell and −373.61 bps after the second. The buy→buy sequence is relatively less adverse than repeated sells, but it still does not show a positive edge.

## What this changes in the strategy research

1. A creator net-sell crossing is not an automatic veto by itself; the subsequent external event sequence matters.
2. One external buy after creator net selling is not sufficient confirmation. Even two consecutive external buys leave the next-successor fee-adjusted quote edge negative on median in both sessions.
3. A dynamic entry should not be authorized merely because external net flow turns positive or because two buys occur. It needs a stronger, independently validated state that survives execution costs and later adverse flow.
4. This evidence supports keeping post-sell absorption as a candidate family only, with no approval. It does not justify a new threshold or a new rule in the integrated policy.

## Limitations

- Creator net sell is cumulative `launch_creator_net_sell_sol` (creator sells minus creator buys), not a standalone event label. The first positive crossing is the first observed net-sell state.
- External flow follows the existing causal feature builder: it excludes the launch creator and the event-level creator identity. It is not a claim that every excluded wallet is a verified insider.
- Exact ordering is within reconstructed linear reserve components only. Ambiguous reserve components were excluded upstream; this is not global chain transaction ordering.
- The quote model uses a fixed stake from the paired dataset and recorded protocol+creator fee schedules. It is not a signed fill, does not prove sellability, and excludes network fees, priority fees, slippage and latency.
- The two sessions are independent archived collections, but this is still exploratory analysis. It is not a frozen out-of-sample policy test and does not prove causality.
- Coverage is conditional: mints without a creator net-sell crossing, without later external events, or without fee-resolved successor states are not silently treated as zero outcomes.

## Next step

Keep the entry/exit policy unchanged. The next useful test is to compare these post-creator-sell states against matched same-mint pre-sell states and a chronological holdout, with full execution-cost sensitivity. Do not fit a threshold to these 197 two-event observations and call it validated.

## Reproduction

```bash
python analysis/cross_session_creator_sell_persistence_audit.py \
  --run13-dir artifacts/run13 \
  --session5-dir artifacts/session5 \
  --output cross-session-creator-sell-persistence.json
```
