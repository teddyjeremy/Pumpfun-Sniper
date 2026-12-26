# Creator-sell-aware executable exit audit — sessions 4–5 (2026-12-26)

## Executive result

A creator-sell-aware exit was replayed on the same entered positions as adaptive-combined-v3. It triggers on the first confirmed launch-creator sell after entry and fills at the first fee-complete reserve state in a strictly later slot. If v3 had already exited before the creator sell, the v3 exit is retained. Capacity-abstained launches are never treated as positions.

The result is directionally small and inconsistent:
- Session 4: the hybrid rule improved mean resolved return by only 0.29 percentage points.
- Session 5: it improved mean resolved return by only 0.05 percentage points.
- The worst resolved loss did not improve in either session.
- The same number of wins and losses remained in each session.
- The combined per-position paper PnL difference was about +$0.018 across both sessions at the replayed risk-budget stakes.

**No creator-sell exit rule is promoted.** The event is worth retaining as a separate risk-state input, but the observed benefit is too small to establish an edge and this replay does not reallocate portfolio capacity.

## Reproducibility and inputs

The audit used existing immutable artifacts only:

- Session 4 launch metadata: raw collection artifact 17836143698.
- Session 4 final recovered reserve chains: artifact 17929202744, `final-replay/reserve_chains.jsonl`.
- Session 4 final v3/v4 replay: run [51993901922](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901922), artifact [17928559529](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51993901922/artifacts/17928559529).
- Session 5 launch metadata: raw collection artifact 17908963578.
- Session 5 reserve chains and adaptive-v3 delay-0 replay: artifact 17929278445, `reserve_chains.jsonl` and `session5-adaptive-v3-delay-0.json`.

No new collection or Helius requests were made. Session 6 was not accessed.

## Frozen execution method

- Same entry candidates and actual position sizes as the existing risk-budget replay.
- 100 bps adverse slippage per side.
- Event-specific protocol + creator fee (125 bps for the tested events).
- 65,000 lamports network-fee assumption per side.
- Constant-product reserve quote using the same buy/sell integer arithmetic as the existing strict-chain replay.
- Creator identity accepted only where launch `creator == create_user`; the mutable TradeEvent creator field is not used as immutable deployer identity.
- First creator sell is found after the entry event within the exact linear reserve chain. The chain's reserve continuity supplies event order where transaction_index is unavailable.
- Fill is the first later-slot successor with a complete fee schedule and post-reserve state. No same-slot fill or interpolated state is invented.
- The creator rule applies only to actual entered positions (resolved or unresolved); capacity abstentions remain abstentions.
- If the v3 fill occurs before the first creator sell, the v3 outcome is retained. If the creator sell occurs first, the creator-triggered exit replaces the v3 exit. No other exit behaviour is changed.

This is a position-level matched counterfactual, not a full portfolio resimulation with capacity reallocation.

## Creator-sell event coverage

| Metric | Session 4 | Session 5 |
|---|---:|---:|
| Actual entered positions | 35 | 54 |
| First confirmed creator sell before v3 exit | 5 | 12 |
| Creator sells after entry but v3 had already exited first | 18 | 29 |
| No creator sell after entry | 11 | 13 |
| Unknown creator / entry identity | 1 | 0 |

For the creator-triggered positions:
- Session 4 creator sells totalled 3.457 SOL. Median creator share of same-slot sell SOL was 100% (range 57.0%–100%); median event reserve-price change was -3.17%, worst -7.02%. The next later-slot fill was 1–8 slots later (median 1).
- Session 5 creator sells totalled 14.382 SOL. Median creator share of same-slot sell SOL was 100% (range 48.4%–100%); median event reserve-price change was -3.94%, worst -16.99%. The next later-slot fill was 1–14 slots later (median 2).

The creator was often the dominant seller in the trigger slot. However, the first creator sale does not guarantee that the best action is to exit: the actual executable fill can be worse or better than the existing policy's later exit.

## Matched creator-triggered exits

| Session | Creator exits resolved | Creator exit wins / losses | Creator exit mean / median | Paired v3 mean | Mean difference | Better / worse / equal |
|---|---:|---:|---:|---:|---:|---:|
| 4 | 5 | 0 / 5 | -9.66% / -10.16% | -11.50% | +1.84 pp | 2 / 0 / 3 |
| 5 | 12 | 2 / 10 | -12.49% / -14.07% | -12.69% | +0.20 pp | 2 / 3 / 7 |
| Combined | 17 | 2 / 15 | — | — | +0.68 pp mean; 0.00 pp median | 4 / 3 / 10 |

The paired mean improvement is driven by a small number of cases; most exits are identical. Session 5 includes both materially better and materially worse creator-triggered exits. No winner was converted into a loss in these 17 paired positions, but the sample is too small to infer that winners are safe under this rule.

## Hybrid policy result across the full entered cohort

The hybrid retains v3 for positions where the creator sell does not precede the v3 exit. It does not alter capacity-abstained launches.

| Session | Policy | Resolved | Unresolved | Capacity abstained | Wins / losses | Mean / median resolved | Worst |
|---|---|---:|---:|---:|---:|---:|---:|
| 4 | v3 baseline | 32 | 3 | 38 | 2 / 30 | -8.56% / -9.11% | -17.53% |
| 4 | creator-aware hybrid | 32 | 3 | 38 | 2 / 30 | -8.27% / -8.79% | -17.53% |
| 5 | v3 baseline | 53 | 1 | 0 | 7 / 46 | -10.46% / -10.94% | -34.74% |
| 5 | creator-aware hybrid | 53 | 1 | 0 | 7 / 46 | -10.42% / -10.74% | -34.74% |

The hybrid changes no resolved/unresolved/abstention counts, win counts, or worst loss. Mean improvement is only +0.29 pp in session 4 and +0.05 pp in session 5. At the actual replayed risk-budget stakes, the sum of per-position PnL differences is approximately +$0.01698 in session 4 and +$0.00097 in session 5 (about +$0.01794 total). This is not a meaningful demonstrated edge.

## Decision

- Keep creator selling as a separate event in the participant-intelligence state.
- Do not automatically exit on every creator sale, and do not promote a creator-sale veto.
- The first creator sale can be a strong warning about concentrated supply, but the next executable fill may be no better than v3 and can be worse.
- Do not widen stops or assume a sale will be followed by a further collapse.
- No dynamic sizing or risk-budget change is approved from this result.

## Required next test

Before considering promotion, repeat the creator-aware policy with full portfolio event scheduling and capacity reallocation. Compare:
1. creator sell trigger only when its sell SOL exceeds a depth-normalized threshold;
2. creator sell acceleration / multiple sells, not a single tiny sell;
3. creator share of total sell flow and remaining observed creator inventory;
4. immediate next-later-slot exit versus a short confirmation rule;
5. matched fixed, v3 and creator-aware fills with event fees, slippage and the same position sizes.

Report false alarms, profitable positions exited early, losses avoided, trigger-to-fill gaps, unresolved exposure, freed capacity and new entries admitted by freed slots. Keep session 6 untouched until the rule definition and evaluation are frozen.

No live signing or real-money execution is enabled.
