# Run 13 selective candidate-screen diagnostic — 2026-12-28

## Purpose

This diagnostic changes the evaluation question from "does the average coin make money?" to "can an early, causal screen isolate a smaller cohort with materially better short-horizon outcomes?"

The intended strategy is selective. It may abstain on almost every launch. There is no minimum trade quota and no requirement to trade five coins per hour. Five opportunities in an hour would be acceptable if they pass the evidence gates; the system must never manufacture that frequency by weakening filters.

This is a research diagnostic only. It does not authorize live trading, and it does not establish a profitable strategy.

## Dataset and decision point

- Source: immutable Run 13 raw archive, processed by the paired causal dataset and strict-slot wallet join.
- 41,966 exact-chain decision states across 378 linear reserve components.
- 41,588 states have a later observed successor; 378 are terminal/unresolved.
- For this focused screen, use chain position 1 (the second observed state in each chain) and retain only the earliest such decision per mint, avoiding overweighting mints with disconnected reserve components: 321 unique-mint decisions.
- 282 have a next observed successor and a fee-only net reserve-quote outcome; 39 are terminal/unresolved.
- The entry feature is cumulative external net SOL flow divided by the current virtual SOL reserve: `external_net_sol / (post_virtual_sol_reserves / 1e9)`.
- This is a scale-normalized pressure feature. It is causal at the decision state and uses no future information.

## First-successor comparison

The outcome is the fee-only net reserve-quote return at the next observed state in the same exact reserve chain. It includes the observed entry and exit protocol/creator fee schedules. It is not an official SDK quote or a signed fill.

| Cohort | Resolved next-state decisions | Mean net bps | Median net bps | Positive next-state rate |
|---|---:|---:|---:|---:|
| All earliest-per-mint position-1 decisions | 282 resolved | -79.9 | -234.3 | 30.9% |
| Normalized external net flow > 2% of virtual SOL reserve | 103 | +246.2 | +221.0 | 68.9% |

The screen selected 103 of 321 unique-mint decisions (32.1%); all 103 had a next observed successor. This is not an "all coins should trade" result: roughly two thirds are screened out before additional security, sellability, execution-cost, or portfolio-capacity gates.

## Chronological stability diagnostic

The same exploratory 2% threshold was inspected across the earlier and later halves of Run 13, split by decision slot:

| Slot half | All resolved decisions | Candidate decisions | Candidate share | Candidate mean net bps | Candidate median net bps | Candidate positive rate |
|---|---:|---:|---:|---:|---:|---:|
| Earlier half | 161 decisions / 137 resolved | 51 | 31.7% | +139.2 | +143.0 | 62.7% |
| Later half | 160 decisions / 145 resolved | 52 | 32.5% | +351.2 | +276.0 | 75.0% |

This is a useful within-session stability check, not an independent holdout. The threshold was explored on this same Run 13 sample, so these figures are subject to selection bias and must not be presented as out-of-sample proof.

## Cost and execution limitations

- The fee-only return includes protocol and creator fees, but not network fees, actual priority fees, slippage haircuts, quote-to-fill delay, failed transactions, or actual execution impact.
- At the paired dataset's illustrative 0.017241379 SOL stake, a 65,000-lamport network-fee proxy on each side is about 75.4 bps round trip. Subtracting that simple proxy leaves candidate mean outcomes of approximately +170.8 bps overall, +63.8 bps in the earlier half, and +275.8 bps in the later half. These remain reserve-quote diagnostics, not executable net PnL.
- The reserve model is constant-product approximation. No official Pump.fun SDK quote or signed fill is available in this dataset.
- Exact reserve continuity establishes order within a reconstructed component, not global transaction order or reliable same-slot ordering.
- The screen does not apply the separate point-in-time security/sellability evidence contract. Unknown security or sellability must still abstain.

## Wallet intelligence inside the screened candidate cohort

The strict-slot wallet join completed for all 41,966 Run13 decisions (6,314 indexed wallets) and all 10,363 Session5 decisions (1,950 indexed wallets). We inspected wallet context only after the market-pressure screen: 103 Run13 candidates and 41 Session5 candidates.

A first comparison showed that candidates with any observed prior cross-mint archive history had weaker next-state outcomes than candidates with none. That is not safe to use as a positive rule: absence of archive history is not proof that a wallet is new, and it may reflect archive coverage. We therefore separated history coverage from wallet behaviour and examined wallet intensity **only among external wallets with observed prior cross-mint history**.

| Session | Candidate decisions with cross-mint history | Spearman: mean distinct other mints per history wallet vs next-state net return | Spearman: multi-mint-wallet share among history wallets vs next-state net return |
|---|---:|---:|---:|
| Run13 | 46 | -0.406 | -0.352 |
| Session5 | 16 | -0.244 | -0.232 |

An exploratory pooled OLS diagnostic on those 62 candidate decisions, controlling for normalized market pressure and a session indicator, found:
- Mean distinct other mints per history wallet: -103.6 bps per additional distinct mint (conventional p=0.0097; R² increased from 0.0461 to 0.1507).
- Share of history wallets with at least two other mints: -472.6 bps for a 0-to-1 change (conventional p=0.0094; R² increased from 0.0461 to 0.1517).

These are unadjusted exploratory statistics from small samples, not causal effects or a calibrated wallet model. They have not been corrected for the multiple wallet features examined. The direction is consistent across the two sessions, but the Session5 conditional sample is only 16 decisions.

**Research interpretation:** higher cross-mint activity breadth among wallets with observed history may be a downside-risk context or score penalty. Do not call these wallets bad, insiders, bots, or unprofitable; do not hard-reject them yet. Do not treat missing cross-mint history as evidence of a new or skilled wallet. Prior gross flow is not wallet PnL. Creator prior-launch counts and creator cross-mint trade counts did not show a consistent direction across the two sessions.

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

## Session-separated replication on archived Session5

The 2% normalized-flow threshold was carried unchanged from the Run13 diagnostic into the existing Session5 raw archive. This used the archived `pumpfun-raw-51939600353-1` artifact only; no RPC or new collection was performed.

Session5 was rebuilt from raw TradeEvents with the same strict native-SOL quote filter and exact reserve-continuity ordering:
- 10,569 successful TradeEvent rows were present; 10,364 native-SOL rows were eligible, 205 non-SOL quote rows were excluded, and one invalid/nonpositive reserve transition was excluded.
- 10,363 unique eligible SOL events reconstructed into 129 linear components across 116 mints.
- To avoid overweighting mints with disconnected components, the analysis retained the earliest chain-position-1 decision per mint. This yielded 97 unique-mint decisions; 84 had a next observed successor and 13 were terminal/unresolved.
- Launch creator identity came from the archived launch record. External net SOL flow was calculated over the causal chain prefix through position 1, excluding the launch creator and event-creator identities.

| Session5 cohort | Decisions | Mean net bps | Median net bps | Positive next-state rate |
|---|---:|---:|---:|---:|
| All earliest-per-mint position-1 decisions | 84 resolved | -32.4 | -245.7 | 35.7% |
| Same normalized external net flow > 2% screen | 41 | +214.8 | +123.1 | 63.4% |

The same 65,000-lamport-per-side network-fee proxy at the 0.017241379 SOL stake is about 75.4 bps round trip. After subtracting that proxy, the Session5 candidate mean is approximately +139.4 bps before slippage, delay, failed transactions and execution impact. The baseline mean becomes approximately -107.8 bps. The candidate screen covered 41/97 decisions (42.3%); all 41 screened decisions had a next observed successor, while 13/97 decisions overall were terminal/unresolved.

Within Session5, the same fixed threshold selected 18/49 earlier-slot-half decisions (36.7%) with +244.2 mean / +132.6 median bps and a 72.2% positive rate; in the later half it selected 23/48 (47.9%) with +191.8 mean / +123.1 median bps and a 56.5% positive rate. Eight earlier-half and five later-half decisions were terminal/unresolved, and none passed the screen. This is a small within-session consistency check, not another independent session.

**Interpretation:** the normalized external net-buy pressure screen has now shown a directional lift in two separate archived sessions. The threshold was selected from Run13 and then carried unchanged into Session5, so Session5 is the first session-separated replication. It is not sufficient evidence for a live rule: the Session5 resolved cohort is only 84 mints, candidate coverage is 42.3% of all earliest-per-mint decisions, and about 36.6% of screened next-state outcomes were negative. The 10th percentile screened outcome was approximately -336 bps.

Session5's older derived `reserve_chains.jsonl` omitted `quote_mint`; it was not used for this replication. The raw archive was rebuilt with the exact native-SOL quote-mint filter so non-SOL reserve units could not contaminate the calculation.

## Remaining eligibility caveats

- The position-1 feature is defined by observed chain position, not a verified wall-clock age from launch. Launch-age eligibility (the intended maximum entry age) still needs to be attached and enforced separately; do not treat this result as proof that every selected observation falls inside the final entry-age gate.
- Neither session's next-state reserve quote is an executable fill. The strategy must still apply security/sellability evidence, conservative execution-cost bounds, and portfolio capacity before considering a candidate.
- This screen only identifies a more favourable candidate cohort. It does not solve the exit policy. Exit research remains dynamic: compare executable exit-now value with causal continuation value, with no fixed maximum holding time.
