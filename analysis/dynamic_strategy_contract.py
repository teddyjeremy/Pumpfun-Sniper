"""Canonical deterministic decision contract for dynamic strategy research.

This module contains no fitted strategy, network access, wallet signing, timers,
or live execution. It validates an as-of decision record and applies only
fail-closed integrity gates plus explicit utility comparisons.
"""

import math

SCHEMA_VERSION = "pumpfun-dynamic-decision-v1"
POLICY_VERSION = "pumpfun-dynamic-policy-skeleton-v1"

ENTRY_ACTIONS = {"enter", "monitor", "abstain", "reject"}
EXIT_ACTIONS = {"exit", "hold", "abstain", "no_position"}
VALID_REGIME_STATES = {
    "coordinated_accumulation", "organic_expansion", "whale_impulse",
    "second_wave", "exhaustion", "distribution",
}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _result(action, *reasons, details=None):
    out = {"action": action, "reason_codes": list(reasons)}
    if details is not None:
        out["details"] = details
    return out


def evaluate_entry(*, security_decision, sellability_status, regime_state,
                   entry_utility_lcb, execution_cost_status, capacity_available):
    """Apply hard gates before considering an already-computed utility bound.

    Utility estimation and feature construction belong to upstream, versioned
    research modules. This function never invents missing values or thresholds.
    """
    if security_decision == "reject":
        return _result("reject", "verified_security_failure")
    if security_decision != "eligible_for_strategy_screen":
        return _result("abstain", "security_not_eligible_or_unknown")
    if sellability_status != "pass":
        return _result("abstain", "sellability_not_verified")
    if regime_state not in VALID_REGIME_STATES:
        return _result("abstain", "market_regime_unknown_or_unrecognized")
    if execution_cost_status != "pass":
        return _result("abstain", "execution_costs_incomplete")
    if capacity_available is not True:
        return _result("abstain", "portfolio_capacity_unavailable")
    if not _number(entry_utility_lcb):
        return _result("abstain", "entry_utility_bound_missing")
    if float(entry_utility_lcb) <= 0.0:
        return _result("monitor", "conservative_net_utility_not_positive",
                       details={"entry_utility_lcb": float(entry_utility_lcb)})
    return _result("enter", "all_entry_gates_passed",
                   details={"entry_utility_lcb": float(entry_utility_lcb)})


def evaluate_exit(*, position_open, emergency_invalidation,
                  executable_exit_status, exit_now_net_value,
                  continuation_utility_lcb):
    """Compare exiting now with continuation; never use elapsed time as a trigger."""
    if position_open is not True:
        return _result("no_position", "position_not_open")
    if executable_exit_status != "pass":
        reason = ("emergency_exit_quote_unavailable" if emergency_invalidation is True
                  else "executable_exit_quote_unavailable")
        return _result("abstain", reason)
    if emergency_invalidation is True:
        return _result("exit", "emergency_thesis_or_integrity_invalidation")
    if not _number(exit_now_net_value):
        return _result("abstain", "exit_now_value_missing")
    if not _number(continuation_utility_lcb):
        return _result("abstain", "continuation_utility_bound_missing")
    exit_value = float(exit_now_net_value)
    continuation = float(continuation_utility_lcb)
    if continuation < exit_value:
        return _result("exit", "continuation_value_below_executable_exit",
                       details={"exit_now_net_value": exit_value,
                                "continuation_utility_lcb": continuation})
    return _result("hold", "continuation_value_not_below_executable_exit",
                   details={"exit_now_net_value": exit_value,
                            "continuation_utility_lcb": continuation})


def validate_decision_event(record):
    """Validate the minimum provenance and causal contract for one decision row."""
    errors = []
    if not isinstance(record, dict):
        return ["record_not_object"]
    if record.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version_invalid")
    for field in ("event_id", "mint", "policy_version", "observed_at_ms",
                  "observed_slot", "chain_component_id", "chain_position",
                  "decision", "feature_snapshot", "security", "market_state",
                  "execution", "portfolio", "lineage"):
        if field not in record:
            errors.append(f"{field}_missing")
    if not isinstance(record.get("event_id"), str) or not record.get("event_id"):
        errors.append("event_id_invalid")
    if not isinstance(record.get("mint"), str) or not record.get("mint"):
        errors.append("mint_invalid")
    for field in ("observed_at_ms", "observed_slot", "chain_position"):
        value = record.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            errors.append(f"{field}_invalid")
    if not isinstance(record.get("chain_component_id"), str) or not record.get("chain_component_id"):
        errors.append("chain_component_id_invalid")
    feature = record.get("feature_snapshot")
    if not isinstance(feature, dict):
        errors.append("feature_snapshot_invalid")
    else:
        as_of = feature.get("as_of_ms")
        observed_at = record.get("observed_at_ms")
        if (not isinstance(as_of, int) or isinstance(as_of, bool)
                or not isinstance(observed_at, int) or isinstance(observed_at, bool)
                or as_of > observed_at):
            errors.append("feature_snapshot_not_point_in_time")
        if not isinstance(feature.get("values"), dict):
            errors.append("feature_values_invalid")
        if not isinstance(feature.get("coverage"), dict):
            errors.append("feature_coverage_invalid")
    for field in ("security", "market_state", "execution", "portfolio",
                  "decision", "lineage"):
        if not isinstance(record.get(field), dict):
            errors.append(f"{field}_invalid")
    decision = record.get("decision")
    if isinstance(decision, dict):
        action = decision.get("action")
        if action not in ENTRY_ACTIONS | EXIT_ACTIONS:
            errors.append("decision_action_invalid")
        if not isinstance(decision.get("reason_codes"), list) or not decision.get("reason_codes"):
            errors.append("decision_reason_codes_missing")
    return errors
