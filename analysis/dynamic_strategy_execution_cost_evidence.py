"""Fail-closed provenance validation for strategy execution-cost inputs.

This module validates offline evidence envelopes only. It does not obtain
quotes, estimate costs, or authenticate providers. The approval registry lives
in the adapter and is intentionally empty.
"""
import math
from datetime import datetime

COST_FIELDS = (
    "protocol_fee_bps", "creator_fee_bps",
    "entry_impact_bps", "exit_impact_bps",
    "entry_slippage_bps", "exit_slippage_bps",
    "delay_adverse_bps",
    "network_fee_entry_lamports", "network_fee_exit_lamports",
)
EVIDENCE_FIELDS = COST_FIELDS + ("uncertainty_sd_bps",)
LAMPORT_FIELDS = {
    "network_fee_entry_lamports", "network_fee_exit_lamports",
}
MAX_U64 = (1 << 64) - 1
ALLOWED_SOURCE_KINDS = {
    "protocol_fee_bps": {"protocol_fee_schedule"},
    "creator_fee_bps": {"creator_fee_schedule"},
    "entry_impact_bps": {"executable_quote"},
    "exit_impact_bps": {"executable_quote"},
    "entry_slippage_bps": {"executable_quote"},
    "exit_slippage_bps": {"executable_quote"},
    "delay_adverse_bps": {"latency_model", "measured_execution"},
    "network_fee_entry_lamports": {"network_fee_quote", "fee_market_estimate"},
    "network_fee_exit_lamports": {"network_fee_quote", "fee_market_estimate"},
    "uncertainty_sd_bps": {"uncertainty_calibration"},
}


def _aware(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _same_numeric(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return False
    if not isinstance(left, (int, float)) or not isinstance(right, (int, float)):
        return False
    try:
        return math.isfinite(left) and math.isfinite(right) and left == right
    except (OverflowError, TypeError, ValueError):
        return False


def validate_execution_cost_evidence(evidence, utility_inputs, expected_context):
    """Validate source lineage, value binding, position and freshness.

    Returns pass only when the caller separately approves this provider.
    This function's pass means structurally complete evidence, not trusted cost.
    """
    if not isinstance(evidence, dict):
        return {"status": "unknown", "reason": "execution_cost_evidence_missing"}
    if evidence.get("schema_version") != "pumpfun-execution-cost-evidence-v1":
        return {"status": "unknown", "reason": "execution_cost_schema_invalid"}
    if not isinstance(utility_inputs, dict) or not isinstance(expected_context, dict):
        return {"status": "unknown", "reason": "execution_cost_context_missing"}
    for field in ("mint", "quote_mint", "stake_lamports", "route_program_ids",
                  "snapshot_ms", "evaluated_at"):
        if field not in expected_context:
            return {"status": "unknown", "reason": "execution_cost_context_incomplete"}
    if evidence.get("mint") != expected_context["mint"] or not isinstance(expected_context["mint"], str):
        return {"status": "unknown", "reason": "execution_cost_mint_mismatch"}
    if evidence.get("quote_mint") != expected_context["quote_mint"] or not isinstance(expected_context["quote_mint"], str):
        return {"status": "unknown", "reason": "execution_cost_quote_mint_mismatch"}
    if type(expected_context["stake_lamports"]) is not int or expected_context["stake_lamports"] <= 0:
        return {"status": "unknown", "reason": "execution_cost_stake_invalid"}
    if (utility_inputs.get("stake_lamports") != expected_context["stake_lamports"]
            or type(utility_inputs.get("stake_lamports")) is not int
            or type(evidence.get("stake_lamports")) is not int
            or evidence.get("stake_lamports") != expected_context["stake_lamports"]):
        return {"status": "unknown", "reason": "execution_cost_stake_mismatch"}
    route = expected_context["route_program_ids"]
    if not isinstance(route, list) or not route or evidence.get("route_program_ids") != route:
        return {"status": "unknown", "reason": "execution_cost_route_mismatch"}
    snapshot = expected_context["snapshot_ms"]
    if type(snapshot) is not int or snapshot < 0 or type(evidence.get("snapshot_ms")) is not int or evidence["snapshot_ms"] != snapshot:
        return {"status": "unknown", "reason": "execution_cost_snapshot_mismatch"}

    for field in ("provider_id", "provider_version", "validation_id",
                  "validation_report_sha256", "quote_or_measurement_id"):
        if not isinstance(evidence.get(field), str) or not evidence[field].strip():
            return {"status": "unknown", "reason": "execution_cost_lineage_incomplete"}
    if len(evidence["validation_report_sha256"]) != 64 or any(
            c not in "0123456789abcdef" for c in evidence["validation_report_sha256"]):
        return {"status": "unknown", "reason": "execution_cost_validation_hash_invalid"}

    values = evidence.get("values")
    sources = evidence.get("sources")
    if not isinstance(values, dict) or not isinstance(sources, dict):
        return {"status": "unknown", "reason": "execution_cost_values_or_sources_missing"}
    if set(values) != set(EVIDENCE_FIELDS) or set(sources) != set(EVIDENCE_FIELDS):
        return {"status": "unknown", "reason": "execution_cost_field_coverage_incomplete"}

    for field in EVIDENCE_FIELDS:
        expected = utility_inputs.get(field)
        actual = values.get(field)
        if field in LAMPORT_FIELDS:
            if (type(actual) is not int or actual < 0 or actual > MAX_U64
                    or type(expected) is not int or expected != actual):
                return {"status": "unknown", "reason": f"execution_cost_{field}_mismatch_or_invalid"}
        elif not _same_numeric(actual, expected) or actual < 0:
            return {"status": "unknown", "reason": f"execution_cost_{field}_mismatch_or_invalid"}
        source = sources[field]
        if not isinstance(source, dict):
            return {"status": "unknown", "reason": "execution_cost_source_record_missing"}
        if (source.get("source_kind") not in ALLOWED_SOURCE_KINDS[field]
                or not isinstance(source.get("source_ref"), str) or not source["source_ref"]
                or source.get("value") != actual):
            return {"status": "unknown", "reason": "execution_cost_source_record_invalid"}
        observed = _aware(source.get("observed_at"))
        expires = _aware(source.get("expires_at"))
        evaluated = _aware(expected_context["evaluated_at"])
        if observed is None or expires is None or evaluated is None:
            return {"status": "unknown", "reason": "execution_cost_source_timestamps_invalid"}
        if observed > evaluated or expires <= evaluated or expires <= observed:
            return {"status": "unknown", "reason": "execution_cost_source_stale_or_future"}

    return {
        "status": "pass",
        "provider_id": evidence["provider_id"],
        "provider_version": evidence["provider_version"],
        "validation_id": evidence["validation_id"],
        "validation_report_sha256": evidence["validation_report_sha256"],
        "quote_or_measurement_id": evidence["quote_or_measurement_id"],
        "snapshot_ms": snapshot,
        "field_count": len(EVIDENCE_FIELDS),
        "interpretation": "Structurally bound source lineage only; provider approval and source truth remain separate requirements.",
    }
