# First-10s Large-Sell Follow-through: Per-Mint Check — 2026-12-22

This supplements the sell-shock recovery audit by reducing repeated-sell pseudo-replication.

## Design

For each mint, take only its **first sell of at least 1% of reconstructed pre-sell virtual SOL reserve**, provided it occurs by 8 seconds so a full two-second observation window remains. Evaluate whether a strictly later receipt-time price mark reaches the reconstructed pre-sell price within two seconds.

This produces one observation per mint. Mayhem excluded. Receipt-time caveats and mark-not-fill limitations remain.

## Results

| Dataset | Mints with qualifying first shock | Recovered within 2s | Recovery rate |
|---|---:|---:|---:|
| Dec 21 | 199 | 82 | 41.2% |
| Dec 22 | 56 | 17 | 30.4% |

### First subsequent external buy

| Dataset | Outcome | n | Any external buy in next 500ms | Median first-buy delay |
|---|---|---:|---:|---:|
| Dec 21 | Recovered | 82 | 62.2% | 233ms |
| Dec 21 | Not recovered | 117 | 38.5% | 928ms |
| Dec 22 | Recovered | 17 | 47.1% | 416.5ms |
| Dec 22 | Not recovered | 39 | 35.9% | 388ms |

The Dec 21 sample suggests faster renewed buying is associated with recovery. Dec 22 does not replicate the timing difference: the median first-buy delay is slightly shorter in the non-recovery group, and the 500ms buy-presence difference is modest.

## Interpretation

This is more defensible than counting every sell independently, but it still does not establish a usable predictive signal:
- The sample is 199 mints and 56 mints, not hundreds of independent sells.
- A post-shock buy is observed after the sell. It can be a recovery confirmation feature, not a pre-shock entry feature.
- The two sessions disagree on the relationship between first-buy delay and recovery.
- Receipt-time order is not chain transaction order; same-timestamp events are excluded.
- Price recovery is a reserve-ratio mark, not an executable trade outcome.

## Decision

No new strategy module. Keep the hypothesis that *rapid external re-bidding after a large sell* may be a useful post-shock confirmation, but classify it as unreplicated. A further test should require complete first-10-second coverage and exact transaction ordering, then evaluate whether confirmation arrives early enough to leave a realistic exit window.
