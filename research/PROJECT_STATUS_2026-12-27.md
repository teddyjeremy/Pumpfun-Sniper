# Pumpfun-Sniper current status — 2026-12-27

## Scope and safety

The repository remains an offline Solana/Pump.fun collection and replay research project. No wallet signing or real-money execution is enabled. Session 6 remains untouched as a future independent confirmation set.

## Latest merged change

PR [#8](https://github.com/teddyjeremy/Pumpfun-Sniper/pull/8) merged as `122a9ee42e1855a7e752db4ffb7209236777595b`.

It separates:
- declared launch creator (`creator_arg`);
- create instruction payer (`create_payer` / `create_user`);
- creator value observed on each TradeEvent.

Feature schema v2 now reports launch-creator flow, per-TradeEvent creator-role flow and creator identity coverage separately. External-flow features exclude both known creator roles. The old `creator_net_sell` field remains a backward-compatible alias for the mutable per-TradeEvent creator role.

Validation [52108940095](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108940095) passed 193 tests.

## Five-session rebuild

Dynamic walk-forward [run 52108988435](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988435) completed successfully. Artifact [17975379096](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52108988435/artifacts/17975379096).

- Rebuilt all five archived sessions, 1,312 feature-bearing mints and 26,212 causal snapshots.
- Declared launch-creator coverage was 100% on all 1,312 feature-bearing mints.
- The old feature builder had misclassified 274 launch-creator buys and 660 launch-creator sells as external across 368 mints after creator-field transitions.
- Exact strict-chain replay summaries remained identical to the previous artifact. The correction changed attribution features, not reserve chains or execution labels.
- All eight fee/slippage walk-forward configurations still generated zero paper candidates.
- At event fees / 100 bps per side, abstentions were: 9,992 low-confidence unknown regimes, 148 high-entropy unknown regimes, and 16,072 known regimes with non-positive lower-confidence utility. No candidate was emitted.

This correction fixes a material identity attribution error. It does not create a profitable signal or justify weakening the abstention gates.

## Next work

1. Keep feature schema v2 and creator roles separate.
2. Continue the actual entry-family comparison on identical exact-chain candidate universes; measure market/curve, external-flow, participant, creator and execution/liquidity families separately before combinations.
3. For every family, preserve no-entry abstentions, entered-unresolved positions, fee coverage, exact successor fills, capacity effects and tail losses.
4. Do not add expert weights or creator thresholds based on this five-session result. No threshold tuning on these sessions.
5. Use Session 6 only after feature definitions and evaluation protocol are frozen.

No Helius collection was performed for this correction/replay. Live signing and real-money execution remain disabled.


## Latest feature-family experiment — 2026-12-27

The prior-only five-session feature-family ablation completed in [run 52110787399](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52110787399), artifact [17975634809](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52110787399/artifacts/17975634809).

- 1,318 replay candidate rows: 888 no-entry abstentions, 430 entry attempts, 121 resolved and 309 entered-unresolved.
- Session 1 was the normalization warm-up. Sessions 2–5 contributed 110 resolved scored entries (15 positive, 95 non-positive).
- Declared launch-creator selling was the only family with a statistically significant association with continuous resolved net return after the five-family correction: within-session weighted Spearman +0.270, permutation p=0.0035, BH q=0.0175.
- This is not a winner signal: within-session AUC was 0.522 in the only session with both outcome classes (52 entries). Treat it as a possible loss-severity/context feature requiring independent confirmation, not an entry rule.
- Market/curve, external flow and participant families were not significant. Chain observability was not significant.
- The test still uses the existing first-external-buy entry family. Alternative executable entry timings have not yet been compared.

Full result and limits: [ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md](ENTRY_FEATURE_FAMILY_ABLATION_RESULTS_2026-12-27.md).

### Next step

Freeze this result. Do not tune creator thresholds on sessions 1–5. Prepare a predeclared Session 6 confirmation of the creator-flow association, and separately design matched exact-chain experiments for genuinely different entry timings. Keep Session 6 sealed until the test protocol is fixed. Live signing/trading remain disabled.
