"""Strict point-in-time binding for archived security evidence.

This adapter is diagnostic only. It never turns current-state fixtures into
historical security proof and never authorizes an entry.
"""
from analysis.security_evidence_contract import REQUIRED_CHECKS, validate_record


def classify_security_evidence(record, *, decision_id, mint, decision_slot):
    base = {
        "schema_version": "pumpfun-security-point-in-time-diagnostic-v1",
        "decision_id": decision_id,
        "mint": mint,
        "decision_slot": decision_slot,
        "status": "unknown",
        "reason_codes": [],
        "policy_decision": "not_evaluated",
        "freshness_policy": "not_configured",
    }
    if not isinstance(record, dict):
        return {**base, "reason_codes": ["security_record_missing"]}
    if record.get("mint") != mint:
        return {**base, "reason_codes": ["security_mint_mismatch"]}
    if type(decision_slot) is not int or decision_slot < 0:
        return {**base, "reason_codes": ["decision_slot_missing_or_invalid"]}
    observed_slot = record.get("observed_slot")
    if type(observed_slot) is int and observed_slot > decision_slot:
        return {**base, "status": "rejected_future_evidence",
                "reason_codes": ["security_observed_after_decision"],
                "security_observed_slot": observed_slot}
    raw_checks = record.get("checks")
    check_slots = {
        name: check.get("observed_slot")
        for name, check in raw_checks.items()
        if isinstance(raw_checks, dict) and name in REQUIRED_CHECKS
        and isinstance(check, dict)
    } if isinstance(raw_checks, dict) else {}
    future_checks = {
        name: slot for name, slot in check_slots.items()
        if type(slot) is int and slot > decision_slot
    }
    if future_checks:
        return {**base, "status": "rejected_future_evidence",
                "reason_codes": ["security_check_observed_after_decision"],
                "security_observed_slot": observed_slot,
                "future_check_observed_slots": future_checks}
    errors = validate_record(record)
    if errors:
        return {**base, "reason_codes": ["security_record_contract_invalid"],
                "contract_errors": errors}
    check_slots = {name: record["checks"][name]["observed_slot"]
                   for name in REQUIRED_CHECKS}
    # No max-age policy has been approved. Even a prior, valid record is
    # therefore not accepted as fresh evidence for this decision.
    return {**base, "status": "unknown",
            "reason_codes": ["security_freshness_policy_not_configured"],
            "security_observed_slot": observed_slot,
            "check_observed_slots": check_slots,
            "record_policy_decision": record.get("policy_decision"),
            "record_contract_evaluation": (record.get("contract_evaluation") or {}).get("status"),
            "capture_kind": record.get("capture_kind"),
            "check_statuses": {name: record["checks"][name]["status"]
                               for name in REQUIRED_CHECKS},
            "note": "Causal slot ordering is necessary but insufficient; no approved maximum-age policy exists."}
