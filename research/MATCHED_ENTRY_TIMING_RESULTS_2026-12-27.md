# Matched entry-timing replay results — 2026-12-27

Workflow: [52112480420](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52112480420)  
Artifact: [17977114643](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52112480420/artifacts/17977114643)  
Protocol: [MATCHED_EXACT_CHAIN_ENTRY_TIMING_PROTOCOL_2026-12-27.md](MATCHED_EXACT_CHAIN_ENTRY_TIMING_PROTOCOL_2026-12-27.md)

## Result

**No entry-timing variant demonstrated a profitable result or a stable improvement over the first eligible external-buy baseline. Do not promote any variant.**

The run completed successfully on the five archived sessions. It did not collect new data, access Session 6, or execute transactions.

All variants used the same per-session candidate universe (1,318 rows total), $1 stake at $58/SOL, event-specific protocol and creator fees, 100 bps adverse slippage per side, 65,000 lamports network fee per side, and a fixed +8% net take-profit / -5% net stop-loss. A trigger was quoted at its TradeEvent post-reserve state. Exits required a fee-complete later-slot state in the same linear reserve component.

## Full-cohort accounting

| Trigger | Candidate rows | No entry | Entry attempts | Resolved | Entered unresolved | TP | SL |
|---|---:|---:|---:|---:|---:|---:|---:|
| First external buy, wait 2 | 1,318 | 888 | 430 | 121 | 309 | 16 | 105 |
| Second external buy, wait 2 | 1,318 | 1,019 | 299 | 97 | 202 | 11 | 86 |
| Third external buy, wait 2 | 1,318 | 1,070 | 248 | 88 | 160 | 7 | 81 |
| First external buy, wait 4 | 1,318 | 891 | 427 | 121 | 306 | 14 | 107 |
| First external buy, wait 6 | 1,318 | 899 | 419 | 115 | 304 | 11 | 104 |

These are not five separate candidate populations: each variant was evaluated against the same 1,318 mint rows. No-entry abstentions and entered-unresolved positions are retained, not silently discarded. Unresolved positions are not labelled wins or losses.

Pooled resolved-only means (descriptive only; not whole-cohort expectancy):
- First external buy / wait 2: -6.20% (121 resolved)
- Second external buy / wait 2: -6.65% (97 resolved)
- Third external buy / wait 2: -7.14% (88 resolved)
- First external buy / wait 4: -6.61% (121 resolved)
- First external buy / wait 6: -7.36% (115 resolved)

The unresolved fraction is high (between 77% and 81% of entry attempts depending on variant). These resolved-only averages must not be interpreted as executable portfolio expectancy.

## Session-level resolved-only mean net return

| Archived session | First / wait 2 | Second / wait 2 | Third / wait 2 | First / wait 4 | First / wait 6 |
|---|---:|---:|---:|---:|---:|
| S1 — Dec 22 14:35 | -9.62% | -7.43% | -9.22% | -9.34% | -8.75% |
| S2 — Dec 22 16:19 | -6.98% | -6.10% | -7.32% | -7.19% | -7.19% |
| S3 — Dec 22 17:19 | -11.82% | -16.35% | -15.47% | -12.02% | -12.39% |
| S4 — Dec 25 07:51 | -6.76% | -5.49% | -6.54% | -6.64% | -6.62% |
| S5 — Dec 26 11:13 | -2.41% | -3.75% | -4.84% | -3.37% | -5.24% |

Every session/variant resolved-only mean was negative. The positive TP counts were concentrated in S5; S2–S4 had no TP outcomes under any tested trigger. S1 had one TP for the baseline, wait 4 and wait 6; none for the second/third-buy triggers. This is not evidence of a stable entry edge.

## Matched-mint comparison against baseline

For mints resolved under both baseline and the alternative, the paired return difference is alternative minus baseline. These are small, selected subsets and are descriptive only.

| Variant | Paired resolved mints | Session-level paired mean difference |
|---|---:|---|
| Second external buy / wait 2 | 70 | S1 +6.45% (n=4); S3 -1.93% (n=9); S4 +1.00% (n=7); S5 -1.65% (n=50); no paired rows in S2 |
| Third external buy / wait 2 | 63 | S1 -2.51% (n=6); S3 -3.12% (n=5); S4 -0.71% (n=6); S5 -2.76% (n=46); no paired rows in S2 |
| First external buy / wait 4 | 116 | S1 -0.09% (n=7); S2 0.00% (n=9); S3 0.00% (n=25); S4 0.00% (n=22); S5 -0.96% (n=53) |
| First external buy / wait 6 | 108 | S1 +0.19% (n=7); S2 0.00% (n=9); S3 -0.32% (n=22); S4 +0.00% (n=17); S5 -2.84% (n=53) |

The second-buy trigger has mixed session results, with the largest paired sample (S5) negative. The third-buy trigger is negative in every session with paired observations. The wait-4 and wait-6 triggers mostly repeat the baseline entry rather than materially changing it.

## Are the wait variants actually different?

Among mints where both baseline and alternative produced an entry:
- Wait 4 selected the exact same TradeEvent as baseline for 365/427 mints (85.5%); only 62 entries changed.
- Wait 6 selected the exact same TradeEvent for 317/419 mints (75.7%); only 102 entries changed.
- Median elapsed-time displacement was zero for both wait variants; the 90th percentile was 421 ms for wait 4 and 1,014 ms for wait 6.

The additional wait conditions are therefore mostly redundant with the baseline trigger on these tapes. They do not constitute a clean, materially different timing strategy.

Second-buy and third-buy confirmation genuinely changed the selected trigger whenever they entered. Their median receipt-time displacement from baseline was 286 ms and 785 ms respectively; they also abstained more often.

## Limitations that matter

1. **Not exact wall-clock execution reconstruction.** Reserve transitions are mapped to linear exact-reserve components, but trigger selection uses local receipt `elapsed_ms` and slot eligibility. Receipt time is not chain execution time, and the archived data does not establish exact transaction ordering within a slot. The title "exact-chain" refers to the reserve-chain mapping, not proof of executable intra-slot ordering.
2. **Unresolved paths remain unresolved.** A position without a fee-complete later-slot TP/SL successor is not marked at an invented exit price. This is why resolved-only return statistics cannot answer whole-cohort profitability.
3. **No portfolio-capacity simulation.** These are per-mint comparisons; the three-position cap, capital contention, slot occupancy, correlated exposure and ordering across simultaneous launches were not applied.
4. **Approximate quote and costs.** This is a constant-product reserve approximation, not an SDK quote or signed transaction simulation. Fixed network fee and slippage assumptions do not model variable priority fees, account creation/rent, inclusion latency, failed transactions or sellability failures.
5. Sessions 1–5 are exploratory and have already informed earlier research. They are not an independent holdout.

## Decision and next steps

- Keep the current baseline as a research comparator only; do not call it profitable.
- Do not promote second/third-buy confirmation or wait-4/wait-6.
- Do not tune thresholds on sessions 1–5.
- The next useful research step is to improve execution-time fidelity (transaction index / chain-time ordering and realistic fee/inclusion modeling), then test a pre-frozen candidate against Session 6 only after its protocol is finalized.
- Keep live signing/trading disabled. No Helius calls or new collection were performed in this run.
