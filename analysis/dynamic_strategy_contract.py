"""Canonical deterministic decision contract for dynamic strategy research.

This module contains no fitted strategy, network access, wallet signing, timers,
or live execution. It validates an as-of decision record and applies only
fail-closed integrity gates plus explicit utility comparisons.
"""

import math

from analysis.dynamic_strategy_market_snapshot import validate_market_state_snapshot

SCHEMA_VERSION = "pumpfun-dynamic-decision-v3"
POLICY_VERSION = "pumpfun-dynamic-policy-skeleton-v3"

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


def validate_wallet_intelligence_snapshot(snapshot, *, mint,
                                         observed_at_ms, observed_slot):
    """Validate causal wallet context while preserving unknowns as null, never zero."""
    errors = []
    if not isinstance(snapshot, dict):
        return ["wallet_intelligence_snapshot_invalid"]
    if snapshot.get("schema_version") != "pumpfun-wallet-intelligence-v1":
        errors.append("wallet_intelligence_schema_invalid")
    if snapshot.get("mint") != mint:
        errors.append("wallet_intelligence_mint_mismatch")
    as_of_ms = snapshot.get("as_of_ms")
    as_of_slot = snapshot.get("as_of_slot")
    if (not isinstance(as_of_ms, int) or isinstance(as_of_ms, bool)
            or not isinstance(observed_at_ms, int) or isinstance(observed_at_ms, bool)
            or as_of_ms < 0 or as_of_ms > observed_at_ms):
        errors.append("wallet_intelligence_not_point_in_time")
    if (not isinstance(as_of_slot, int) or isinstance(as_of_slot, bool)
            or not isinstance(observed_slot, int) or isinstance(observed_slot, bool)
            or as_of_slot < 0 or as_of_slot > observed_slot):
        errors.append("wallet_intelligence_slot_not_point_in_time")
    for field in ("source_manifest_sha256", "wallet_set_sha256"):
        value = snapshot.get(field)
        if (not isinstance(value, str) or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)):
            errors.append("wallet_intelligence_" + field + "_invalid")
    features = snapshot.get("features")
    coverage = snapshot.get("coverage")
    if not isinstance(features, dict):
        errors.append("wallet_intelligence_features_invalid")
        features = {}
    if not isinstance(coverage, dict):
        errors.append("wallet_intelligence_coverage_invalid")
        coverage = {}
    count_features = {
        "creator_prior_launch_count", "linked_creator_wallet_count",
        "wallet_graph_cluster_count",
    }
    share_features = {
        "creator_sell_pressure_ratio", "early_wallet_concentration",
        "top_buyer_share", "known_sniper_buy_share", "fresh_wallet_buy_share",
        "repeat_wallet_buy_share", "cross_mint_history_coverage",
    }
    required = count_features | share_features | {"creator_net_sell_sol"}
    for name in sorted(required):
        if name not in features or name not in coverage:
            errors.append("wallet_intelligence_feature_or_coverage_missing:" + name)
            continue
        status = coverage[name]
        value = features[name]
        if status not in ("complete", "partial", "unknown"):
            errors.append("wallet_intelligence_coverage_status_invalid:" + name)
        elif status != "complete":
            if value is not None:
                errors.append("unverified_wallet_feature_must_be_null:" + name)
            continue
        elif name in count_features:
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                errors.append("wallet_intelligence_count_invalid:" + name)
        elif name in share_features:
            if not _number(value) or not 0.0 <= float(value) <= 1.0:
                errors.append("wallet_intelligence_share_invalid:" + name)
        elif name == "creator_net_sell_sol" and not _number(value):
            errors.append("wallet_intelligence_net_sell_invalid")
    return errors


def _validate_bound_evidence(snapshot, *, kind, mint, observed_at_ms, observed_slot):
    """Require decision-time, same-mint provenance for a gate evidence envelope."""
    errors = []
    if not isinstance(snapshot, dict):
        return [kind + "_evidence_invalid"]
    expected_schema = {
        "security": "pumpfun-security-decision-v1",
        "execution": "pumpfun-execution-evidence-v1",
        "portfolio": "pumpfun-portfolio-capacity-v1",
    }[kind]
    if snapshot.get("schema_version") != expected_schema:
        errors.append(kind + "_evidence_schema_invalid")
    if snapshot.get("mint") != mint:
        errors.append(kind + "_evidence_mint_mismatch")
    as_of_ms = snapshot.get("as_of_ms")
    as_of_slot = snapshot.get("as_of_slot")
    if (not isinstance(as_of_ms, int) or isinstance(as_of_ms, bool)
            or not isinstance(observed_at_ms, int) or isinstance(observed_at_ms, bool)
            or as_of_ms != observed_at_ms):
        errors.append(kind + "_evidence_not_decision_time")
    if (not isinstance(as_of_slot, int) or isinstance(as_of_slot, bool)
            or as_of_slot < 0
            or not isinstance(observed_slot, int) or isinstance(observed_slot, bool)
            or observed_slot < 0 or as_of_slot > observed_slot):
        errors.append(kind + "_evidence_slot_invalid")
    digest = snapshot.get("source_manifest_sha256")
    if (not isinstance(digest, str) or len(digest) != 64
            or any(char not in "0123456789abcdef" for char in digest)):
        errors.append(kind + "_evidence_source_manifest_invalid")
    if not isinstance(snapshot.get("evidence_id"), str) or not snapshot.get("evidence_id"):
        errors.append(kind + "_evidence_id_invalid")
    if kind == "security" and snapshot.get("decision") not in (
            "eligible_for_strategy_screen", "reject", "abstain"):
        errors.append("security_evidence_decision_invalid")
    if kind == "execution":
        if snapshot.get("sellability_status") not in ("pass", "fail", "unknown"):
            errors.append("execution_sellability_status_invalid")
        if snapshot.get("cost_status") not in ("pass", "fail", "unknown"):
            errors.append("execution_cost_status_invalid")
        if snapshot.get("quote_basis") not in ("executable_quote_replay", "paper_fill"):
            errors.append("execution_quote_basis_invalid")
        if not isinstance(snapshot.get("execution_reference_id"), str) or not snapshot.get("execution_reference_id"):
            errors.append("execution_reference_id_invalid")
        reference_as_of = snapshot.get("execution_reference_as_of_ms")
        if (not isinstance(reference_as_of, int) or isinstance(reference_as_of, bool)
                or reference_as_of != observed_at_ms):
            errors.append("execution_reference_not_decision_time")
    if kind == "portfolio":
        if not isinstance(snapshot.get("capacity_available"), bool):
            errors.append("portfolio_capacity_status_invalid")
        version = snapshot.get("portfolio_version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 0:
            errors.append("portfolio_version_invalid")
    return errors



def validate_gate_evidence(record, *, mint, observed_at_ms, observed_slot):
    """Validate the three point-in-time gate envelopes used by selective entry."""
    if not isinstance(record, dict):
        return ["gate_evidence_record_invalid"]
    errors = []
    for kind in ("security", "execution", "portfolio"):
        errors.extend(_validate_bound_evidence(
            record.get(kind), kind=kind, mint=mint,
            observed_at_ms=observed_at_ms, observed_slot=observed_slot,
        ))
    return errors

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
                  "wallet_intelligence", "execution", "portfolio", "lineage"):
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
    for field in ("security", "market_state", "wallet_intelligence",
                  "execution", "portfolio", "decision", "lineage"):
        if not isinstance(record.get(field), dict):
            errors.append(f"{field}_invalid")
    for kind in ("security", "execution", "portfolio"):
        errors.extend(_validate_bound_evidence(
            record.get(kind), kind=kind, mint=record.get("mint"),
            observed_at_ms=record.get("observed_at_ms"),
            observed_slot=record.get("observed_slot"),
        ))
    errors.extend(validate_wallet_intelligence_snapshot(
        record.get("wallet_intelligence"), mint=record.get("mint"),
        observed_at_ms=record.get("observed_at_ms"),
        observed_slot=record.get("observed_slot"),
    ))
    errors.extend(validate_market_state_snapshot(
        record.get("market_state"), mint=record.get("mint"),
        decision_as_of_ms=record.get("observed_at_ms"),
        observed_slot=record.get("observed_slot"),
    ))
    decision = record.get("decision")
    if isinstance(decision, dict):
        action = decision.get("action")
        if action not in ENTRY_ACTIONS | EXIT_ACTIONS:
            errors.append("decision_action_invalid")
        if not isinstance(decision.get("reason_codes"), list) or not decision.get("reason_codes"):
            errors.append("decision_reason_codes_missing")
    return errors
