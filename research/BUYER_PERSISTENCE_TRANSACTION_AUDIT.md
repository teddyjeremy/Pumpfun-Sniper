# Buyer Persistence: Transaction-Level Audit

Date: 2026-12-22  
Dataset: replay artifact from the 2026-12-21 collection session  
Scope: normal-mode launches only; Mayhem excluded; first 10 seconds only.

## Purpose

Audit all 10 launches classified as having exactly one fresh external buyer in the 250–500ms interval, together with their 10 greedy matched controls. Reconstruct the qualifying wallet's actual SOL contribution, inspect the price path before the signal, and test sensitivity to a minimum buyer contribution.

This is a retrospective audit of the existing dataset. No new collection or live trading was started.

## Cohort definition and simulation

The base cohort remains the 58 normal-mode launches that:
- passed the existing 500ms baseline (at least five successful external buys, at least four distinct external buyers, and no more than one successful external sell);
- had a later external buy after 500ms; and
- had a usable 10-second spot-price path.

A fresh second-window buyer is a distinct external wallet that bought during 250–500ms and did not buy during 0–250ms. This definition is relative to the two windows; it does not mean the wallet is new to Solana or new to the dataset.

The diagnostic return uses a $1 notional proxy, TP +15%, SL -8%, 1.25% fee per side, first observed price mark at or after the first later external buy plus the tested delay, and subsequent observed marks through 10 seconds. It is not an actual $1 bonding-curve swap simulation. Impact, priority fees, route latency, failed transactions, sellability and precise chain execution ordering remain unmodeled.

## Exact-one cohort: transaction-level findings

There are 10 exact-one candidates. Their second-window buyer's first arrival had:
- median receipt time: 399ms (range 277–456ms);
- median SOL contribution: 0.08642 SOL;
- range: 0.000000962–1.97531 SOL.

One of the 10 qualifies on a contribution of only 0.000000962 SOL (less than one millionth of a SOL). This is a valid positive decoded amount but not meaningful evidence of economic participation. The original count-based feature treated it the same as a 1.975 SOL purchase.

At zero added delay, the original 10-candidate cohort produced:
- 6 TP exits, 2 SL exits and 2 time exits;
- mean net proxy return +6.34%;
- median +14.67%;
- 60% net-positive.

The six TP cases all had prior-wallet share at or below 20%, while all four non-positive cases had prior-wallet share above 20%. Prior-wallet share means the fraction of the launch's first-500ms buyers previously seen as first-500ms buyers in earlier normal-mode launches in this same replay. This perfect split is a post-hoc observation in only 10 cases. It is not a validated cutoff and may reflect session structure or wallet reuse rather than a causal effect.

## Price-path timing: the signal arrives after much of the move

For the 10 exact-one candidates, using the last observed price mark at or before each boundary:
- median price change from the first observed mark to 250ms: +27.62%;
- median additional price change from 250ms to 500ms: +0.30%;
- median additional price change from 500ms to the first observed mark at/after entry: +0.20%.

The median first fresh buyer arrival was 399ms. This means the typical candidate had already experienced a substantial price rise before the second-window buyer appeared. In several launches the first-250ms price increase was much larger, including two cases above 170%. There was also a sharp reversal in one case: its price had risen about 59% by 500ms but had fallen materially by the entry mark.

Interpretation: this is not an early discovery signal. At best it is a possible continuation/participation confirmation after a fast initial repricing. A 10-second sniper would need to establish whether any remaining move is executable after the observed delay and real swap costs.

## Minimum contribution sensitivity

A threshold sweep counted how many distinct second-window fresh wallets individually contributed at least the threshold. The cohort included launches with exactly one wallet meeting the threshold; smaller additional fresh wallets could still be present.

| Minimum SOL contribution | Candidates | Mean net at 0ms | Median | Net-positive | Mean at 100ms | Mean at 250ms | Mean at 500ms |
|---:|---:|---:|---:|---:|---:|---:|---:|
| Any positive amount | 10 | +6.34% | +14.67% | 60.0% | +5.27% | +8.59% | +3.11% |
| 0.001 SOL | 9 | +7.26% | +14.70% | 66.7% | +6.10% | +9.79% | +3.70% |
| 0.025 SOL | 9 | +5.21% | +14.65% | 55.6% | +4.03% | +7.73% | +1.75% |
| 0.05 SOL | 6 | +3.08% | +4.34% | 50.0% | +2.29% | +6.84% | +3.18% |
| 0.10 SOL | 5 | -0.62% | +14.65% | 60.0% | -0.92% | +3.87% | -0.61% |
| 0.20 SOL | 4 | +4.22% | +15.56% | 75.0% | +13.51% | +13.51% | +7.02% |
| 0.50 SOL | 4 | +1.00% | +0.70% | 50.0% | -6.48% | -6.17% | -12.19% |

The candidate membership changes as the threshold changes because this is a count of wallets crossing the minimum, not a simple filter applied to the original exact-one set. The non-monotonic results and tiny samples show that no minimum contribution threshold is supported. The 0.05 SOL group contains six candidates, all in the earlier 40-candidate segment; it has no later-segment observation and therefore no holdout support.

## Matching and confounding

The previous 10-pair greedy match controlled only for entry receipt time (within 250ms) and pre-entry virtual SOL reserve depth (within 20%). It did not match prior-wallet share, price change before 500ms, early buy volume or wallet contribution size. Its mean paired advantage was +6.71 percentage points at zero delay, but its median paired advantage was only +0.95 points. Therefore the mean advantage is sensitive to a small number of large differences.

A stricter exploratory match also constrained the 500ms price move to within 10 percentage points and first-500ms buy volume to within 2x, in addition to entry time and reserve depth. It retained only six pairs. The signal group mean was +9.01% versus -8.01% for controls at zero delay; the median paired difference was +25.04 points. This is too small and too dependent on greedy post-hoc matching to establish incremental predictive value. It is reported as a diagnostic, not confirmation.

## Decision

1. Do not promote “exactly one fresh buyer” to an active strategy rule.
2. Do not choose a minimum SOL contribution from this threshold sweep.
3. Treat the prior-wallet-share split as a confound to investigate, not a new cutoff.
4. The price path shows that most of the initial repricing had already happened before the second-window buyer arrived. Any future test must compare continuation after the 500ms decision point, not attribute the first-250ms move to this feature.
5. Preserve the condition only as a pre-registered research hypothesis for a later independent collection session. Do not tune it further on these 58 launches and call that validation.

The current dataset is one collection session. Receipt timestamps are local confirmed-notification times, not chain execution timestamps; same-slot ordering is provisional. No profitability claim is justified without actual $1 curve-impact and execution modelling.


## Follow-through of the second-window buyer

I traced each qualifying wallet's decoded TradeEvents from its 250–500ms purchase through the end of the 10-second window. This is an event-derived inventory approximation, not a token-account balance audit.

- 7 of the 10 fresh second-window buyers made a later sell during the 10-second window.
- Each of those 7 sold 100% of its reconstructed token amount from the qualifying second-window buy.
- The median first-sell delay from the qualifying buy was 2,625ms (range 1,237–8,019ms).
- All six candidates that hit the simulated TP had a later full exit by that fresh buyer. One of the four non-positive candidates also had a full exit; the other three had no decoded sell by 10 seconds (one was the dust-sized buy).

The fresh buyers' approximate transaction-price returns from their qualifying buy to their first sell were mixed: five were positive and two were negative. This does not establish wallet profitability after fees or other inventory activity.

After each fresh buyer's first sell, the median observed spot-price change was:
- +250ms: -0.09% (n=7);
- +500ms: -0.48% (n=7);
- +1,000ms: -0.16% (n=7).

The mean is distorted by a few positive cases; the median is near flat to slightly negative. One large fresh buyer's exit coincided with further upward movement, while several smaller exits coincided with declines. The buyer's eventual full exit is therefore not a reliable standalone dump signal, and the exit timing is too late to treat the buyer as a durable holder.

Interpretation: the second-window buyer may be a short-horizon momentum participant. Its arrival could confirm that a launch still attracts another participant after the initial burst, but that wallet frequently exits within the same 10-second window. Any strategy based on this feature must model the buyer's subsequent sell and the wider curve's depth; it must not assume the buyer is holding or accumulating.
