"""Fail-closed evidence validation for offline position lifecycle events.

Provider approval is intentionally empty. Structural lineage alone is not
proof of a fill or close; the controller will not commit/release exposure until
a provider is explicitly reviewed and registered in code.
"""
import re

POSITION_EVENT_SCHEMA = "pumpfun-position-event-evidence-v1"
APPROVED_POSITION_EVENT_PROVIDERS = {}

# Balance reconciliation supports the canonical SPL Token and Token-2022
# programs. Provider approval remains a separate explicit gate.
SUPPORTED_TOKEN_PROGRAM_IDS = {
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
    "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
}
_BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _valid_pubkey(value):
    if not isinstance(value, str) or not value or len(value) > 44:
        return False
    number = 0
    for char in value:
        digit = _BASE58_ALPHABET.find(char)
        if digit < 0:
            return False
        number = number * 58 + digit
    decoded = (b"\\x00" * (len(value) - len(value.lstrip("1")))
               + (number.to_bytes((number.bit_length() + 7) // 8, "big")
                  if number else b""))
    return len(decoded) == 32


def _exact_uint(value, *, positive=False):
    return (isinstance(value, int) and not isinstance(value, bool)
            and value >= (1 if positive else 0))


def validate_position_event_evidence(evidence, expected, *, event_type, now_ms):
    if event_type not in {"fill_confirmed", "position_closed"}:
        return {"status": "abstain", "reason": "position_event_type_invalid"}
    if not isinstance(evidence, dict) or not isinstance(expected, dict):
        return {"status": "abstain", "reason": "position_event_evidence_missing"}
    if evidence.get("schema_version") != POSITION_EVENT_SCHEMA:
        return {"status": "abstain", "reason": "position_event_schema_invalid"}
    if evidence.get("event_type") != event_type or evidence.get("status") != "confirmed":
        return {"status": "abstain", "reason": "position_event_not_confirmed"}
    for key in ("provider_id", "provider_version", "validation_id",
                "validation_report_sha256", "event_id", "signature",
                "reservation_id", "mint", "quote_mint"):
        if not isinstance(evidence.get(key), str) or not evidence[key].strip():
            return {"status": "abstain", "reason": "position_event_lineage_incomplete"}
    digest = evidence["validation_report_sha256"]
    if re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        return {"status": "abstain", "reason": "position_event_report_hash_invalid"}
    if not _exact_uint(evidence.get("slot")) or not _exact_uint(evidence.get("stake_lamports"), positive=True):
        return {"status": "abstain", "reason": "position_event_numeric_binding_invalid"}
    if not _exact_uint(now_ms):
        return {"status": "abstain", "reason": "position_event_now_invalid"}
    observed_at_ms = evidence.get("observed_at_ms")
    expires_at_ms = evidence.get("expires_at_ms")
    if (not _exact_uint(observed_at_ms) or not _exact_uint(expires_at_ms)
            or observed_at_ms > now_ms or expires_at_ms < now_ms
            or expires_at_ms < observed_at_ms):
        return {"status": "abstain", "reason": "position_event_stale_or_future"}
    for key in ("reservation_id", "mint", "stake_lamports", "quote_mint"):
        if evidence.get(key) != expected.get(key):
            return {"status": "abstain", "reason": "position_event_candidate_binding_mismatch"}
    route = evidence.get("route_program_ids")
    if (not isinstance(route, list) or not route
            or any(not isinstance(x, str) or not x.strip() for x in route)
            or route != expected.get("route_program_ids")):
        return {"status": "abstain", "reason": "position_event_route_mismatch"}
    amount_key = "token_amount_raw" if event_type == "fill_confirmed" else "output_amount_raw"
    if not _exact_uint(evidence.get(amount_key), positive=True):
        return {"status": "abstain", "reason": "position_event_amount_invalid"}
    approval = APPROVED_POSITION_EVENT_PROVIDERS.get(
        (evidence["provider_id"], evidence["provider_version"])
    )
    if not isinstance(approval, dict):
        return {"status": "abstain", "reason": "position_event_provider_not_approved"}
    for key in ("validation_id", "validation_report_sha256"):
        if evidence.get(key) != approval.get(key):
            return {"status": "abstain", "reason": "position_event_provider_validation_not_approved"}
    return {"status": "pass", "reason": "position_event_evidence_verified",
            "provider_id": evidence["provider_id"],
            "provider_version": evidence["provider_version"],
            "event_id": evidence["event_id"], "signature": evidence["signature"],
            "slot": evidence["slot"], "amount_raw": evidence[amount_key]}


def validate_position_accounting_event(evidence, expected, *, now_ms):
    """Validate one normalized partial fill/close event before accounting.

    This contract is separate from the controller's legacy complete-fill /
    complete-close lifecycle. Provider approval remains empty by default.
    """
    if not isinstance(evidence, dict) or not isinstance(expected, dict):
        return {"status": "abstain", "reason": "accounting_event_evidence_missing"}
    if evidence.get("schema_version") != "pumpfun-position-accounting-event-v1":
        return {"status": "abstain", "reason": "accounting_event_schema_invalid"}
    if evidence.get("event_type") not in {"fill", "close"}:
        return {"status": "abstain", "reason": "accounting_event_type_invalid"}
    if evidence.get("status") != "confirmed":
        return {"status": "abstain", "reason": "accounting_event_not_confirmed"}
    if evidence.get("commitment") != "finalized":
        return {"status": "abstain", "reason": "accounting_event_not_finalized"}

    text_fields = (
        "provider_id", "provider_version", "validation_id",
        "validation_report_sha256", "event_id", "signature",
        "position_id", "mint", "quote_mint", "commitment",
        "token_owner", "token_program_id",
    )
    for key in text_fields:
        if not isinstance(evidence.get(key), str) or not evidence[key].strip():
            return {"status": "abstain", "reason": "accounting_event_lineage_incomplete"}
    if re.fullmatch(r"[0-9a-f]{64}", evidence["validation_report_sha256"]) is None:
        return {"status": "abstain", "reason": "accounting_event_report_hash_invalid"}

    uint_fields = (
        "slot", "transaction_index", "instruction_index",
        "inner_instruction_index", "event_index", "observed_at_ms",
        "expires_at_ms", "token_amount_raw", "quote_amount_raw",
    )
    for key in uint_fields:
        if (not _exact_uint(evidence.get(key))
                or evidence[key] > ((1 << 64) - 1)):
            return {"status": "abstain", "reason": "accounting_event_numeric_binding_invalid"}
    if evidence["token_amount_raw"] == 0 or evidence["quote_amount_raw"] == 0:
        return {"status": "abstain", "reason": "accounting_event_amount_invalid"}
    if not _exact_uint(now_ms):
        return {"status": "abstain", "reason": "accounting_event_now_invalid"}
    if (evidence["observed_at_ms"] > now_ms
            or evidence["expires_at_ms"] < now_ms
            or evidence["expires_at_ms"] < evidence["observed_at_ms"]):
        return {"status": "abstain", "reason": "accounting_event_stale_or_future"}

    for key in ("position_id", "mint", "quote_mint", "token_owner", "token_program_id"):
        if evidence.get(key) != expected.get(key):
            return {"status": "abstain", "reason": "accounting_event_position_binding_mismatch"}
    if not _valid_pubkey(evidence["token_owner"]):
        return {"status": "abstain", "reason": "accounting_event_token_owner_invalid"}
    if evidence["token_program_id"] not in SUPPORTED_TOKEN_PROGRAM_IDS:
        return {"status": "abstain", "reason": "accounting_event_token_program_unsupported"}
    route = evidence.get("route_program_ids")
    if (not isinstance(route, list) or not route
            or any(not isinstance(item, str) or not item.strip() for item in route)
            or route != expected.get("route_program_ids")):
        return {"status": "abstain", "reason": "accounting_event_route_mismatch"}

    approval = APPROVED_POSITION_EVENT_PROVIDERS.get(
        (evidence["provider_id"], evidence["provider_version"])
    )
    if not isinstance(approval, dict):
        return {"status": "abstain", "reason": "accounting_event_provider_not_approved"}
    for key in ("validation_id", "validation_report_sha256"):
        if evidence.get(key) != approval.get(key):
            return {"status": "abstain", "reason": "accounting_event_provider_validation_not_approved"}

    return {
        "status": "pass",
        "reason": "accounting_event_evidence_verified",
        "position_id": evidence["position_id"],
        "event_id": evidence["event_id"],
        "event_type": evidence["event_type"],
        "signature": evidence["signature"],
        "slot": evidence["slot"],
        "transaction_index": evidence["transaction_index"],
        "instruction_index": evidence["instruction_index"],
        "inner_instruction_index": evidence["inner_instruction_index"],
        "event_index": evidence["event_index"],
        "token_amount_raw": evidence["token_amount_raw"],
        "quote_amount_raw": evidence["quote_amount_raw"],
        "provider_id": evidence["provider_id"],
        "provider_version": evidence["provider_version"],
    }
