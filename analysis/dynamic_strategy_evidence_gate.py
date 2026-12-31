"""Evidence gate for deterministic, net-of-cost dynamic strategy decisions.

This module does not fit a model or decide market direction. It rejects
uncalibrated, reserve-mark-only, overlapping, non-point-in-time, or incomplete
utility evidence before the lower bound can reach the decision contract.
"""
import math
import re

from analysis.dynamic_strategy_contract import (
    evaluate_entry, evaluate_exit, validate_wallet_intelligence_snapshot,
    validate_gate_evidence,
)
from analysis.dynamic_strategy_market_snapshot import screen_candidate

EVIDENCE_SCHEMA = "pumpfun-net-utility-evidence-v1"
# Production remains disabled until an independent reviewer approves an exact
# estimator/version + report + dataset + frozen policy tuple.
APPROVED_NET_UTILITY_ESTIMATORS = {}
ENTRY_PURPOSE = "entry_utility"
CONTINUATION_PURPOSE = "continuation_utility"

ALLOWED_ESTIMATOR_FAMILIES = {"deterministic_rules", "deterministic_statistics"}

REQUIRED_NET_COSTS = (
    "entry_protocol_fee",
    "exit_protocol_fee",
    "network_fee",
    "priority_fee",
    "slippage",
    "price_impact",
    "failed_or_unfilled_orders",
    "latency_adverse_selection",
)

_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _uint(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def validate_net_utility_evidence(evidence, *, purpose, decision_as_of_ms,
                                  minimum_holdout_mints):
    """Validate provenance/calibration claims; does not independently audit them."""
    errors = []
    if not isinstance(evidence, dict):
        return {"status": "abstain", "reason_codes": ["evidence_not_object"]}
    if evidence.get("schema_version") != EVIDENCE_SCHEMA:
        errors.append("evidence_schema_invalid")
    if purpose not in (ENTRY_PURPOSE, CONTINUATION_PURPOSE):
        errors.append("purpose_invalid")
    if evidence.get("purpose") != purpose:
        errors.append("evidence_purpose_mismatch")
    for field in ("estimator_id", "estimator_version", "uncertainty_method"):
        if not _text(evidence.get(field)):
            errors.append(field + "_missing")
    if evidence.get("decision_mode") != "deterministic":
        errors.append("decision_mode_not_deterministic")
    if evidence.get("estimator_family") not in ALLOWED_ESTIMATOR_FAMILIES:
        errors.append("estimator_family_not_deterministic")
    for field in ("online_learning", "automatic_retraining", "policy_self_modification"):
        if evidence.get(field) is not False:
            errors.append(field + "_must_be_disabled")
    if evidence.get("calibration_status") != "calibrated":
        errors.append("estimator_not_calibrated")
    if evidence.get("measurement_basis") not in (
            "executable_quote_replay", "paper_fills"):
        errors.append("measurement_basis_not_executable")
    for field in ("trained_through_ms", "holdout_start_ms",
                  "holdout_end_ms", "as_of_ms"):
        if not _uint(evidence.get(field)):
            errors.append(field + "_invalid")
    if _uint(evidence.get("trained_through_ms")) and _uint(evidence.get("holdout_start_ms")):
        if evidence["trained_through_ms"] >= evidence["holdout_start_ms"]:
            errors.append("training_overlaps_holdout")
    if _uint(evidence.get("holdout_start_ms")) and _uint(evidence.get("holdout_end_ms")):
        if evidence["holdout_start_ms"] > evidence["holdout_end_ms"]:
            errors.append("holdout_time_order_invalid")
    if _uint(evidence.get("holdout_end_ms")) and _uint(evidence.get("as_of_ms")):
        if evidence["holdout_end_ms"] > evidence["as_of_ms"]:
            errors.append("holdout_not_complete_as_of_decision")
    if not _uint(decision_as_of_ms) or evidence.get("as_of_ms") != decision_as_of_ms:
        errors.append("utility_evidence_not_current_as_of")
    if (not _uint(minimum_holdout_mints) or minimum_holdout_mints < 1
            or not _uint(evidence.get("holdout_mint_count"))
            or evidence.get("holdout_mint_count", 0) < minimum_holdout_mints):
        errors.append("independent_holdout_sample_too_small")
    holdout_count = evidence.get("holdout_mint_count")
    resolved_count = evidence.get("resolved_holdout_mint_count")
    if (not _uint(resolved_count) or not _uint(holdout_count)
            or resolved_count > holdout_count):
        errors.append("resolved_holdout_count_invalid")
    elif _uint(minimum_holdout_mints) and resolved_count < minimum_holdout_mints:
        errors.append("resolved_holdout_sample_too_small")
    for field in ("independent_holdout", "mint_disjoint",
                  "policy_frozen_before_holdout"):
        if evidence.get(field) is not True:
            errors.append(field + "_not_proven")
    costs = evidence.get("net_cost_coverage")
    if not isinstance(costs, dict):
        errors.append("net_cost_coverage_missing")
    else:
        for component in REQUIRED_NET_COSTS:
            if costs.get(component) is not True:
                errors.append("net_cost_component_missing:" + component)
    for field in ("calibration_report_sha256", "dataset_manifest_sha256",
                  "policy_spec_sha256"):
        value = evidence.get(field)
        if not isinstance(value, str) or not _SHA256.fullmatch(value):
            errors.append(field + "_invalid")
    lower_bound = evidence.get("lower_bound_bps")
    if not _finite(lower_bound):
        errors.append("lower_bound_bps_invalid")
    if not errors:
        estimator_key = (evidence["estimator_id"], evidence["estimator_version"])
        approval = APPROVED_NET_UTILITY_ESTIMATORS.get(estimator_key)
        if not isinstance(approval, dict) or approval.get("status") != "approved":
            errors.append("estimator_not_independently_approved")
        else:
            if (not _text(approval.get("approval_id"))
                    or approval.get("approval_id") != evidence.get("approval_id")):
                errors.append("estimator_approval_identity_mismatch")
            for field in ("calibration_report_sha256", "dataset_manifest_sha256",
                          "policy_spec_sha256", "decision_mode", "estimator_family"):
                if approval.get(field) != evidence.get(field):
                    errors.append("estimator_approval_binding_mismatch:" + field)
            if (not _uint(approval.get("minimum_holdout_mints"))
                    or evidence.get("holdout_mint_count", 0) < approval.get("minimum_holdout_mints", 1)
                    or evidence.get("resolved_holdout_mint_count", 0) < approval.get("minimum_holdout_mints", 1)):
                errors.append("approved_holdout_minimum_not_met")
            if (not _uint(approval.get("approved_at_ms"))
                    or approval.get("approved_at_ms", decision_as_of_ms + 1) > decision_as_of_ms):
                errors.append("estimator_approval_not_effective_as_of")
            if not _text(approval.get("reviewer_id")):
                errors.append("independent_reviewer_missing")
    if errors:
        return {"status": "abstain", "reason_codes": errors}
    return {
        "status": "pass",
        "reason_codes": ["independent_net_utility_evidence_contract_passed"],
        "purpose": purpose,
        "lower_bound_bps": float(lower_bound),
        "estimator_id": evidence["estimator_id"],
        "estimator_version": evidence["estimator_version"],
        "holdout_mint_count": evidence["holdout_mint_count"],
        "resolved_holdout_mint_count": evidence["resolved_holdout_mint_count"],
    }


def evaluate_entry_with_evidence(*, utility_evidence, decision_as_of_ms,
                                 minimum_holdout_mints, **entry_gates):
    """Authorize only when the entry lower bound has complete independent evidence."""
    validation = validate_net_utility_evidence(
        utility_evidence, purpose=ENTRY_PURPOSE,
        decision_as_of_ms=decision_as_of_ms,
        minimum_holdout_mints=minimum_holdout_mints,
    )
    if validation["status"] != "pass":
        return {"action": "abstain",
                "reason_codes": ["entry_utility_evidence_invalid", *validation["reason_codes"]]}
    result = evaluate_entry(
        **entry_gates,
        entry_utility_lcb=validation["lower_bound_bps"] / 10_000.0,
    )
    result["utility_evidence"] = validation
    return result



def evaluate_selective_entry(*, market_snapshot, wallet_intelligence_snapshot,
                             security_evidence, execution_evidence, portfolio_evidence,
                             regime_state, mint, decision_as_of_ms, observed_slot,
                             minimum_volume_usd, utility_evidence,
                             minimum_holdout_mints,
                             min_market_cap_usd=5_000.0,
                             max_market_cap_usd=10_000.0,
                             max_entry_age_ms=300_000):
    """Run selective entry using provenance-bound gate evidence only.

    Raw security/sellability/cost/capacity status strings are deliberately not
    accepted here. The values used by the decision are extracted from typed,
    same-mint, same-decision-time evidence envelopes.
    """
    candidate = screen_candidate(
        market_snapshot, mint=mint, decision_as_of_ms=decision_as_of_ms,
        observed_slot=observed_slot, minimum_volume_usd=minimum_volume_usd,
        min_market_cap_usd=min_market_cap_usd,
        max_market_cap_usd=max_market_cap_usd,
        max_entry_age_ms=max_entry_age_ms,
    )
    if candidate["action"] != "candidate":
        return candidate
    wallet_errors = validate_wallet_intelligence_snapshot(
        wallet_intelligence_snapshot, mint=mint,
        observed_at_ms=decision_as_of_ms, observed_slot=observed_slot,
    )
    if wallet_errors:
        return {"action": "abstain",
                "reason_codes": ["wallet_intelligence_snapshot_invalid", *wallet_errors]}
    gate_record = {
        "security": security_evidence,
        "execution": execution_evidence,
        "portfolio": portfolio_evidence,
    }
    gate_errors = validate_gate_evidence(
        gate_record, mint=mint, observed_at_ms=decision_as_of_ms,
        observed_slot=observed_slot,
    )
    if gate_errors:
        return {"action": "abstain",
                "reason_codes": ["gate_evidence_invalid", *gate_errors]}
    result = evaluate_entry_with_evidence(
        utility_evidence=utility_evidence,
        decision_as_of_ms=decision_as_of_ms,
        minimum_holdout_mints=minimum_holdout_mints,
        security_decision=security_evidence["decision"],
        sellability_status=execution_evidence["sellability_status"],
        regime_state=regime_state,
        execution_cost_status=execution_evidence["cost_status"],
        capacity_available=portfolio_evidence["capacity_available"],
    )
    result["candidate_screen"] = candidate["details"]
    result["wallet_intelligence_recorded"] = True
    result["gate_evidence_ids"] = {
        "security": security_evidence["evidence_id"],
        "execution": execution_evidence["evidence_id"],
        "portfolio": portfolio_evidence["evidence_id"],
    }
    result["portfolio_version"] = portfolio_evidence["portfolio_version"]
    result["execution_reference_id"] = execution_evidence["execution_reference_id"]
    return result


def validate_exit_quote_evidence(evidence, *, mint, position_id,
                                  decision_as_of_ms, observed_slot):
    """Validate an executable/paper exit reference bound to this open position."""
    errors = []
    if not isinstance(evidence, dict):
        return {"status": "abstain", "reason_codes": ["exit_quote_evidence_invalid"]}
    if evidence.get("schema_version") != "pumpfun-exit-quote-evidence-v1":
        errors.append("exit_quote_schema_invalid")
    if evidence.get("mint") != mint:
        errors.append("exit_quote_mint_mismatch")
    if evidence.get("position_id") != position_id or not _text(position_id):
        errors.append("exit_quote_position_mismatch")
    if (not _uint(evidence.get("as_of_ms"))
            or evidence.get("as_of_ms") != decision_as_of_ms):
        errors.append("exit_quote_not_decision_time")
    if (not _uint(evidence.get("as_of_slot")) or not _uint(observed_slot)):
        errors.append("exit_quote_slot_invalid")
    elif evidence.get("as_of_slot") != observed_slot:
        errors.append("exit_quote_slot_mismatch")
    if not _text(evidence.get("quote_id")):
        errors.append("exit_quote_id_missing")
    if not isinstance(evidence.get("source_manifest_sha256"), str) or not _SHA256.fullmatch(evidence["source_manifest_sha256"]):
        errors.append("exit_quote_source_manifest_invalid")
    if evidence.get("quote_basis") not in ("executable_quote_replay", "paper_fill"):
        errors.append("exit_quote_basis_invalid")
    if not _finite(evidence.get("exit_now_net_value_bps")):
        errors.append("exit_quote_net_value_invalid")
    if errors:
        return {"status": "abstain", "reason_codes": errors}
    return {
        "status": "pass", "reason_codes": ["position_bound_exit_quote_valid"],
        "exit_now_net_value": float(evidence["exit_now_net_value_bps"]) / 10_000.0,
        "quote_id": evidence["quote_id"],
    }


def evaluate_exit_with_evidence(*, utility_evidence, decision_as_of_ms,
                                minimum_holdout_mints, mint=None,
                                position_id=None, observed_slot=None,
                                exit_quote_evidence=None, **exit_gates):
    """Compare continuation with a fresh exit reference bound to mint + position.

    Emergency invalidation bypasses continuation calibration, never quote
    provenance. No-position decisions do not need an exit quote or estimator.
    """
    if exit_gates.get("position_open") is not True:
        exit_gates.setdefault("executable_exit_status", "missing")
        exit_gates.setdefault("exit_now_net_value", None)
        return evaluate_exit(**exit_gates, continuation_utility_lcb=None)
    quote = validate_exit_quote_evidence(
        exit_quote_evidence, mint=mint, position_id=position_id,
        decision_as_of_ms=decision_as_of_ms, observed_slot=observed_slot,
    )
    if quote["status"] != "pass":
        return {"action": "abstain",
                "reason_codes": ["executable_exit_quote_evidence_invalid", *quote["reason_codes"]]}
    exit_gates["executable_exit_status"] = "pass"
    exit_gates["exit_now_net_value"] = quote["exit_now_net_value"]
    if exit_gates.get("emergency_invalidation") is True:
        result = evaluate_exit(**exit_gates, continuation_utility_lcb=None)
        result["exit_quote_id"] = quote["quote_id"]
        return result
    validation = validate_net_utility_evidence(
        utility_evidence, purpose=CONTINUATION_PURPOSE,
        decision_as_of_ms=decision_as_of_ms,
        minimum_holdout_mints=minimum_holdout_mints,
    )
    if validation["status"] != "pass":
        return {"action": "abstain",
                "reason_codes": ["continuation_utility_evidence_invalid", *validation["reason_codes"]]}
    result = evaluate_exit(
        **exit_gates,
        continuation_utility_lcb=validation["lower_bound_bps"] / 10_000.0,
    )
    result["utility_evidence"] = validation
    result["exit_quote_id"] = quote["quote_id"]
    return result
