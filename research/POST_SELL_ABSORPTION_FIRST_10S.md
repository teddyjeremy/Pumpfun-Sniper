# Post-Sell Buy Absorption: First-10-Second Exploratory Test

Date: 2026-12-22  
Source: replay artifact 17475553911, collection run 50889905667  
Scope: normal-mode only; Mayhem excluded; successful external trades within 10 seconds.

## Question

After an external sell, does fresh external buying and positive net SOL flow during the next 500ms help distinguish temporary curve impact from sustained selling pressure?

## Definitions

- Start with the first successful external sell in each normal-mode mint's first 10 seconds. This reduces, but does not eliminate, repeated-event dependence.
- Follow-up window: events with receipt time strictly greater than the sell receipt time and no later than sell time +500ms.
- Approximate net SOL flow = sum of decoded SOL amounts on external buys minus sum of decoded SOL amounts on external sells in that follow-up window.
- “Any follow-up buy” means at least one external buy TradeEvent in that window.
- Forward return is measured from the first observed spot-price mark at or after sell time +500ms to the first observed mark at or after sell time +1,000ms. It therefore tests price movement after the flow-observation window, rather than measuring the same period used to calculate flow.

## Unique first-sell-per-mint cohort

There were 217 normal-mode mints with at least one external sell. A usable price comparison over the subsequent 500ms interval was available for 177 first-sell events.

| Follow-up behaviour in first 500ms | Mints | Mean next-500ms price move | Median | Positive |
|---|---:|---:|---:|---:|
| Positive net SOL flow | 62 | +1.07% | 0.00% | 25.8% |
| Zero or negative net SOL flow | 115 | -0.25% | 0.00% | 26.1% |
| At least one external buy | 77 | +1.64% | 0.00% | 31.2% |
| No external buy | 100 | -0.89% | 0.00% | 22.0% |

The presence of a follow-up buy is associated with a higher mean and a higher share of positive next-window returns, but the median is zero in every group and the positive-return rate is still low. The mean difference is sensitive to a small number of large upward moves.

Positive net flow does not separate the groups cleanly: the share of positive next-window returns is almost identical (25.8% vs 26.1%). This is weaker evidence than the raw mean suggests.

## All sell-event cross-check

Using all eligible sell events rather than only the first sell per mint yields 1,879 usable sell/horizon observations for the +500ms-to-+1,000ms price interval:
- Positive net flow in the first 500ms: n=822, mean subsequent move +0.47%, median 0.00%, positive 35.0%.
- Zero/negative net flow: n=1,057, mean -0.61%, median 0.00%, positive 28.3%.
- At least one follow-up buy: n=1,243, mean +0.17%, median 0.00%, positive 35.5%.
- No follow-up buy: n=636, mean -0.73%, median 0.00%, positive 23.0%.

This event-level cross-check points in the same general direction, but events within a mint are correlated and price marks are reused. It is not an independent validation.

## Interpretation

A follow-up buy within 500ms may be a weak absorption/continuation clue, but this sample does not support a robust threshold:
- Median next-window return is zero across every group.
- Positive net flow has almost the same positive-return frequency as non-positive flow in the unique-mint cohort.
- The any-buy difference is modest and may be regime- or outlier-driven.
- Price marks are sparse, and many observations have no price change between the two sampled marks.

The useful research direction is not “positive net flow = buy.” It is to test a more structured absorption pattern: a sell occurs, independent buyers respond, the curve price recovers from its immediate reserve-implied impact, and selling does not immediately resume. Any such test must remain strictly within the first 10 seconds and be fixed before evaluating a later independent session.

## Limitations

Receipt times are local confirmed-notification times, not exact chain execution times; same-slot ordering is unavailable. Net SOL flow is an event-derived approximation, not an account-balance or executable-flow measure. Price marks are irregular and sparse. The analysis excludes creator and Mayhem trades but does not control for launch regime, buyer quality, seller inventory, or hidden wallet relationships. No $1 execution, fees, slippage, latency, failed sells or sellability model is included.

## Decision

Do not activate a post-sell buy-absorption rule. Preserve the result as a hypothesis for a pre-registered independent-session test.