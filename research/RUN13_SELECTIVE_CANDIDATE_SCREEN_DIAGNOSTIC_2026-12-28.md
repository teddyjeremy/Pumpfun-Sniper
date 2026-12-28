# Run 13 selective candidate-screen diagnostic — 2026-12-28

## Purpose

This diagnostic changes the evaluation question from "does the average coin make money?" to "can an early, causal screen isolate a smaller cohort with materially better short-horizon outcomes?"

The intended strategy is selective. It may abstain on almost every launch. There is no minimum trade quota and no requirement to trade five coins per hour. Five opportunities in an hour would be acceptable if they pass the evidence gates; the system must never manufacture that frequency by weakening filters.

This is a research diagnostic only. It does not authorize live trading, and it does not establish a profitable strategy.

## Dataset and decision point

- Source: immutable Run 13 raw archive, processed by the paired causal dataset and strict-slot wallet join.
- 41,966 exact-chain decision states across 378 linear reserve components.
- 41,588 states have a later observed successor; 378 are terminal/unresolved.
- For this focused screen, use only chain position 1 (the second observed state in each chain): 361 decision snapshots.
- 320 of those 361 have a next observed successor and a fee-only net reserve-quote outcome; 41 have no later successor.
- The entry feature is cumulative external net SOL flow divided by the current virtual SOL reserve: `external_net_sol / (post_virtual_sol_reserves / 1e9)`.
- This is a scale-normalized pressure feature. It is causal at the decision state and uses no future information.

## First-successor comparison

The outcome is the fee-only net reserve-quote return at the next observed state in the same exact reserve chain. It includes the observed entry and exit protocol/creator fee schedules. It is not an official SDK quote or a signed fill.

| Cohort | Resolved next-state decisions | Mean net bps | Median net bps | Positive next-state rate |
|---|---:|---:|---:|---:|
| All position-1 decisions | 320 | -98.2 | -236.1 | 25.8% |
| Normalized external net flow > 2% of virtual SOL reserve | 105 | +243.8 | +221.0 | 69.5% |

The candidate cohort is 32.8% of resolved position-1 decisions. This is not an "all coins should trade" result: the screen discards roughly two thirds before any additional security, sellability, execution-cost, or portfolio-capacity gates.

## Chronological stability diagnostic

The same exploratory 2% threshold was inspected across the earlier and later halves of Run 13, split by decision slot:

| Slot half | All resolved decisions | Candidate decisions | Candidate share | Candidate mean net bps | Candidate median net bps | Candidate positive rate |
|---|---:|---:|---:|---:|---:|---:|
| Earlier half | 154 | 53 | 34.4% | +142.3 | +160.2 | 64.2% |
| Later half | 166 | 52 | 31.3% | +347.2 | +276.0 | 75.0% |

This is a useful within-session stability check, not an independent holdout. The threshold was explored on this same Run 13 sample, so these figures are subject to selection bias and must not be presented as out-of-sample proof.

## Cost and execution limitations

- The fee-only return includes protocol and creator fees, but not network fees, actual priority fees, slippage haircuts, quote-to-fill delay, failed transactions, or actual execution impact.
- At the paired dataset's illustrative 0.017241379 SOL stake, a 65,000-lamport network-fee proxy on each side is about 75.4 bps round trip. Subtracting that simple proxy leaves candidate mean outcomes of approximately +168.4 bps overall, +66.9 bps in the earlier half, and +271.8 bps in the later half. These remain reserve-quote diagnostics, not executable net PnL.
- The reserve model is constant-product approximation. No official Pump.fun SDK quote or signed fill is available in this dataset.
- Exact reserve continuity establishes order within a reconstructed component, not global transaction order or reliable same-slot ordering.
- The screen does not apply the separate point-in-time security/sellability evidence contract. Unknown security or sellability must still abstain.

## Wallet intelligence interpretation

The wallet join completed for all 41,966 decisions, with 6,314 indexed wallets and strict-lower-slot history only. It is descriptive context, not a wallet skill score. The current Run 13 sample does not justify making wallet history a positive entry signal. In particular, no cross-mint archive observation must not be interpreted as a new wallet, and gross prior flow is not wallet PnL.

Wallet features should be tested for incremental value after the market-flow screen, on later-session holdouts. They must not displace the stronger first-pass market-pressure hypothesis without evidence.

## Research decision

**Promote normalized external net buy pressure as a candidate-screen hypothesis, not as a live entry rule.**

The next experiment should freeze the feature definition and evaluate it on already archived, non-Run13 sessions, with:
1. a chronological, session-separated holdout;
2. candidate precision and coverage at several predeclared selectivity levels;
3. fee, network-fee, impact, slippage, delay and uncertainty deductions;
4. security, sellability and capacity abstention applied before candidate selection;
5. a portfolio-level replay that allows zero trades when no candidate clears the conservative net-utility hurdle.

Do not optimize for trade count. Do not use the best future state as an executable exit label: it is only an oracle upper bound. Dynamic exit research must compare an executable exit-now estimate with a causal continuation estimate at each observed state, without a fixed maximum holding time.

No new RPC, historical backfill, or Session 6 access was used for this diagnostic. Run 13 and prior archives remain unchanged.
