"""Fail-closed evaluator for the Pump.fun security evidence contract.

This validates evidence completeness and status consistency. It deliberately
does not decode chain accounts or decide which authority/extension values are
safe; those decisions belong to a separately versioned policy.
"""
from datetime import datetime

REQUIRED_CHECKS = (
    "mint_authority", "freeze_authority", "token_program", "token_extensions",
    "metadata_authority", "bonding_curve", "migration", "liquidity", "sellability",
)
ALLOWED_STATUSES = {"pass", "fail", "unknown", "stale", "not_applicable"}


def _is_nonnegative_int(value):
    # bool subclasses int in Python, but is never a valid slot number.
    return type(value) is int and value >= 0


def validate_record(record):
    errors = []
    if not isinstance(record, dict):
        return ["record must be an object"]
    if record.get("schema_version") != "pumpfun-security-evidence-v1":
        errors.append("unsupported or missing schema_version")
    if not isinstance(record.get("mint"), str) or not 32 <= len(record["mint"]) <= 44:
        errors.append("mint must be an address-like identifier of length 32..44")
    if not isinstance(record.get("policy_version"), str) or not record["policy_version"]:
        errors.append("policy_version is required")
    if not _is_nonnegative_int(record.get("observed_slot")):
        errors.append("observed_slot must be a non-negative integer")
    record_time = _validate_timestamp(record.get("observed_at"), "observed_at", errors)

    checks = record.get("checks")
    if not isinstance(checks, dict):
        errors.append("checks must be an object")
        return errors
    for name in REQUIRED_CHECKS:
        check = checks.get(name)
        if not isinstance(check, dict):
            errors.append(f"missing required check: {name}")
            continue
        status = check.get("status")
        if not isinstance(status, str) or status not in ALLOWED_STATUSES:
            errors.append(f"{name}.status is missing or invalid")
        if not _is_nonnegative_int(check.get("observed_slot")):
            errors.append(f"{name}.observed_slot must be a non-negative integer")
        check_time = _validate_timestamp(check.get("observed_at"), f"{name}.observed_at", errors)
        if _is_nonnegative_int(check.get("observed_slot")) and _is_nonnegative_int(record.get("observed_slot")):
            if check["observed_slot"] > record["observed_slot"]:
                errors.append(f"{name}.observed_slot is later than the decision snapshot")
        if record_time is not None and check_time is not None and check_time > record_time:
            errors.append(f"{name}.observed_at is later than the decision snapshot")
        source = check.get("source")
        if not isinstance(source, dict):
            errors.append(f"{name}.source must be an object")
        else:
            for field in ("provider", "method", "account", "program_id"):
                if field not in source:
                    errors.append(f"{name}.source.{field} is required")
            for field in ("provider", "method"):
                if not isinstance(source.get(field), str) or not source[field]:
                    errors.append(f"{name}.source.{field} must be a non-empty string")
        if status == "pass" and check.get("evidence") is None:
            errors.append(f"{name}.evidence is required for a passing check")
        if status == "not_applicable":
            if name != "liquidity":
                errors.append(f"{name} cannot be marked not_applicable")
            if not check.get("not_applicable_reason"):
                errors.append(f"{name}.not_applicable_reason is required")
            migration = checks.get("migration") or {}
            migration_evidence = migration.get("evidence") or {}
            if (name == "liquidity" and
                    (migration.get("status") != "pass" or
                     not isinstance(migration_evidence, dict) or
                     migration_evidence.get("state") != "not_migrated")):
                errors.append(
                    "liquidity may be not_applicable only when a passing migration "
                    "check explicitly records evidence.state='not_migrated'"
                )
        if status in {"fail", "unknown", "stale"} and not check.get("reason"):
            errors.append(f"{name}.reason is required for status {status}")
    return errors


def _validate_timestamp(value, label, errors):
    if not isinstance(value, str) or not value:
        errors.append(f"{label} must be an ISO-8601 timestamp")
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            errors.append(f"{label} must include a timezone")
            return None
        return parsed
    except ValueError:
        errors.append(f"{label} must be a valid ISO-8601 timestamp")
        return None


def evaluate_record(record):
    """Return eligible/reject/abstain; unknown and stale always fail closed."""
    errors = validate_record(record)
    if errors:
        return {"status": "abstain", "reason": "invalid_evidence_record", "errors": errors}
    statuses = {name: record["checks"][name]["status"] for name in REQUIRED_CHECKS}
    if "fail" in statuses.values():
        return {"status": "reject", "reason": "verified_security_check_failed", "checks": statuses}
    if any(value in {"unknown", "stale"} for value in statuses.values()):
        return {"status": "abstain", "reason": "critical_security_evidence_unknown_or_stale", "checks": statuses}
    return {"status": "eligible_for_strategy_screen", "reason": "all_required_security_checks_passed_or_explicitly_not_applicable", "checks": statuses}
