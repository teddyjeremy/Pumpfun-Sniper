# Run 13: First-500ms profile of the 1.7x-before-stop outlier — 2026-12-28

## Question

Does the single Run 13 entry that reached the net 1.70x target before the -5% stop have a distinctive flow profile using only information available in the first 500ms?

## Cohort and method

- Matched cohort: 73 mints with eligible entries at each of the 500, 1,000, 1,500 and 2,000ms snapshots.
- Outlier: `44PsPxs3pjy6Z6VVLSXYSsb4aSQTYJZ6WQ26nAGqpump`.
- Controls: the other 72 matched mints, including launches that stopped first and launches where neither boundary was observed.
- Features: successful, non-Mayhem TradeEvent rows with local confirmed-notification receipt `elapsed_ms <= 500`; positive trade amounts and positive virtual reserve tuple required.
- External flow excludes both the immutable declared launch creator and the per-TradeEvent creator identity. Their flows are kept separately.
- The outcome file is used only to identify the predeclared outlier and matched cohort. No outcome or post-entry field enters feature calculation.
- SOL buy/sell volume, buyer breadth and concentration are descriptive. No reserve-chain price features are included because this profile does not rebuild the exact chain.

## Outcome confirmation

The outlier first reached net 1.70x at 2,242ms, before its first -5% stop at 4,209ms. Its maximum net multiple was 1.7191x. By the 60-second deadline mark it was down to 0.6235x. This was a brief early excursion, not a sustained 60-second outcome.

The matched 500ms-entry cohort's 60-second target-order labels were:

| Classification | Mints |
|---|---:|
| Target before stop | 1 |
| Stop before target | 3 |
| Stop without target | 64 |
| Neither observed | 5 |
| **Total** | **73** |

## First-500ms comparison

| Feature | Outlier | Other 72 median | Other 72 interquartile range |
|---|---:|---:|---:|
| TradeEvent rows | 4 | 4 | 2–8 |
| External buys | 3 | 3 | 1–6 |
| External sells | 0 | 0 | 0–0 |
| Unique external buyers | 3 | 3 | 1–6 |
| External buy volume | 4.235 SOL | 1.420 SOL | 0.073–4.752 SOL |
| External sell volume | 0 SOL | 0 SOL | 0–0 SOL |
| External net buy volume | 4.235 SOL | 1.388 SOL | 0.073–4.500 SOL |
| Effective buyers | 2.981 | 2.572 | 1.000–3.574 |
| Largest buyer volume | 1.565 SOL | 0.787 SOL | 0.049–1.630 SOL |
| Top buyer share | 36.95% | 35.86% | 20.58%–59.37% |
| Declared launch-creator buy volume | 4.938 SOL | 4.969 SOL | 0.988–9.440 SOL |

The outlier's external net buying was above the control median, but remained inside the control interquartile range. Buyer breadth, concentration and launch-creator buying were close to the control medians. Its four observed events and three external buyers were exactly at the control medians. Zero external sells was also common in this 500ms slice.

The outlier had no flow attributed to the mutable TradeEvent-creator identity; the declared launch creator bought 4.938 SOL. These identities must not be conflated.

## Finding

**No distinctive first-500ms discriminator emerged.** The outlier had moderately above-median external net buying, but the value was not extreme relative to the 72 controls. Most other measured features were near their control medians. With only one target-before-stop case, there is no sound basis for a threshold, classifier, or entry rule.

The finding is negative but useful: the one successful target-before-stop example is not explained by an obvious first-500ms buy-count, breadth, concentration, or creator-buy signature in this sample.

## Limitations

- One positive outlier is not enough for inference or strategy selection.
- Receipt-time elapsed milliseconds are local observation times, not exact chain execution timestamps.
- No exact-chain price impact, reclaim, same-slot breadth or transaction ordering feature was added here.
- These flow measures are not executable quotes and do not include latency, slippage, network fees or protocol/creator fees.
- This comparison is from one Run 13 collection and is not independent validation.

## Reproduction

Use the existing Run 13 raw artifact's `trade_events.jsonl` and `launches.jsonl`, plus `run13-entry-target-reachability.json` from the short-hold replay artifact:

```bash
python analysis/run13_outlier_500ms_profile.py \
  --trade-events path/to/trade_events.jsonl \
  --launches path/to/launches.jsonl \
  --target-reachability path/to/run13-entry-target-reachability.json \
  --output run13-outlier-500ms-profile.json
```

No new collection, RPC request, backfill, Session 6 access, signing or live trading was performed.
