"""Fail-closed finalized token-account balance proof evidence contract.

This validates the shape and lineage of a provider-reviewed account enumeration.
It does not query Solana, establish provider honesty, or approve any provider.
"""
import hashlib
import json
import re

BALANCE_PROOF_SCHEMA = "pumpfun-finalized-token-balance-proof-v1"
APPROVED_BALANCE_PROOF_PROVIDERS = {}
U64_MAX = (1 << 64) - 1

_SUPPORTED_TOKEN_PROGRAM_IDS = {
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
    "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
}
_BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _uint(value):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= U64_MAX


def _text(value, maximum=256):
    return isinstance(value, str) and 0 < len(value) <= maximum and value.strip() == value


def _pubkey(value):
    if not isinstance(value, str) or not value or len(value) > 44:
        return False
    number = 0
    for char in value:
        digit = _BASE58.find(char)
        if digit < 0:
            return False
        number = number * 58 + digit
    decoded = (b"\x00" * (len(value) - len(value.lstrip("1")))
               + (number.to_bytes((number.bit_length() + 7) // 8, "big")
                  if number else b""))
    return len(decoded) == 32


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def validate_balance_proof(evidence, expected, *, now_ms):
    """Validate complete finalized aggregate token-account balance evidence.

    Required evidence enumerates every account for the persisted owner/mint/
    token-program tuple. Every account is independently bound to that tuple.
    Token-2022 extension review must be explicitly complete and report no
    unsupported extensions. Provider approval remains empty by default.
    """
    if not isinstance(evidence, dict) or not isinstance(expected, dict):
        return {"status": "abstain", "reason": "balance_proof_missing"}
    if evidence.get("schema_version") != BALANCE_PROOF_SCHEMA:
        return {"status": "abstain", "reason": "balance_proof_schema_invalid"}
    if evidence.get("status") != "complete" or evidence.get("commitment") != "finalized":
        return {"status": "abstain", "reason": "balance_proof_not_finalized_complete"}

    text_fields = (
        "provider_id", "provider_version", "validation_id",
        "validation_report_sha256", "proof_id", "manifest_id", "position_id", "mint",
        "token_owner", "token_program_id",
    )
    if any(not _text(evidence.get(key)) for key in text_fields):
        return {"status": "abstain", "reason": "balance_proof_lineage_incomplete"}
    if re.fullmatch(r"[0-9a-f]{64}", evidence["validation_report_sha256"]) is None:
        return {"status": "abstain", "reason": "balance_proof_report_hash_invalid"}
    if (not _pubkey(evidence["mint"]) or not _pubkey(evidence["token_owner"])
            or evidence["token_program_id"] not in _SUPPORTED_TOKEN_PROGRAM_IDS):
        return {"status": "abstain", "reason": "balance_proof_position_context_invalid"}
    if not _uint(now_ms):
        return {"status": "abstain", "reason": "balance_proof_now_invalid"}

    for key in ("observed_at_ms", "expires_at_ms", "observation_slot",
                "account_count", "aggregate_amount_raw"):
        if not _uint(evidence.get(key)):
            return {"status": "abstain", "reason": "balance_proof_numeric_field_invalid"}
    if (evidence["observed_at_ms"] > now_ms
            or evidence["expires_at_ms"] < now_ms
            or evidence["expires_at_ms"] < evidence["observed_at_ms"]):
        return {"status": "abstain", "reason": "balance_proof_stale_or_future"}
    for key in ("manifest_id", "position_id", "mint", "token_owner", "token_program_id"):
        if evidence.get(key) != expected.get(key):
            return {"status": "abstain", "reason": "balance_proof_position_binding_mismatch"}

    if (evidence.get("enumeration_complete") is not True
            or evidence.get("all_pages_complete") is not True
            or evidence.get("next_cursor") is not None):
        return {"status": "abstain", "reason": "balance_proof_account_coverage_incomplete"}
    if (evidence.get("extensions_review_status") != "complete"
            or evidence.get("unsupported_extensions") != []):
        return {"status": "abstain", "reason": "balance_proof_token_extensions_unresolved"}

    accounts = evidence.get("accounts")
    if not isinstance(accounts, list) or len(accounts) != evidence["account_count"]:
        return {"status": "abstain", "reason": "balance_proof_account_count_mismatch"}
    seen = set()
    total = 0
    normalized_accounts = []
    for account in accounts:
        if not isinstance(account, dict):
            return {"status": "abstain", "reason": "balance_proof_account_invalid"}
        address = account.get("token_account")
        if not _pubkey(address) or address in seen:
            return {"status": "abstain", "reason": "balance_proof_account_identity_invalid"}
        seen.add(address)
        if (account.get("mint") != evidence["mint"]
                or account.get("owner") != evidence["token_owner"]
                or account.get("token_program_id") != evidence["token_program_id"]):
            return {"status": "abstain", "reason": "balance_proof_account_binding_mismatch"}
        if account.get("state") not in ("initialized", "frozen"):
            return {"status": "abstain", "reason": "balance_proof_account_state_unresolved"}
        amount = account.get("amount_raw")
        if not _uint(amount):
            return {"status": "abstain", "reason": "balance_proof_account_amount_invalid"}
        extension_ids = account.get("extension_ids")
        if (not isinstance(extension_ids, list)
                or any(not _text(item, 128) for item in extension_ids)
                or len(set(extension_ids)) != len(extension_ids)):
            return {"status": "abstain", "reason": "balance_proof_account_extensions_invalid"}
        total += amount
        if total > U64_MAX:
            return {"status": "abstain", "reason": "balance_proof_aggregate_overflow"}
        normalized_accounts.append({
            "token_account": address, "mint": account["mint"],
            "owner": account["owner"], "token_program_id": account["token_program_id"],
            "state": account["state"], "amount_raw": amount,
            "extension_ids": sorted(extension_ids),
        })

    if total != evidence["aggregate_amount_raw"]:
        return {"status": "abstain", "reason": "balance_proof_aggregate_mismatch"}
    normalized_accounts.sort(key=lambda item: item["token_account"])
    accounts_sha256 = hashlib.sha256(
        canonical_json(normalized_accounts).encode("utf-8")
    ).hexdigest()
    if evidence.get("account_set_sha256") != accounts_sha256:
        return {"status": "abstain", "reason": "balance_proof_account_set_hash_mismatch"}

    approval = APPROVED_BALANCE_PROOF_PROVIDERS.get(
        (evidence["provider_id"], evidence["provider_version"])
    )
    if not isinstance(approval, dict):
        return {"status": "abstain", "reason": "balance_proof_provider_not_approved"}
    for key in ("validation_id", "validation_report_sha256"):
        if evidence.get(key) != approval.get(key):
            return {"status": "abstain", "reason": "balance_proof_provider_validation_not_approved"}

    return {
        "status": "pass", "reason": "balance_proof_evidence_verified",
        "provider_id": evidence["provider_id"],
        "provider_version": evidence["provider_version"],
        "proof_id": evidence["proof_id"],
        "manifest_id": evidence["manifest_id"],
        "position_id": evidence["position_id"],
        "mint": evidence["mint"],
        "token_owner": evidence["token_owner"],
        "token_program_id": evidence["token_program_id"],
        "observation_slot": evidence["observation_slot"],
        "aggregate_amount_raw": total,
        "account_count": len(normalized_accounts),
        "account_set_sha256": accounts_sha256,
    }
