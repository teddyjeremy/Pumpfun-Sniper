# Gross-edge forecast research: Session5 to Run13 — 2026-12-28

## Research question

Can causal market-state features observed at the frozen selective entry decision estimate the gross reserve-mark return ultimately observed at the frozen recent-five-external-flow exhaustion exit?

This is a research diagnostic only. It does not authorize entries, does not estimate executable fills, and is not an independent confirmation test.

## Data and chronology

- Training archive: existing Session5.
- Evaluation archive: existing Run13.
- Training candidates: 41 distinct mints; 41 resolved dynamic-exit labels.
- Evaluation candidates: 103 distinct mints; 97 resolved labels and 6 unresolved/censored candidates.
- All 11 causal entry features were available for every resolved label in both cohorts.
- The frozen entry threshold was previously selected after inspecting Run13. Both archives have been examined in earlier research. Session5-to-Run13 ordering is chronological, but the full strategy and evaluation archive are not untouched holdout evidence.
- The workflow downloaded only the already-existing raw artifacts 'pumpfun-raw-51939600353-1' and 'pumpfun-raw-52148521337-1'. No RPC collection, backfill, or Session6 access occurred.

## Label construction

For each candidate, the label is the gross return in stake-relative basis points from the unfee-adjusted entry token quote to the reserve state at the frozen dynamic flow-exhaustion exit:

    gross_edge_bps = (constant_product_sell_quote - stake_lamports) / stake_lamports * 10,000

The exit state is taken from the same exact linear reserve component and the exit position recorded by the replay. The label intentionally excludes protocol/creator fees, network fees, slippage, priority fees, delay, failed transactions, and execution impact. It is a gross reserve-mark target, not net P&L or a guaranteed executable exit.

The six Run13 candidates with no observed exit trigger remain unresolved. They are counted as censored and excluded from supervised error metrics; they are not treated as wins or losses.

## Model

- Deterministic prior-only nearest-neighbour estimator.
- Robust feature scaling is fitted on Session5 only.
- One label per distinct mint; repeated chain states cannot inflate independent sample count.
- 20 nearest training mints, with a minimum support gate of 20 distinct training mints.
- Forecast point estimate is the neighbour median; neighbour quantiles are descriptive diagnostics only.
- Eleven causal features: external buy/sell/net flow relative to SOL reserves, unique external buyers, top-buyer share, recent-five net flow relative to reserves, recent-five buy/sell counts, creator net selling relative to reserves, reserve spot-price change, and chain events seen.
- Calibration status is explicitly 'not_calibrated'; entry_authorization is false.

## Results

| Measure | Run13 evaluation |
|---|---:|
| Resolved evaluation mints | 97 |
| Unresolved/censored candidates | 6 |
| Gross-return MAE | 3,417.9 bps |
| Constant training-median MAE | 3,460.1 bps |
| MAE improvement over constant baseline | 42.2 bps |
| Spearman forecast/outcome correlation | 0.055 |
| Predicted-positive rate | 100.0% |
| Actual-positive rate among resolved | 67.0% |
| Directional accuracy | 67.0% |
| Majority-training-sign baseline accuracy | 67.0% |
| Directional skill over baseline | 0.0 percentage points |
| Balanced sign accuracy | 50.0% |

The apparent sign accuracy is entirely explained by predicting positive for every candidate: 65 true positives, 32 false positives, zero true negatives, and zero false negatives. The model has no ability to identify the negative outcomes in this evaluation cohort.

The MAE reduction is only 42.2 bps against an error scale of about 3,460 bps (roughly 1.2%). Rank correlation is near zero. The model therefore does not meaningfully order candidates by subsequent gross outcome.

### Outcome and forecast distributions

Resolved Run13 gross reserve-mark outcomes:
- Mean: +2,974.9 bps
- Median: +1,084.0 bps
- 10th percentile: -1,207.6 bps
- 25th percentile: -278.5 bps
- Worst: -4,260.6 bps
- Worst-decile average: -2,134.6 bps

Model predictions:
- Mean: +1,416.6 bps
- Median: +1,355.4 bps
- Range: +866.1 to +2,467.7 bps

The forecast is compressed into a narrow positive band despite substantial negative outcomes in the actual sample.

Neighbour q10 values covered 25.8% of actual outcomes, while neighbour q90 values covered 79.4%. These are far from nominal 10% and 90% coverage. The neighbour quantiles are not calibrated prediction intervals and cannot be used as a conservative utility bound.

## Descriptive feature associations

Spearman associations between individual entry features and gross outcome are descriptive, not causal and not a basis for selecting features on Run13.

| Feature | Session5 training rho | Run13 evaluation rho |
|---|---:|---:|
| Creator net selling / reserves | +0.270 | +0.122 |
| Unique external buyers | -0.227 | +0.038 |
| Top buyer share | +0.227 | -0.035 |
| Recent-five buy count | -0.227 | +0.038 |
| Reserve spot-price change | -0.110 | -0.105 |
| External net flow / reserves | -0.079 | -0.065 |
| Recent-five net flow / reserves | -0.079 | -0.065 |

Recent sell counts, cumulative external sell flow and chain-events-seen were constant in these entry snapshots, so their rank correlations are undefined. They cannot help distinguish outcomes at this decision point in these samples.

Creator net selling is directionally positive in both samples, but the training association is based on only 41 selected mints and the evaluation association is weak. This is consistent with retaining creator selling as a diagnostic/context feature, not as a winner predictor or standalone entry trigger.

## Decision

**Do not promote this model. Do not use its output in the entry utility adapter.**

Reasons:
1. It predicts every evaluation candidate as positive and has zero directional skill over the majority baseline.
2. Its rank correlation with outcomes is negligible.
3. Its local quantiles are materially miscalibrated.
4. Only 41 independent training launches are available.
5. Six evaluation candidates are censored, and the unresolved share must remain visible.
6. The outcome label is a reserve-mark proxy and excludes real execution costs.
7. The entry threshold and evaluation archive have already been inspected; this is hypothesis generation, not untouched confirmation.

The experiment does establish a useful negative result: the current 11-feature market-only nearest-neighbour model is not a defensible gross-edge forecaster. Adding complexity or tuning it against Run13 would risk fitting already-inspected outcomes rather than discovering a robust edge.

## Next research gate

Do not continue tuning this estimator on Run13. The next legitimate model-selection step requires a genuinely untouched chronological archive, or an explicitly approved new collection. Session6 remains sealed. Unknown historical artifacts must not be presumed safe to use until their session identity is verified.

Before any candidate model can supply the entry utility contract, it must demonstrate:
- meaningful improvement over constant and majority-class baselines;
- ranking and downside discrimination, not just positive-rate accuracy;
- calibrated predictive uncertainty on independent launches;
- cost-adjusted positive lower-bound utility after protocol/creator fees, network fees, priority fees, impact, slippage and delay;
- point-in-time security, sellability, entry-age and portfolio-capacity gates.

No minimum trade count is targeted. Abstention remains the correct outcome when evidence is weak.

## Entry-authorization trust boundary audit (2026-12-28)

The first adapter implementation required forecast fields `calibration_status=validated` and `entry_authorization=true`, but those values were supplied by the forecast payload itself. They were claims, not proof that an independent review had approved the model. A synthetic test fixture demonstrated that a self-asserted forecast could reach the entry contract.

The adapter now additionally requires an exact match in the code-controlled `APPROVED_GROSS_EDGE_MODELS` registry, keyed by method ID and version. The registry is intentionally empty. An approved entry must match the reviewed validation ID, protocol, report SHA-256, training dataset ID, validation dataset ID, and minimum distinct holdout-mint count. Registry mismatch or absent approval fails closed. Tests use a temporary in-memory registry entry only to verify the positive path; this does not populate the production registry.

**Current consequence:** no gross-edge model is approved, and the previously evaluated Session5-to-Run13 model remains rejected. All forecasts abstain at the adapter boundary. No strategy entry is authorized. Populating the registry requires a reviewed code change after independent chronological validation; changing forecast JSON is insufficient.
