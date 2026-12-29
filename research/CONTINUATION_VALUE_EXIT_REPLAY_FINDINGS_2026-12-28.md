# Continuation-value exit replay findings — 2026-12-28

## Status

The first schema-correct continuation-value replay completed on existing Session5 (training) and Run13 (evaluation) archives. The result is exploratory and **does not justify replacing the existing recent-five-flow exhaustion exit**.

The initial replay artifact is from workflow run `52312947748`, artifact `continuation-value-run13-52312947748-1`. The replay uses the market-only model for exit decisions; wallet features are a separate diagnostic.

## Model support

- Training transitions: 6,106.
- Independent training launches: 41.
- Market-only training rows accepted: 6,106 across 41 mints.
- Market-plus-wallet training rows accepted: 5,988 across 39 mints.
- Run13 candidate entries: 103.
- Market-only first-transition predictions supported: 103/103.
- Market-plus-wallet first-transition predictions supported: 46/103 (complete-case support only).

The model uses up to 40 nearest distinct training mints out of only 41 available. This is a very small launch-level training sample; the lower quartile is an empirical statistic, not a calibrated confidence bound. The 30-mint support floor is a research safeguard, not a tuned or validated parameter.

## First-transition predictive diagnostics

One initial post-entry transition per candidate mint:

| Diagnostic | Market only | Market + wallet |
|---|---:|---:|
| Supported candidate mints | 103 | 46 |
| Mean absolute error | 480.1 bps | 692.8 bps |
| Prediction-sign accuracy | 93.2% | 47.8% |
| Model says exit at first transition | 3 | 43 |
| Model says continue at first transition | 100 | 3 |

The market-only sign accuracy is not evidence of a useful trading edge: the one-step markout labels are heavily positive in this cohort, and the model's lower-quartile rule continues on 100/103 first decisions. Its 480 bps MAE is large relative to the scale of many decisions. Wallet augmentation reduces complete-case support and has worse error and sign accuracy. There is no evidence here that wallet intelligence improves continuation estimation.

The original summary's wallet-feature-coverage percentage was computed over all observed chain transitions, while its prediction diagnostics were scored on one first transition per mint. That denominator was inconsistent. The code now calculates coverage on the unique-mint evaluation cohort, and a regression test protects it. The 46/103 supported wallet-model predictions above are the relevant first-transition complete-case count; the old 97.6% coverage figure should not be used.

## Exit replay and matched comparison

The corrected replay output contained:

- 103 candidate mints.
- 99 exits at an observed state.
- 4 unresolved at archive end / without an observed exit decision.
- 0 exits caused by insufficient training support.
- No maximum holding time.
- Observed exit chain position: median 3, range 1–7.

The model exits when the market-only empirical lower quartile of the next observed event's incremental reserve mark is non-positive. This is not a calibrated probability or confidence interval.

For absolute exit outcome reporting, the reserve mark must deduct the round-trip network-fee proxy. At the fixed 0.017241379 SOL stake and 65,000 lamports per side, the proxy is approximately 75.4 bps. The continuation exit mark in the first artifact did not yet deduct that proxy; the subsequent code revision explicitly reports the fee-adjusted net reserve-proxy value.

Using the first artifact's outputs and deducting 75.4 bps:

- 99 continuation exits: mean +704.5 bps, median +807.9 bps, positive rate 77.8%, p10 −983.2 bps, worst −2,893.2 bps.
- On the 97 mints where both the continuation exit and baseline recent-five-flow exit resolved:
  - Continuation exit mean +733.8 bps; median +812.6 bps.
  - Baseline flow-exhaustion exit mean +2,465.3 bps; median +629.5 bps.
  - Mean paired difference (continuation minus baseline): −1,731.5 bps.
  - Median paired difference: −90.6 bps.
  - Continuation exit was better on 46 mints, worse on 50 and equal on 1.

The mean comparison is dominated by large positive tail outcomes retained by the baseline. The continuation policy has a higher median and a less severe observed p10 in this matched cohort, but it gives up substantial upside and does not win more paired mints than it loses. This is a trade-off, not evidence of superiority. The comparison is retrospective on an already inspected archive, not an independent holdout.

## Reproduction on 2026-12-29

The paired workflow was rerun from the optimized main branch at commit `a1c9ae21faff260f8c98f8dc9d949a393e2f6cb3` (run [52569037290](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52569037290)). The continuation-value artifact reproduced the same cohort and headline results:

- 103 Run13 candidate mints; 99 observed exits and 4 unresolved.
- 6,106 training transitions from 41 Session5 training mints.
- Market-only model: 103/103 first-transition predictions supported; 480.1 bps MAE; 93.2% prediction-sign accuracy; only 3 first-transition exit decisions and 100 continuation decisions.
- Wallet-augmented model: 46/103 supported first-transition predictions; 692.8 bps MAE; 47.8% sign accuracy. It remains rejected as an exit input.
- On 97 matched resolved mints, continuation exit mean was +733.8 bps versus +2,465.3 bps for the flow-exhaustion baseline; paired mean difference −1,731.5 bps. Continuation was better on 46, worse on 50 and equal on 1.

The replay remains a deterministic empirical-neighbour diagnostic, not a rule-based strategy family or an approved trading model. Its 41-launch training base is too small, its next-event labels are reserve-quote proxies, and its matched mean outcome is substantially below the flow-exhaustion baseline. **Do not use it to authorize entries or exits, do not tune it on Run13, and do not add it to the production rule path.** The rerun is a reproducibility check, not independent validation.

## Interpretation

1. **Do not promote the continuation estimator.** The market-only version has weakly supported empirical distributions from just 41 launches and the exit rule underperforms the baseline on matched mean net reserve-proxy return.
2. **Do not add wallet features to the exit rule.** Complete-case support is only 46 candidates and predictive diagnostics are worse.
3. The continuation rule exits earlier (median chain position 3) and may reduce downside exposure, but also cuts off large winners. Whether that trade-off is desirable depends on portfolio-level utility, not a higher win rate or median alone.
4. Do not tune k, lower-quartile cutoffs, or feature selection against Run13. It is already inspected and cannot be treated as a fresh holdout.
5. Keep the existing flow-exhaustion exit as the research baseline. Treat continuation value as a rejected/low-priority hypothesis until more independent launches and executable quote/fee evidence exist.

## Remaining limitations

- Constant-product reserve marks are not official Pump.fun SDK quotes or signed fills.
- 65,000 lamports per side is a proxy; slippage, priority fees, failed transactions, quote-to-fill delay and impact remain unmodelled.
- The next observed chain event is not a fixed time interval; global transaction ordering is not proven.
- The five-minute launch-age gate, point-in-time security, sellability, full transaction costs and portfolio capacity are not evidenced by these paired archives and must continue to abstain when unknown.
- No live trading, signing, production deployment, RPC collection or backfill is authorized by this experiment.
- Session6 remains sealed; unknown-session raw archives remain untouched.
