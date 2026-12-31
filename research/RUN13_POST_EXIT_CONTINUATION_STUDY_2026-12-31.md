# Post-exit continuation study — Run13 / 2% pressure cohort

Date: 2026-12-31  
Source workflow run: 53000161758  
Source artifact: latest-collector-full-evidence-replay-53000161758  
Purpose: determine whether the 2% pressure candidates continued rising after the existing five-event flow-exhaustion exit.

## Method

- Read the 223 rows in `paired/selective_dynamic_replay_2sells.jsonl`.
- Join each candidate to its exact `chain_component_id` in `paired/chain_states.jsonl`.
- Use the signal's next chain state as the entry reference and the recorded `exit_chain_position` as the exit reference.
- For every observed successor after the exit, calculate reserve spot-price change as:
  `(post_virtual_sol_reserves / post_virtual_token_reserves) / exit_reserve_spot - 1`.
- Compare returns after 1, 5, 10, 20, 40 and 80 further chain events, plus maximum favourable and adverse movement and the last observed successor.

This is a reserve-spot continuation diagnostic, **not** a replay of executable sell orders. It does not include size-dependent liquidation quotes, fees, slippage, network fees, transaction failures or latency for hypothetical later exits. Chain ordering is exact within the reconstructed linear component, not globally across mints. The last observed successor is not necessarily a market close or a common time horizon.

## Coverage

- 223 2% pressure candidates.
- 218 candidates had a resolved baseline dynamic flow exit.
- 209 resolved exits had at least one later observed chain state and are included below.
- 9 resolved exits had no later successor state and are excluded from forward continuation statistics.

## Did they rise if held longer?

The answer is **yes for a meaningful subset, but not consistently and not safely by simply holding everything longer**.

| Additional events after baseline exit | Candidates with observation | Median reserve-spot return at that point | Mean | Positive |
|---:|---:|---:|---:|---:|
| 1 | 209 | -0.42% | -1.38% | 84 |
| 5 | 189 | -2.00% | -2.27% | 78 |
| 10 | 175 | -1.64% | -2.16% | 76 |
| 20 | 155 | -4.23% | -0.54% | 67 |
| 40 | 126 | -5.23% | +3.29% | 56 |
| 80 | 91 | approximately 0.00% | +12.78% | 45 |

The event-count cohorts shrink as fewer mints have that many later observations. These are not balanced fixed-time cohorts.

Across the 209 paths:
- Median maximum favourable movement after exit: **+8.61%**.
- Mean maximum favourable movement: **+35.67%** (strongly skewed by extreme outliers).
- 118/209 later exceeded +5%; 99/209 exceeded +10%; 68/209 exceeded +20%.
- Median last-observed return after exit: **-26.37%**; mean: **-10.74%**.
- 139/209 ended their observed path more than 10% below the baseline exit reference.

Interpretation: the baseline flow exit often leaves substantial upside on the table, but the extra upside is path-dependent and can be preceded by adverse movement or followed by a large collapse. A static longer hold is not supported.

## Examples of continuation winners

Returns below are reserve-spot changes relative to the baseline exit state, not executable PnL.

| Mint | +5 events | +10 events | +20 events | Maximum later move | Last observed |
|---|---:|---:|---:|---:|---:|
| `Ad4E7Da7QaEXeXYZisECMUWhS3wRTDC5Xcu8mQmVpump` | -2.53% | +38.53% | +65.43% | +599.92% | +461.70% |
| `De7FNJfwPnWECwDhfBG4GzNVdA6i1p4Zvh2whr3pump` | +24.79% | +24.27% | +51.03% | +389.22% | +154.22% |
| `GYDZrHLa4zTqNAjKJtUKXYW78yL27dphHGJfbLWqpump` | +20.15% | +58.18% | +50.40% | +366.69% | +286.36% |
| `H4mFufiuoRaGSP3STT9eF23kPDNDPYL8r76KssqNpump` | +7.66% | +13.53% | +39.58% | +170.16% | +117.66% |
| `EndBs2Z3LSwUNjitUTmWsG7GXZHpBBngYoJrvbpTpump` | +22.40% | +12.00% | +38.62% | +124.74% | +124.74% |

The examples show why a winner should not automatically be closed on the first flow-exhaustion signal. But a peak observed retrospectively is not a price at which the bot can be assumed to sell.

## Examples where holding longer was harmful

| Mint | +5 events | +10 events | +20 events | Worst later move | Last observed |
|---|---:|---:|---:|---:|---:|
| `DJ5GaKQvf3S8CkuWbvtZjSFXLDNpwg8E2UZ8RH33pump` | -15.24% | -28.48% | -42.91% | -74.56% | -74.56% |
| `ABgQZwHdM9u3HUt2fUx29eFqEZNZEnji5LxRnfajpump` | -16.76% | -25.75% | -37.23% | -67.45% | -66.04% |
| `4Tp3aJSSsz1TjYcpuxXfL6zEJ8JczvCnrBkDNtnMpump` | -10.91% | -14.91% | -17.25% | -76.01% | -76.01% |
| `F9DnF2aNGX96xbTNAKamCKvdnyEdqGuHVZp5jmtNpump` | -13.93% | -19.97% | -36.37% | -67.04% | -53.89% |

## Funded-wallet subset cross-check

The 2% funded-wallet replay had only 9 closed trades. Of those:
- 4 later had more than +5% reserve-spot upside after the actual delayed exit.
- 2 later had more than +10%.
- 1 later had more than +20%.
- 7/9 subsequently traded more than 10% below the exit reference at some point.

This subset is too small to estimate a stable rule, and its post-exit markouts are not realizable wallet PnL.

## Research decision

Do **not** replace the baseline exit with a longer fixed holding period.

The evidence supports a new experiment with two separate paths:
1. **Continuation path:** after the first flow-exhaustion signal, do not exit immediately if price structure and external flow re-accelerate; keep a ratcheting protection level so the position can participate in continuation without giving back unlimited gains.
2. **Failure path:** if the exit signal is accompanied by continued negative external flow, weak reserve-price recovery, or a new adverse price low, exit rather than granting extra time.

The next replay should test a small, predeclared set of dynamic continuation rules against the exact same 2% entries. Every hypothetical later exit must use size-dependent curve liquidation quotes, fee schedules, delayed fill states, 100/200 bps slippage stress, failed attempts and network fees. Report missed upside, adverse excursion, net wallet PnL, drawdown, turnover and unresolved positions. Preserve the Run13 cohort as development data; the final selected rule must be tested on a separate chronological holdout.

## Provenance and limitations

Source files: `paired/selective_dynamic_replay_2sells.jsonl`, `paired/chain_states.jsonl`, and `sol-wallet-progressive-replay-2pct.json` from workflow run 53000161758. Reserve spot is a proxy; this continuation analysis does not establish market cap, USD volume, or executable liquidity.
