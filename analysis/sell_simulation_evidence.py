"""Strict, offline validation of sell-simulation evidence against an intended position.

A successful simulation is a point-in-time instruction-path check, not a fill
or a guarantee of execution. No RPC, signing, or quote construction occurs here.
"""
from datetime import datetime


def _raw_positive_integer(value):
    if type(value) is int:
        return value if value > 0 else None
    if isinstance(value, str) and value.isascii() and value.isdigit():
        parsed = int(value)
        return parsed if parsed > 0 else None
    return None


def _timestamp(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def validate_sell_simulation_evidence(evidence, expected):
    """Return pass/fail/unknown after exact binding to an intended sell context.

    expected requires mint, token_account, quote_mint, input_amount_raw,
    route_program_ids, snapshot_slot, and evaluated_at.
    """
    if not isinstance(evidence, dict) or evidence.get("status") != "simulated":
        return {"status": "unknown", "reason": "sell_simulation_missing"}
    if evidence.get("success") is False:
        return {"status": "fail", "reason": "sell_instruction_simulation_failed"}
    if not isinstance(expected, dict):
        return {"status": "unknown", "reason": "sell_simulation_expected_context_missing"}

    required_expected = (
        "mint", "token_account", "quote_mint", "input_amount_raw",
        "route_program_ids", "snapshot_slot", "evaluated_at",
    )
    if any(key not in expected for key in required_expected):
        return {"status": "unknown", "reason": "sell_simulation_expected_context_incomplete"}

    expected_amount = _raw_positive_integer(expected.get("input_amount_raw"))
    actual_amount = _raw_positive_integer(evidence.get("input_amount_raw"))
    if expected_amount is None or actual_amount is None:
        return {"status": "unknown", "reason": "sell_simulation_amount_invalid"}

    for field in ("mint", "token_account", "quote_mint"):
        wanted = expected.get(field)
        actual = evidence.get(field)
        if not isinstance(wanted, str) or not wanted or actual != wanted:
            return {"status": "unknown", "reason": f"sell_simulation_{field}_mismatch_or_missing"}
    if actual_amount != expected_amount:
        return {"status": "unknown", "reason": "sell_simulation_position_size_mismatch"}

    wanted_programs = expected.get("route_program_ids")
    actual_programs = evidence.get("route_program_ids")
    if (not isinstance(wanted_programs, list) or not wanted_programs
            or any(not isinstance(x, str) or not x for x in wanted_programs)
            or len(set(wanted_programs)) != len(wanted_programs)
            or actual_programs != wanted_programs):
        return {"status": "unknown", "reason": "sell_simulation_route_programs_mismatch_or_missing"}

    slot = evidence.get("simulation_slot")
    expected_slot = expected.get("snapshot_slot")
    if (type(slot) is not int or slot < 0 or type(expected_slot) is not int
            or expected_slot < 0 or slot != expected_slot):
        return {"status": "unknown", "reason": "sell_simulation_snapshot_slot_mismatch"}
    if evidence.get("commitment") not in {"confirmed", "finalized"}:
        return {"status": "unknown", "reason": "sell_simulation_commitment_not_confirmed"}

    for field in ("provider_id", "provider_version", "simulation_id"):
        if not isinstance(evidence.get(field), str) or not evidence[field]:
            return {"status": "unknown", "reason": f"sell_simulation_{field}_missing"}

    output_amount = _raw_positive_integer(evidence.get("output_amount_raw"))
    minimum_output = _raw_positive_integer(evidence.get("min_output_amount_raw"))
    if output_amount is None or minimum_output is None or minimum_output > output_amount:
        return {"status": "unknown", "reason": "sell_simulation_output_or_minimum_invalid"}

    observed_at = _timestamp(evidence.get("observed_at"))
    expires_at = _timestamp(evidence.get("expires_at"))
    evaluated_at = _timestamp(expected.get("evaluated_at"))
    if observed_at is None or expires_at is None or evaluated_at is None:
        return {"status": "unknown", "reason": "sell_simulation_timestamps_invalid"}
    if observed_at > evaluated_at or expires_at <= evaluated_at or expires_at <= observed_at:
        return {"status": "unknown", "reason": "sell_simulation_expired_or_from_future"}

    if evidence.get("success") is not True:
        return {"status": "unknown", "reason": "sell_simulation_success_not_explicit"}

    return {
        "status": "pass",
        "evidence": {
            "mint": evidence["mint"],
            "token_account": evidence["token_account"],
            "quote_mint": evidence["quote_mint"],
            "input_amount_raw": str(actual_amount),
            "route_program_ids": list(actual_programs),
            "simulation_slot": slot,
            "commitment": evidence["commitment"],
            "output_amount_raw": str(output_amount),
            "min_output_amount_raw": str(minimum_output),
            "provider_id": evidence["provider_id"],
            "provider_version": evidence["provider_version"],
            "simulation_id": evidence["simulation_id"],
            "observed_at": evidence["observed_at"],
            "expires_at": evidence["expires_at"],
            "interpretation": "Instruction path simulated at this snapshot only; not a signed fill or future execution guarantee.",
        },
    }
