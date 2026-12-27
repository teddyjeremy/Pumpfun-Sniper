# Run 13 first-ten-minute reserve continuity audit — 2026-12-27

## Scope and method

This audit uses the 281 non-Mayhem launches with a nominally complete first-ten-minute window from [run 52148521337](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52148521337). TradeEvents are assigned by mint and local confirmed-notification receipt time. Reserve edges are created only when the inferred post-state of one TradeEvent exactly equals the inferred pre-state of another TradeEvent for the same mint, using both virtual SOL and virtual token reserves. Receipt time is not used to choose graph edges.

For a buy, inferred pre-state is \`(virtual_sol_reserves - sol_amount, virtual_token_reserves + token_amount)\`; for a sell, it is \`(virtual_sol_reserves + sol_amount, virtual_token_reserves - token_amount)\`. Events with zero amounts or nonpositive reserve coordinates are retained in the collection but excluded from price-transition graph construction. Same mint/signature/instruction-index duplicates are deduplicated; no conflicting duplicate reserve states were found.

## Results

| Measure | Result |
|---|---:|
| Full-window non-Mayhem launches | 281 |
| First-ten-minute TradeEvent rows considered | 25,755 |
| Valid positive price-transition events | 25,056 |
| Zero-amount or nonpositive-reserve events excluded from graph | 699 |
| Conflicting duplicate rows | 0 |
| Mints with at least one valid transition | 205 |
| Mints without valid transitions | 76 |
| Exact reserve-continuity edges | 24,826 |
| Events participating in at least one edge | 25,044 |
| Isolated valid transition events | 12 |
| Connected components | 230 |
| Linear components | 230 |
| Ambiguous components | 0 |
| Branch components / cycle components | 0 / 0 |

The 76 mints without a valid price-transition event consist of 35 mints with no first-ten-minute TradeEvents and 41 mints whose observed rows were zero-amount events. They must not be silently treated as continuous price paths.

Of the 205 mints with valid transitions, 185 have one connected component and 20 have multiple disconnected components (15 have two components; five have three). All 230 observed components are linear under exact reserve equality. This does not mean each mint has one complete chain: 20 mints remain fragmented into disconnected components.

## Filter cohort cross-check

| v0.2 filter outcome | Mints in full-window cohort | Mints with valid reserve transitions | Valid transition events |
|---|---:|---:|---:|
| Passed | 27 | 27 | 5,645 |
| Failed | 215 | 167 | 19,396 |
| No decision | 39 | 11 | 15 |

The pass cohort has reserve-transition data for every mint, but the 215 rejected mints must remain in the comparison as controls. Filter pass is not a profitability label.

## Interpretation limits

- Exact reserve equality establishes observed continuity only within each connected component. Disconnected components are not ordered relative to one another.
- A linear component is not necessarily a complete on-chain history; missing stream events can split a true chain.
- This graph includes individual TradeEvent rows. Multiple rows from the same Solana transaction are not separate executable states; the transaction-final-state rule from the dynamic replay must still be applied before any hypothetical fill analysis.
- Reserve transitions are not SDK-exact quotes, confirmed executable fills, or net returns.
- Receipt timestamps are local observation times. The collection had six brief reconnect gaps totalling 6.681 seconds.

## Next gate

Before replay, quantify per-mint fragmented-chain coverage and price-path observability, then compare the filter-pass, filter-fail and undecided groups on the same first-ten-minute outcome definitions. Keep all 281 launches in the cohort. Do not infer 30-minute outcomes from this 30-minute collection: no launch in this run has a complete 30-minute post-launch observation window. No new collection, RPC backfill, wallet signing or live trading was performed; Session 6 remains sealed.
