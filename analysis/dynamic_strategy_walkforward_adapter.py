"""Fail-closed adapter from causal walk-forward snapshots to entry contract.

A numeric gross-edge forecast is not accepted as evidence by itself. It must
carry a validated, point-in-time model envelope whose estimate matches the
number passed to the cost arithmetic. No calibrated forecast currently exists
in the historical strategy pipeline; absent one, the adapter abstains.
"""
import math

from analysis.dynamic_strategy_contract import evaluate_entry
from analysis.dynamic_strategy_utility import estimate_entry_net_utility

GROSS_EDGE_FORECAST_SCHEMA = "pumpfun-gross-edge-forecast-v1"

# Deliberately empty. A forecast cannot approve itself by setting JSON flags.
# Populate only through a reviewed code change after independent, untouched
# chronological validation. Keys are (method_id, method_version).
APPROVED_GROSS_EDGE_MODELS = {}


def _valid_gross_edge_forecast(forecast, utility_inputs, row):
    if not isinstance(forecast, dict) or not isinstance(utility_inputs, dict):
        return False, "gross_edge_forecast_missing"
    required_text = ("method_id", "method_version", "validation_id", "validation_protocol")
    if forecast.get("schema_version") != GROSS_EDGE_FORECAST_SCHEMA:
        return False, "gross_edge_forecast_schema_invalid"
    if any(not isinstance(forecast.get(key), str) or not forecast[key].strip()
           for key in required_text):
        return False, "gross_edge_forecast_provenance_incomplete"
    if forecast.get("calibration_status") != "validated":
        return False, "gross_edge_forecast_not_validated"
    if forecast.get("entry_authorization") is not True:
        return False, "gross_edge_forecast_not_authorized"
    if forecast.get("unit") != "stake_bps":
        return False, "gross_edge_forecast_unit_invalid"
    holdout_mints = forecast.get("holdout_mints")
    if not isinstance(holdout_mints, int) or isinstance(holdout_mints, bool) or holdout_mints <= 0:
        return False, "gross_edge_forecast_holdout_support_missing"
    as_of_ms = forecast.get("as_of_ms")
    snapshot_ms = row.get("snapshot_ms")
    if (not isinstance(as_of_ms, int) or isinstance(as_of_ms, bool)
            or not isinstance(snapshot_ms, int) or isinstance(snapshot_ms, bool)
            or as_of_ms > snapshot_ms):
        return False, "gross_edge_forecast_not_point_in_time"
    estimate = forecast.get("estimate_bps")
    supplied = utility_inputs.get("expected_gross_edge_bps")
    if (not isinstance(estimate, (int, float)) or isinstance(estimate, bool)
            or not math.isfinite(estimate)
            or not isinstance(supplied, (int, float)) or isinstance(supplied, bool)
            or not math.isfinite(supplied) or float(estimate) != float(supplied)):
        return False, "gross_edge_forecast_value_mismatch"
    approval = APPROVED_GROSS_EDGE_MODELS.get(
        (forecast["method_id"], forecast["method_version"])
    )
    if not isinstance(approval, dict):
        return False, "gross_edge_model_not_in_approved_registry"
    for key in ("validation_id", "validation_protocol",
                "validation_report_sha256", "training_dataset_id",
                "validation_dataset_id"):
        if not isinstance(forecast.get(key), str) or forecast[key] != approval.get(key):
            return False, "gross_edge_validation_evidence_not_approved"
    minimum_holdout_mints = approval.get("minimum_holdout_mints")
    if (not isinstance(minimum_holdout_mints, int)
            or isinstance(minimum_holdout_mints, bool) or minimum_holdout_mints <= 0
            or holdout_mints < minimum_holdout_mints):
        return False, "gross_edge_forecast_holdout_support_missing"
    return True, None


def evaluate_snapshot_entry(row, regime_state):
    context = row.get("strategy_context")
    if not isinstance(context, dict):
        context = {}
    utility = None
    utility_result = None
    utility_inputs = context.get("utility_inputs")
    if isinstance(utility_inputs, dict):
        valid_forecast, forecast_error = _valid_gross_edge_forecast(
            context.get("gross_edge_forecast"), utility_inputs, row
        )
        if valid_forecast:
            utility_result = estimate_entry_net_utility(
                utility_inputs,
                confidence_multiplier=context.get("confidence_multiplier", 1.645),
            )
            if utility_result.get("status") == "pass":
                utility = utility_result["net_utility_lcb_return"]
        else:
            utility_result = {"status": "abstain", "reason_codes": [forecast_error]}
    elif "entry_utility_lcb" in context:
        # Legacy raw scalars lack verifiable model/version/time provenance.
        utility_result = {"status": "abstain",
                          "reason_codes": ["unversioned_utility_estimate_rejected"]}
    decision = evaluate_entry(
        security_decision=context.get("security_decision", "unknown"),
        sellability_status=context.get("sellability_status", "unknown"),
        regime_state=regime_state,
        entry_utility_lcb=utility,
        execution_cost_status=context.get("execution_cost_status", "unknown"),
        capacity_available=context.get("capacity_available"),
    )
    return {"action": decision["action"], "reason_codes": decision["reason_codes"],
            "details": decision.get("details"), "utility": utility_result}
