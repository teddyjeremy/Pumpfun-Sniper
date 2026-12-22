# Creator Behaviour Across Repeated Launches — First 10 Seconds (2026-12-22)

## Purpose

Offline exploratory test of whether creator behaviour on earlier launches predicts the first-10-second price path of a later launch. Uses only the already-collected Dec 21 replay and Dec 22 raw session. No Helius history queries or additional collection were performed.

## Method

- Keep normal-mode launches only (`mayhem_mode === false`).
- Keep successful, mint-matched TradeEvent records within the first 10,000 ms.
- Use the reserve-ratio price mark from each event.
- For the within-launch creator-sell test, require at least two distinct reserve-price marks and a mark at or after 500 ms. Outcome is the final observed reserve-ratio mark divided by the first mark at/after 500 ms, minus one.
- Creator identity is the creator address carried by the launch/event data.
- SOL amounts are used for external buy/sell summaries. This is incomplete for non-SOL quote launches and is not a normalized USD flow measure.
- Returns are mark-to-mark diagnostics, not executable returns. No fees, impact, latency, or sellability simulation is included.

## Results A — creator sells during the same first-10-second window

| Session | Creator sell observed | n | Mean mark return | Median | Positive |
|---|---:|---:|---:|---:|---:|
| Dec 21 | No | 193 | +4.43% | -0.09% | 46.6% |
| Dec 21 | Yes | 85 | -10.62% | -13.94% | 12.9% |
| Dec 22 | No | 55 | +1.47% | -1.37% | 43.6% |
| Dec 22 | Yes | 38 | +0.71% | -4.32% | 34.2% |

Dec 21 shows a strong association between creator selling and weak subsequent marks. Dec 22 does not replicate its magnitude: creator-sell cases are somewhat weaker by median but have a similar mean and remain noisy. This is not a stable cross-session predictive signal.

### Creator sell timing (first observed creator sell)

| Session | Sell window (ms after launch) | n | Mean mark return | Median | Positive |
|---|---:|---:|---:|---:|---:|
| Dec 21 | 500–1,999 | 30 | -14.75% | -17.14% | 10.0% |
| Dec 21 | 2,000–4,999 | 38 | -13.95% | -14.96% | 10.5% |
| Dec 21 | 5,000–9,999 | 14 | -2.53% | -10.62% | 21.4% |
| Dec 22 | 500–1,999 | 16 | +6.85% | -0.86% | 43.8% |
| Dec 22 | 2,000–4,999 | 9 | -9.59% | -4.91% | 22.2% |
| Dec 22 | 5,000–9,999 | 13 | +0.29% | -13.55% | 30.8% |

The timing buckets are small and inconsistent. Do not use them as entry/exit rules.

## Results B — creator's earlier launches

An exploratory creator-history grouping was also computed, ordering launches by observed launch-receipt time within each session:

- Dec 21: 466 launches with usable creator and event data, 341 distinct creators; 38 creators had multiple launches.
- Dec 22: 227 launches with usable creator and event data, 176 distinct creators; 23 creators had multiple launches.

Among launches with at least two distinct price marks, the Dec 21 first-observed creator launches had 62.7% positive mark paths (n=263), while second launches had 48.0% (n=25), and third-or-later launches had 38.9% (n=36). Dec 22 did not replicate this pattern: first launches 60.0% positive (n=140), second 75.0% (n=16), and third-or-later 70.6% (n=17). The Dec 22 repeat-launch cohorts are small.

Prior in-session creator selling also failed to replicate: Dec 21 later launches after a creator had sold on an earlier observed launch had a mean post-500ms mark return of -7.89% (n=40), versus -4.35% (n=16) when no earlier sell was observed. Dec 22 reversed the relationship (+15.18%, n=12, versus +0.45%, n=11). These are small, selected samples and must not be interpreted causally.

## Interpretation

1. Creator selling can coincide with deterioration in the same coin, especially in Dec 21, but the Dec 22 session does not confirm a robust signal.
2. A creator's observed prior-launch count is not a reliable standalone predictor across the two sessions.
3. Creator sells may be endogenous: they can occur because a launch is already deteriorating, rather than independently predicting deterioration. Event sampling and missing quote-asset normalization also matter.
4. The result does not justify copying creator buys, fading creator sells, or excluding creators solely by prior-launch count.

## Decision

**No strategy promotion.** Keep creator behaviour as a diagnostic feature only. A future validation should use independent sessions and strict event-time ordering, compare the same quote asset, include creator funding/position context where lawfully and economically justified, and simulate actual executable exits with fees, latency, and impact. Any wallet-history query requires separate explicit approval; this report used no new Helius credits.
