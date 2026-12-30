# Run16 entry-quality ranking diagnostic — 2026-12-30

## Purpose

Test whether entry-time information can rank the 47 strict-pressure candidates and improve the three-position portfolio. This is a diagnostic, not a fitted or deployable model.

## Reproduction

Run against the Run16 source artifact after extracting it:

```bash
python analysis/run16_entry_quality_ranking.py \
  --decisions decision_examples.jsonl \
  --states chain_states.jsonl \
  --out run16_entry_quality_ranking.json
```

The script uses the earliest observed linear component per mint, enters at chain position 1 when normalized external net SOL pressure is strictly greater than 10%, and exits at the first later exact five-event window with non-positive external net SOL and at least two external sells. Returns use the constant-product reserve quote proxy and 65,000 lamports network fee per side.

## Reproduced baseline

- Strict-pressure signals: 47.
- Resolved: 45; unresolved: 2.
- Resolved outcomes: 34 wins, 11 losses; 3.09:1 win/loss count ratio.
- Mean net reserve-proxy return: +53.70%; median: +33.17%.
- 18 resolved trades reached at least +50%.

Chronological three-position admission:
- Accepted: 44; resolved: 42; unresolved: 2.
- 31 wins / 11 losses = 2.82:1.
- Mean: +50.73%; median: +36.57%.
- 17 accepted resolved trades reached +50%.
- Three signals were blocked by capacity. All three happened to resolve as wins in the retrospective data, but their future outcomes were not available when admission decisions had to be made.

## Ranking diagnostics

The script tests entry-known percentile ranks for pressure, buyer count, external buy SOL, reserve momentum and creator net selling. It reports retrospective top-k slices.

Selected examples:
- Pressure-only top 15: 11 wins, 2 losses, 2 unresolved (5.5:1 among resolved).
- Pressure + buy-flow + momentum top 15: 11 wins, 2 losses, 2 unresolved (5.5:1).
- Buyer-count top 15: 13 wins, 1 loss, 1 unresolved (13:1); top 20: 14 wins, 4 losses, 2 unresolved (3.5:1).

**Do not interpret these top-k figures as a working ranking strategy.** They select from the complete Run16 cohort after observing which candidates existed, and the buyer-count feature is especially tie-sensitive: 44 of 47 signals have one external buyer; only three have two. Stable tie-breaking therefore changes which one-buyer trades appear in a top-k slice. This is a small in-sample sample, not evidence that a buyer-count gate generalizes.

## Decision

1. Keep strict pressure >10% as the research lead; do not add the tested composite ranking to production rules.
2. Do not impose a five-entry-per-30-minute cap based on this run.
3. Do not claim the three-position portfolio meets the 3:1 target: it is 2.82:1 on this replay.
4. No ranking has been validated on an untouched cohort. The correct next test is freeze candidate scoring before collecting/replaying a new cohort, then evaluate it without tuning on that cohort.

## Important limitations

- The launch-age filter remains unverified: first observed state is not a verified launch timestamp.
- Reserve quotes are not official Pump.fun SDK quotes or signed fills.
- No measured size-dependent slippage, priority fees, transaction delay, failed transactions or gap-through execution is modelled.
- Exit triggers are proxy conditions, not guaranteed fills.
- Same-slot global ordering is unavailable.
- Run16 was used for both hypothesis discovery and these diagnostics; results are in-sample.
