#!/usr/bin/env python3
"""Conservative offline decoders for captured SPL/Token-2022 mint and Pump curves.

This module decodes state only. It never labels a token safe or profitable.
Unknown layouts/extensions remain explicitly unknown and raw bytes are retained.
"""
import base64
import hashlib
import json
import struct

TOKEN_LEGACY = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
CURVE_DISCRIMINATOR = bytes([23, 183, 248, 55, 96, 216, 172, 96])
MINT_BASE_LEN = 82
TOKEN_2022_MINT_ACCOUNT_TYPE = 1


def _coption_pubkey(data, offset):
    tag = struct.unpack_from("<I", data, offset)[0]
    key = data[offset + 4:offset + 36]
    if tag == 0:
        return {"state": "none", "pubkey_bytes_hex": None}
    if tag == 1:
        return {"state": "some", "pubkey_bytes_hex": key.hex()}
    return {"state": "unknown", "invalid_option_tag": tag, "pubkey_bytes_hex": key.hex()}


def _parse_tlv(data):
    if len(data) == MINT_BASE_LEN:
        return {"status": "decoded", "account_type": None, "extensions": []}
    if len(data) < 166:
        return {"status": "unknown", "reason": "token2022_extension_region_truncated", "extensions": []}
    if any(data[MINT_BASE_LEN:165]):
        return {"status": "unknown", "reason": "nonzero_mint_padding", "extensions": []}
    account_type = data[165]
    if account_type != TOKEN_2022_MINT_ACCOUNT_TYPE:
        return {"status": "unknown", "reason": "unexpected_token2022_account_type", "account_type": account_type, "extensions": []}
    cursor = 166
    extensions = []
    while cursor < len(data):
        remaining = data[cursor:]
        if not any(remaining):
            break
        if cursor + 4 > len(data):
            return {"status": "unknown", "reason": "truncated_extension_header", "account_type": account_type, "extensions": extensions}
        extension_type, length = struct.unpack_from("<HH", data, cursor)
        cursor += 4
        if extension_type == 0:
            return {"status": "unknown", "reason": "unexpected_uninitialized_extension", "account_type": account_type, "extensions": extensions}
        end = cursor + length
        if end > len(data):
            return {"status": "unknown", "reason": "extension_length_exceeds_account_data", "account_type": account_type, "extensions": extensions}
        extensions.append({
            "type_id": extension_type,
            "length": length,
            "raw_value_hex": data[cursor:end].hex(),
            "semantic_decode": "not_implemented",
        })
        cursor = end
    return {"status": "decoded", "account_type": account_type, "extensions": extensions}


def decode_mint_account(account):
    if not isinstance(account, dict):
        return {"status": "unknown", "reason": "account_missing"}
    owner = account.get("owner")
    encoded = (account.get("data") or [None, None])[0]
    if not isinstance(encoded, str):
        return {"status": "unknown", "reason": "account_data_missing", "owner_program": owner}
    try:
        data = base64.b64decode(encoded, validate=True)
    except Exception:
        return {"status": "unknown", "reason": "invalid_base64", "owner_program": owner}
    raw = {
        "data_length": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "data_base64": encoded,
    }
    if owner not in {TOKEN_LEGACY, TOKEN_2022}:
        return {"status": "unknown", "reason": "unsupported_token_program_owner", "owner_program": owner, "raw": raw}
    if len(data) < MINT_BASE_LEN:
        return {"status": "unknown", "reason": "mint_base_truncated", "owner_program": owner, "raw": raw}
    tlv = {"status": "decoded", "extensions": []}
    if owner == TOKEN_LEGACY:
        if len(data) != MINT_BASE_LEN:
            return {"status": "unknown", "reason": "unexpected_legacy_mint_data_length", "owner_program": owner, "raw": raw}
    else:
        tlv = _parse_tlv(data)
    result = {
        "status": "decoded" if tlv["status"] == "decoded" else "unknown",
        "owner_program": owner,
        "token_program": "spl-token" if owner == TOKEN_LEGACY else "token-2022",
        "mint_authority": _coption_pubkey(data, 0),
        "supply_raw": str(struct.unpack_from("<Q", data, 36)[0]),
        "decimals": data[44],
        "initialized": data[45] == 1,
        "freeze_authority": _coption_pubkey(data, 46),
        "extensions": tlv.get("extensions", []),
        "extension_parse_status": tlv["status"],
        "extension_parse_reason": tlv.get("reason"),
        "raw": raw,
    }
    if result["mint_authority"]["state"] == "unknown" or result["freeze_authority"]["state"] == "unknown":
        result["status"] = "unknown"
    return result


def decode_bonding_curve_account(account):
    if not isinstance(account, dict):
        return {"status": "unknown", "reason": "account_missing"}
    owner = account.get("owner")
    encoded = (account.get("data") or [None, None])[0]
    if owner != PUMP_PROGRAM:
        return {"status": "unknown", "reason": "unexpected_pump_program_owner", "owner_program": owner}
    if not isinstance(encoded, str):
        return {"status": "unknown", "reason": "account_data_missing", "owner_program": owner}
    try:
        data = base64.b64decode(encoded, validate=True)
    except Exception:
        return {"status": "unknown", "reason": "invalid_base64", "owner_program": owner}
    if len(data) < 49 or data[:8] != CURVE_DISCRIMINATOR:
        return {"status": "unknown", "reason": "unknown_or_truncated_curve_layout", "data_length": len(data)}
    complete_byte = data[48]
    if complete_byte not in (0, 1):
        return {"status": "unknown", "reason": "invalid_complete_boolean", "data_length": len(data)}
    result = {
        "status": "decoded",
        "owner_program": owner,
        "virtual_token_reserves": str(struct.unpack_from("<Q", data, 8)[0]),
        "virtual_sol_reserves": str(struct.unpack_from("<Q", data, 16)[0]),
        "real_token_reserves": str(struct.unpack_from("<Q", data, 24)[0]),
        "real_sol_reserves": str(struct.unpack_from("<Q", data, 32)[0]),
        "token_total_supply": str(struct.unpack_from("<Q", data, 40)[0]),
        "complete": bool(complete_byte),
        "data_length": len(data),
        "known_prefix_version": "pump-bonding-curve-prefix-v1",
        "trailing_bytes_length": max(0, len(data) - 49),
        "trailing_bytes_hex": data[49:].hex(),
        "trailing_fields_semantics": "not_decoded; pin IDL/program version before interpreting",
        "raw_data_sha256": hashlib.sha256(data).hexdigest(),
        "raw_data_base64": encoded,
    }
    return result


def decode_snapshot(snapshot):
    output = []
    for item in snapshot.get("accounts", []):
        account = item.get("account")
        roles = item.get("roles", [])
        for role in roles:
            if role.get("role") == "mint":
                decoded = decode_mint_account(account)
            elif role.get("role") == "bonding_curve":
                decoded = decode_bonding_curve_account(account)
            else:
                decoded = {"status": "unknown", "reason": "unsupported_role"}
            output.append({
                "address": item.get("address"),
                "mint": role.get("mint"),
                "role": role.get("role"),
                "context_slot": snapshot.get("context", {}).get("slot"),
                "captured_at": snapshot.get("captured_at"),
                "decoded": decoded,
            })
    return {
        "schema_version": "pumpfun-security-decoded-fixtures-v1",
        "capture_kind": snapshot.get("capture_kind"),
        "provider": snapshot.get("provider"),
        "method": snapshot.get("method"),
        "context": snapshot.get("context"),
        "items": output,
        "interpretation": (
            "Decoder output only. Authority values and extensions are not policy decisions. "
            "Metadata authority, LP disposition, migration linkage and sellability remain unverified."
        ),
    }
