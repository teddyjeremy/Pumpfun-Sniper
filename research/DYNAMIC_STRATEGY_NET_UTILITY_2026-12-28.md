# Net utility estimator — research contract

**Status:** Deterministic arithmetic implemented; forecasts and execution inputs remain uncalibrated.
**Purpose:** Convert an independently supplied gross-edge estimate and explicit cost/uncertainty observations into a conservative net-utility bound. This module does not predict gross edge, construct quotes, infer fees, or simulate fills.

## Formula

All return/cost terms are basis points of the hypothetical stake. Network fees are round-trip lamports and are converted to stake-relative basis points:

`network_fee_bps = (entry_fee_lamports + exit_fee_lamports) / stake_lamports * 10,000`

`total_cost_bps = protocol + creator + entry_impact + exit_impact + entry_slippage + exit_slippage + delay_adverse + network_fee`

`net_mean_bps = expected_gross_edge_bps - total_cost_bps`

`net_utility_lcb_bps = net_mean_bps - confidence_multiplier * uncertainty_sd_bps`

The default multiplier 1.645 is an explicit one-sided 95% normal approximation. It is meaningful only if the uncertainty input is a calibrated standard deviation and the approximation is justified. The code does not claim that either condition currently holds.

## Fail-closed inputs

Every input is mandatory and must be finite. Cost/fee/impact/slippage/delay/uncertainty values must be nonnegative; stake must be positive. No missing field is filled with zero. Invalid or incomplete inputs produce an abstention result.

- Gross edge and its uncertainty must come from a separate, point-in-time, walk-forward calibrated forecast.
- Protocol and creator fees must represent the full round trip exactly once; callers must not double-count fees already embedded in executable quote values.
- Entry/exit impact and slippage must be separately measured or estimated without double-counting.
- Delay adverse cost must represent the expected adverse move from observation to executable fill.
- Network fees must be explicit hypothetical entry and exit fees, not another trader's fee copied as ours.
- Stake must use the same unit basis as all return/cost bps.

## Integration status

The walk-forward adapter can calculate this bound from a snapshot's explicit `strategy_context.utility_inputs`. It still requires independent security, sellability, execution-cost, regime and portfolio-capacity gates. A legacy regime-ledger score is never substituted.

This is a calculation interface and integration test, not a discovered trading edge. The current repository does not yet provide calibrated gross-edge forecasts, calibrated uncertainty, complete historical sellability/quote evidence or portfolio context for all archived launches. Therefore the first complete historical run is not yet justified; missing inputs must remain abstentions.

## Next research work

1. Build a point-in-time gross-edge and uncertainty estimator from the existing causal features and strict replay outcomes, keeping unresolved outcomes separate.
2. Use chronological walk-forward splits with a genuinely untouched development holdout; no Session 6 access.
3. Calibrate the forecast and uncertainty only on prior data, with confidence/coverage diagnostics and cost stress.
4. Join independently sourced security, sellability, executable quote/cost and portfolio context.
5. Evaluate the whole policy and every rejected/unresolved candidate. Do not optimize a threshold on resolved winners alone.

No collection/backfill, RPC calls, live signing, trading or deployment is authorized.
