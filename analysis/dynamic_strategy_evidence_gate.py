"""Evidence gate for deterministic, net-of-cost dynamic strategy decisions.

This module does not fit a model or decide market direction. It rejects
uncalibrated, reserve-mark-only, overlapping, non-point-in-time, or incomplete
utility evidence before the lower bound can reach the decision contract.
"""
import math
import re

from analysis.dynamic_strategy_contract import (
    evaluate_entry, evaluate_exit, validate_wallet_intelligence_snapshot,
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
                             mint, decision_as_of_ms, observed_slot,
                             minimum_volume_usd, utility_evidence,
                             minimum_holdout_mints,
                             min_market_cap_usd=5_000.0,
                             max_market_cap_usd=10_000.0,
                             max_entry_age_ms=300_000, **entry_gates):
    """Run launch/market screen, causal wallet validation, then net-edge gates.

    This is the deterministic selective-entry path. A candidate screen pass is
    not an entry; every security, sellability, regime, execution, capacity and
    calibrated net-utility gate must also pass.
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
    result = evaluate_entry_with_evidence(
        utility_evidence=utility_evidence,
        decision_as_of_ms=decision_as_of_ms,
        minimum_holdout_mints=minimum_holdout_mints,
        **entry_gates,
    )
    result["candidate_screen"] = candidate["details"]
    result["wallet_intelligence_recorded"] = True
    return result

def evaluate_exit_with_evidence(*, utility_evidence, decision_as_of_ms,
                                minimum_holdout_mints, **exit_gates):
    """Compare executable exit-now value with independently supported continuation.

    Emergency invalidation is an exception: it requires an executable exit quote,
    but must not wait for a continuation estimator to be calibrated.
    """
    if (exit_gates.get("position_open") is not True
            or exit_gates.get("emergency_invalidation") is True):
        return evaluate_exit(**exit_gates, continuation_utility_lcb=None)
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
    return result
