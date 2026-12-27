# Run 13 Matched Multi-Timepoint Entry-Context Replay

**Date:** 2026-12-27  
**Source:** Existing GitHub Actions Run #13 artifact, run ID `52148521337`  
**Replay validation:** GitHub Actions run `52163918428` (passed)  
**Status:** Exploratory; not a validated entry strategy.

## Question

Does waiting for a later early-launch snapshot (500ms, 1s, 1.5s, or 2s), then entering on the next external buy, improve the quality of a short-hold sniper entry?

## Cohort and reconstruction

- 281 non-Mayhem launches had a complete first-ten-minute observation window.
- 20,292 successful, positive-reserve TradeEvent rows fell in the first five minutes.
- 205 mints had usable rows.
- 188 mints had one exact linear reserve chain over the first five minutes.
- 17 mints had fragmented or ambiguous reserve paths and were excluded; disconnected components were not stitched.
- 0 conflicting duplicate transition keys.
- Reserve continuity is reconstructed over all same-mint TradeEvent rows first. Executable reserve states are then collapsed to the final same-mint TradeEvent per transaction signature. Full TradeEvent rows remain available for flow features.

## Fixed replay protocol

At each snapshot (500ms, 1,000ms, 1,500ms, 2,000ms):

1. Build the snapshot from information observed at or before that elapsed time.
2. Wait at least two slots after the latest observed snapshot state.
3. Enter on the next external buy strictly before 10,000ms after launch.
4. Use a hypothetical $1 position at SOL=$58, 100 bps adverse slippage per side, protocol plus creator fee basis points, and the transaction fee recorded on the entry and exit TradeEvents.
5. Exit on the first observed net +8% or -5% threshold crossing before 60 seconds. At or after the 60-second deadline, use the first observed state as the time exit. If no qualifying state exists, classify the attempt unresolved rather than inventing a fill.

The model uses reserve-based constant-product quotes, not actual fills. It omits execution latency, priority fees, ATA/rent, failed landing, and any fee components beyond the protocol and creator fee fields. Notification elapsed time is local receipt time, not exact transaction execution time.

## Entry coverage and outcomes

| Snapshot | Entry attempts | Resolved | Unresolved | Mean resolved net |
|---|---:|---:|---:|---:|
| 500ms | 96 | 91 | 5 | -7.28% |
| 1s | 86 | 82 | 4 | -9.81% |
| 1.5s | 76 | 74 | 2 | -6.87% |
| 2s | 75 | 73 | 2 | -7.99% |

These counts describe mints where an eligible entry trigger was found. Mints with no eligible trigger are abstentions, not entry attempts; they are reported separately in the machine-readable replay artifact. Unresolved entries are attempts for which the replay could not observe a valid forward fee mark or a qualifying 60-second exit state. They are not counted as flat or zero-return outcomes.

### Matched comparison

To compare snapshot timing fairly, use only the 72 mints with a resolved outcome at all four snapshots.

| Snapshot | TP | SL | Time | Mean net | Median net |
|---|---:|---:|---:|---:|---:|
| 500ms | 7 | 64 | 1 | -7.44% | -7.51% |
| 1s | 7 | 64 | 1 | -10.68% | -7.48% |
| 1.5s | 9 | 62 | 1 | -7.11% | -7.11% |
| 2s | 5 | 66 | 1 | -8.22% | -7.20% |

All four timing points were negative on the same matched coins. The 1.5-second snapshot was least negative in this sample, but this is not sufficient evidence to select it as an entry rule. The sample is small, filtered to coins with an entry trigger and resolved outcomes at all four times, and comes from one collection.

## Causal feature association check

On the same 72-mint matched set, eight pre-entry features were tested at each of four snapshots (32 Spearman tests) against subsequent net return.

- Strongest nominal association: 2-second sell volume, ρ = -0.281, p = 0.0169.
- After Benjamini-Hochberg correction across all 32 tests: q = 0.542.
- No feature survives multiple-testing correction.

This does not validate sell-volume avoidance, buy-flow decay, buyer breadth, concentration, or price expansion as a filter. No threshold is promoted.

## Conclusion

**No ENTER rule has been validated.** Snapshot timing alone did not make the next external buy profitable. The apparent 1.5-second advantage is exploratory and must not be tuned into a threshold on this same collection.

The next useful research question is whether any pre-entry feature family can separate the few winners from the much larger set of losing or unresolved launches on an independent session, using this frozen protocol. Session 6 remains sealed until the feature definitions and evaluation protocol are frozen. No new collection or RPC backfill was performed.
