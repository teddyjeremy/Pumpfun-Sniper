"""Fail-closed independent finalized-event manifest evidence contract."""
import hashlib
import json

POSITION_MANIFEST_SCHEMA = "pumpfun-position-manifest-v1"
APPROVED_POSITION_MANIFEST_PROVIDERS = {}
U64_MAX = (1 << 64) - 1


def _uint(value):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= U64_MAX


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def validate_position_manifest(evidence, expected, *, now_ms):
    """Validate a provider-approved, finalized complete event manifest.

    This is a structural and approval gate, not proof that a provider is honest.
    The production approval registry intentionally remains empty.
    """
    if not isinstance(evidence, dict) or not isinstance(expected, dict):
        return {"status": "abstain", "reason": "manifest_evidence_missing"}
    if evidence.get("schema_version") != POSITION_MANIFEST_SCHEMA:
        return {"status": "abstain", "reason": "manifest_schema_invalid"}
    if evidence.get("status") != "complete" or evidence.get("commitment") != "finalized":
        return {"status": "abstain", "reason": "manifest_not_finalized_complete"}
    for key in ("provider_id", "provider_version", "validation_id",
                "validation_report_sha256", "manifest_id", "position_id",
                "mint", "quote_mint"):
        if not _text(evidence.get(key)):
            return {"status": "abstain", "reason": "manifest_lineage_incomplete"}
    digest = evidence["validation_report_sha256"]
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        return {"status": "abstain", "reason": "manifest_report_hash_invalid"}
    for key in ("observed_at_ms", "expires_at_ms", "watermark_slot",
                "watermark_transaction_index", "watermark_instruction_index",
                "watermark_inner_instruction_index", "watermark_event_index"):
        if not _uint(evidence.get(key)):
            return {"status": "abstain", "reason": "manifest_coordinate_invalid"}
    if (not _uint(now_ms) or evidence["observed_at_ms"] > now_ms
            or evidence["expires_at_ms"] < now_ms
            or evidence["expires_at_ms"] < evidence["observed_at_ms"]):
        return {"status": "abstain", "reason": "manifest_stale_or_future"}
    for key in ("position_id", "mint", "quote_mint"):
        if evidence.get(key) != expected.get(key):
            return {"status": "abstain", "reason": "manifest_position_binding_mismatch"}
    route = evidence.get("route_program_ids")
    if (not isinstance(route, list) or not route
            or any(not _text(item) for item in route)
            or route != expected.get("route_program_ids")):
        return {"status": "abstain", "reason": "manifest_route_mismatch"}
    identities = evidence.get("event_identities")
    if not isinstance(identities, list) or not identities:
        return {"status": "abstain", "reason": "manifest_event_identities_missing"}
    normalized = []
    seen = set()
    for item in identities:
        if not isinstance(item, dict) or not all(_text(item.get(k)) for k in
                ("provider_id", "provider_version", "event_id")):
            return {"status": "abstain", "reason": "manifest_event_identity_invalid"}
        identity = (item["provider_id"], item["provider_version"], item["event_id"])
        if identity in seen:
            return {"status": "abstain", "reason": "manifest_duplicate_event_identity"}
        seen.add(identity)
        normalized.append(identity)
    approval = APPROVED_POSITION_MANIFEST_PROVIDERS.get(
        (evidence["provider_id"], evidence["provider_version"])
    )
    if not isinstance(approval, dict):
        return {"status": "abstain", "reason": "manifest_provider_not_approved"}
    for key in ("validation_id", "validation_report_sha256"):
        if evidence.get(key) != approval.get(key):
            return {"status": "abstain", "reason": "manifest_provider_validation_not_approved"}
    return {
        "status": "pass", "reason": "manifest_evidence_verified",
        "provider_id": evidence["provider_id"],
        "provider_version": evidence["provider_version"],
        "manifest_id": evidence["manifest_id"],
        "event_identities": normalized,
        "watermark": tuple(evidence[k] for k in (
            "watermark_slot", "watermark_transaction_index",
            "watermark_instruction_index", "watermark_inner_instruction_index",
            "watermark_event_index")),
    }
