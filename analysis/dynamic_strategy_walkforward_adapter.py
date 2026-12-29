"""Fail-closed adapter from causal walk-forward snapshots to entry contract.

Forecasts and the four non-market entry gates require independently reviewed,
code-registered providers. Caller-supplied booleans are never authorization.
The registries are intentionally empty until the corresponding evidence
pipelines have been independently validated.
"""
import math
import copy

from analysis.dynamic_strategy_contract import evaluate_entry
from analysis.dynamic_strategy_utility import estimate_entry_net_utility
from analysis.dynamic_strategy_execution_cost_evidence import validate_execution_cost_evidence

GROSS_EDGE_FORECAST_SCHEMA = "pumpfun-gross-edge-forecast-v1"
STRATEGY_GATE_EVIDENCE_SCHEMA = "pumpfun-strategy-gate-evidence-v1"

# Deliberately empty: forecast JSON cannot approve itself.
APPROVED_GROSS_EDGE_MODELS = {}

# Deliberately empty: arbitrary strategy_context booleans are not evidence.
# A provider may be added only after its security, sellability, execution-cost,
# and atomic portfolio-capacity outputs have independent validation.
APPROVED_STRATEGY_GATE_PROVIDERS = {}

# Empty until a cost provider is independently benchmarked against executable
# quotes/measurements and its validation report is reviewed.
APPROVED_EXECUTION_COST_PROVIDERS = {}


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
    for key in ("validation_id", "validation_protocol", "validation_report_sha256",
                "training_dataset_id", "validation_dataset_id"):
        if not isinstance(forecast.get(key), str) or forecast[key] != approval.get(key):
            return False, "gross_edge_validation_evidence_not_approved"
    minimum_holdout_mints = approval.get("minimum_holdout_mints")
    if (not isinstance(minimum_holdout_mints, int)
            or isinstance(minimum_holdout_mints, bool) or minimum_holdout_mints <= 0
            or holdout_mints < minimum_holdout_mints):
        return False, "gross_edge_forecast_holdout_support_missing"
    return True, None


def _valid_strategy_gate_evidence(evidence, row, reservation_controller=None):
    """Validate a reviewed provider envelope; never fall back to loose booleans."""
    if not isinstance(evidence, dict):
        return False, "strategy_gate_evidence_missing"
    if evidence.get("schema_version") != STRATEGY_GATE_EVIDENCE_SCHEMA:
        return False, "strategy_gate_evidence_schema_invalid"
    provider_id = evidence.get("provider_id")
    provider_version = evidence.get("provider_version")
    if (not isinstance(provider_id, str) or not provider_id
            or not isinstance(provider_version, str) or not provider_version):
        return False, "strategy_gate_provider_identity_missing"
    approval = APPROVED_STRATEGY_GATE_PROVIDERS.get((provider_id, provider_version))
    if not isinstance(approval, dict):
        return False, "strategy_gate_provider_not_in_approved_registry"
    for key in ("validation_id", "validation_report_sha256"):
        if (not isinstance(evidence.get(key), str) or not evidence[key]
                or evidence[key] != approval.get(key)):
            return False, "strategy_gate_validation_evidence_not_approved"
    snapshot_ms = row.get("snapshot_ms")
    if (not isinstance(snapshot_ms, int) or isinstance(snapshot_ms, bool)
            or type(evidence.get("snapshot_ms")) is not int
            or evidence["snapshot_ms"] != snapshot_ms):
        return False, "strategy_gate_evidence_not_same_snapshot"
    # These identifiers make every evidence dependency explicit. The provider
    # registry approval is still required; IDs alone are not proof.
    for key in ("security_evidence_id", "sellability_evidence_id",
                "execution_evidence_id", "portfolio_reservation_id"):
        if not isinstance(evidence.get(key), str) or not evidence[key].strip():
            return False, "strategy_gate_evidence_lineage_incomplete"
    if evidence.get("security_decision") not in {
            "eligible_for_strategy_screen", "reject", "abstain"}:
        return False, "strategy_gate_security_status_invalid"
    if evidence.get("sellability_status") not in {"pass", "fail", "unknown"}:
        return False, "strategy_gate_sellability_status_invalid"
    if evidence.get("execution_cost_status") not in {"pass", "fail", "unknown"}:
        return False, "strategy_gate_execution_status_invalid"
    if type(evidence.get("capacity_available")) is not bool:
        return False, "strategy_gate_capacity_status_invalid"
    execution = row.get("execution_context")
    if not isinstance(execution, dict) or reservation_controller is None:
        return False, "atomic_portfolio_reservation_not_verified"
    verified_result = reservation_controller.inspect_reservation(
        reservation_id=evidence.get("portfolio_reservation_id"),
        mint=execution.get("mint"),
        stake_lamports=execution.get("stake_lamports"),
        now_ms=row.get("snapshot_ms"),
    )
    verified = (verified_result.get("reservation")
                if verified_result.get("status") == "pass" else None)
    if not isinstance(verified, dict):
        return False, "atomic_portfolio_reservation_not_verified"
    if (verified.get("mint") != execution.get("mint")
            or verified.get("stake_lamports") != execution.get("stake_lamports")
            or verified.get("status") != "reserved"
            or evidence.get("portfolio_id") != verified.get("portfolio_id")
            or evidence.get("portfolio_reservation_stake_lamports") != verified.get("stake_lamports")
            or evidence.get("portfolio_reservation_version") != verified_result.get("portfolio_version")):
        return False, "atomic_portfolio_reservation_binding_mismatch"
    return True, None


def _valid_execution_cost_evidence(evidence, utility_inputs, row):
    expected = row.get("execution_context")
    result = validate_execution_cost_evidence(evidence, utility_inputs, expected)
    if result.get("status") != "pass":
        return False, result.get("reason", "execution_cost_evidence_invalid")
    approval = APPROVED_EXECUTION_COST_PROVIDERS.get(
        (result["provider_id"], result["provider_version"])
    )
    if not isinstance(approval, dict):
        return False, "execution_cost_provider_not_in_approved_registry"
    for key in ("validation_id", "validation_report_sha256"):
        if result.get(key) != approval.get(key):
            return False, "execution_cost_provider_validation_not_approved"
    return True, None


def evaluate_snapshot_entry(row, regime_state, *, reservation_controller=None):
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
            valid_costs, cost_error = _valid_execution_cost_evidence(
                context.get("execution_cost_evidence"), utility_inputs, row
            )
            if valid_costs:
                utility_result = estimate_entry_net_utility(
                    utility_inputs,
                    confidence_multiplier=context.get("confidence_multiplier", 1.645),
                )
                if utility_result.get("status") == "pass":
                    utility = utility_result["net_utility_lcb_return"]
            else:
                utility_result = {"status": "abstain", "reason_codes": [cost_error]}
        else:
            utility_result = {"status": "abstain", "reason_codes": [forecast_error]}
    elif "entry_utility_lcb" in context:
        utility_result = {"status": "abstain",
                          "reason_codes": ["unversioned_utility_estimate_rejected"]}

    valid_gates, gate_error = _valid_strategy_gate_evidence(
        context.get("gate_evidence"), row, reservation_controller
    )
    if not valid_gates:
        decision = {"action": "abstain", "reason_codes": [gate_error]}
    else:
        gates = context["gate_evidence"]
        decision = evaluate_entry(
            security_decision=gates["security_decision"],
            sellability_status=gates["sellability_status"],
            regime_state=regime_state,
            entry_utility_lcb=utility,
            execution_cost_status=gates["execution_cost_status"],
            capacity_available=gates["capacity_available"],
        )
    return {"action": decision["action"], "reason_codes": decision["reason_codes"],
            "details": decision.get("details"), "utility": utility_result}



def evaluate_snapshot_entry_with_reservation(
        row, regime_state, *, reservation_controller, request_id, now_ms, ttl_ms):
    """Evaluate a candidate and atomically reserve capacity before returning enter.

    This is an offline, in-process research path. It does not commit a position:
    a separately verified fill/position event must drive controller.commit().
    """
    if reservation_controller is None:
        return {"action": "abstain", "reason_codes": ["portfolio_controller_missing"],
                "details": None, "utility": None}
    if not isinstance(row, dict) or not isinstance(row.get("execution_context"), dict):
        return {"action": "abstain", "reason_codes": ["execution_context_missing"],
                "details": None, "utility": None}
    execution = row["execution_context"]
    snapshot_ms = row.get("snapshot_ms")
    if (not isinstance(snapshot_ms, int) or isinstance(snapshot_ms, bool)
            or now_ms != snapshot_ms):
        return {"action": "abstain", "reason_codes": ["reservation_time_not_snapshot_bound"],
                "details": None, "utility": None}
    mint = execution.get("mint")
    stake_lamports = execution.get("stake_lamports")
    if not isinstance(mint, str) or not mint.strip():
        return {"action": "abstain", "reason_codes": ["reservation_mint_missing"],
                "details": None, "utility": None}
    if (not isinstance(stake_lamports, int) or isinstance(stake_lamports, bool)
            or stake_lamports <= 0):
        return {"action": "abstain", "reason_codes": ["reservation_stake_invalid"],
                "details": None, "utility": None}

    # Preflight only: this result is never returned as an entry authorization.
    # The reservation ID in caller evidence is replaced with the controller's
    # actual ID before the final decision is evaluated.
    preflight = evaluate_snapshot_entry(row, regime_state)
    if preflight["action"] != "enter":
        return preflight
    snapshot = reservation_controller.snapshot(now_ms=now_ms)
    if snapshot.get("status") != "pass":
        return {"action": "abstain", "reason_codes": ["portfolio_snapshot_unavailable"],
                "details": snapshot, "utility": preflight.get("utility")}
    reservation = reservation_controller.reserve(
        portfolio_id=reservation_controller.portfolio_id,
        request_id=request_id,
        mint=mint,
        stake_lamports=stake_lamports,
        expected_version=snapshot["portfolio_version"],
        now_ms=now_ms,
        ttl_ms=ttl_ms,
    )
    if reservation.get("status") != "pass":
        return {"action": "abstain", "reason_codes": [reservation.get("reason", "portfolio_reservation_failed")],
                "details": reservation, "utility": preflight.get("utility")}

    reserved = reservation["reservation"]
    verified = reservation_controller.inspect_reservation(
        reservation_id=reserved["reservation_id"], mint=mint,
        stake_lamports=stake_lamports, now_ms=now_ms,
    )
    if verified.get("status") != "pass":
        current = reservation_controller.snapshot(now_ms=now_ms)
        reservation_controller.release(
            reservation_id=reserved["reservation_id"],
            expected_version=current["portfolio_version"], now_ms=now_ms,
        )
        return {"action": "abstain", "reason_codes": ["portfolio_reservation_verification_failed"],
                "details": verified, "utility": preflight.get("utility")}

    final_row = copy.deepcopy(row)
    final_context = final_row.setdefault("strategy_context", {})
    final_gates = final_context.get("gate_evidence")
    if not isinstance(final_gates, dict):
        current = reservation_controller.snapshot(now_ms=now_ms)
        reservation_controller.release(
            reservation_id=reserved["reservation_id"],
            expected_version=current["portfolio_version"], now_ms=now_ms,
        )
        return {"action": "abstain", "reason_codes": ["strategy_gate_evidence_missing"],
                "details": None, "utility": preflight.get("utility")}
    final_gates["portfolio_id"] = reservation_controller.portfolio_id
    final_gates["portfolio_reservation_id"] = reserved["reservation_id"]
    final_gates["portfolio_reservation_version"] = verified["portfolio_version"]
    final_gates["portfolio_reservation_stake_lamports"] = stake_lamports
    final_gates["capacity_available"] = True
    decision = evaluate_snapshot_entry(final_row, regime_state,\n                                       reservation_verification=verified)
    if decision["action"] != "enter":
        current = reservation_controller.snapshot(now_ms=now_ms)
        reservation_controller.release(
            reservation_id=reserved["reservation_id"],
            expected_version=current["portfolio_version"], now_ms=now_ms,
        )
        return decision
    decision["reservation"] = reserved
    decision["reservation_status"] = "reserved_not_committed"
    return decision
