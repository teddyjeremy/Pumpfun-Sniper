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
PUMPSWAP_PROGRAM = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
WSOL_MINT = "So11111111111111111111111111111111111111112"
PUMPSWAP_POOL_DISCRIMINATOR = bytes.fromhex("f19a6d0411b16dbc")
CURVE_DISCRIMINATOR = bytes([23, 183, 248, 55, 96, 216, 172, 96])
# Pinned to pump-fun/pump-public-docs commit e244b35ba70864c029411e81ed1bbd4dee4d2926.
# These are Git blob object SHAs for the exact IDL files used to interpret appended fields.
PUMP_IDL_BLOB_SHA = "62c20458667fe0f1e86bebb683ecb39984dd60b0"
PUMPSWAP_IDL_BLOB_SHA = "d907b16a91f035aeb3c3182bfa0972a91bf23a86"
PUMP_BONDING_CURVE_IDL_LEN = 206
PUMPSWAP_POOL_IDL_LEN = 287
MINT_BASE_LEN = 82
TOKEN_2022_MINT_ACCOUNT_TYPE = 1
BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _b58encode(data):
    number = int.from_bytes(data, "big")
    encoded = ""
    while number:
        number, remainder = divmod(number, 58)
        encoded = BASE58_ALPHABET[remainder] + encoded
    leading_zeroes = len(data) - len(data.lstrip(bytes([0])))
    return "1" * leading_zeroes + (encoded or ("" if leading_zeroes else "1"))


def _optional_nonzero_pubkey(raw):
    if len(raw) != 32:
        raise ValueError("pubkey must contain exactly 32 bytes")
    return None if raw == bytes(32) else _b58encode(raw)


def _coption_pubkey(data, offset):
    tag = struct.unpack_from("<I", data, offset)[0]
    key = data[offset + 4:offset + 36]
    if tag == 0:
        return {"state": "none", "pubkey": None}
    if tag == 1:
        return {"state": "some", "pubkey": _b58encode(key), "pubkey_bytes_hex": key.hex()}
    return {"state": "unknown", "invalid_option_tag": tag, "pubkey_bytes_hex": key.hex()}


def _read_borsh_string(data, cursor):
    if cursor + 4 > len(data):
        raise ValueError("truncated_borsh_string_length")
    length = struct.unpack_from("<I", data, cursor)[0]
    cursor += 4
    if length > len(data) - cursor:
        raise ValueError("borsh_string_length_exceeds_extension")
    value = data[cursor:cursor + length].decode("utf-8", errors="strict")
    return value, cursor + length


def _decode_metadata_pointer(raw):
    if len(raw) != 64:
        raise ValueError("metadata_pointer_extension_must_be_64_bytes")
    return {
        "authority": _optional_nonzero_pubkey(raw[:32]),
        "metadata_address": _optional_nonzero_pubkey(raw[32:]),
    }


def _decode_token_metadata(raw):
    if len(raw) < 68:
        raise ValueError("token_metadata_extension_too_short")
    update_authority = _optional_nonzero_pubkey(raw[:32])
    mint = _b58encode(raw[32:64])
    cursor = 64
    name, cursor = _read_borsh_string(raw, cursor)
    symbol, cursor = _read_borsh_string(raw, cursor)
    uri, cursor = _read_borsh_string(raw, cursor)
    if cursor + 4 > len(raw):
        raise ValueError("truncated_additional_metadata_count")
    count = struct.unpack_from("<I", raw, cursor)[0]
    cursor += 4
    if count > 10000:
        raise ValueError("additional_metadata_count_exceeds_safety_limit")
    additional = []
    for _ in range(count):
        key, cursor = _read_borsh_string(raw, cursor)
        value, cursor = _read_borsh_string(raw, cursor)
        additional.append({"key": key, "value": value})
    if cursor != len(raw):
        raise ValueError("unexpected_trailing_token_metadata_bytes")
    return {
        "update_authority": update_authority,
        "mint": mint,
        "name": name,
        "symbol": symbol,
        "uri": uri,
        "additional_metadata": additional,
    }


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
        raw_value = data[cursor:end]
        entry = {
            "type_id": extension_type,
            "length": length,
            "raw_value_hex": raw_value.hex(),
            "semantic_decode": "not_implemented",
        }
        try:
            if extension_type == 18:
                entry["name"] = "metadata_pointer"
                entry["decoded"] = _decode_metadata_pointer(raw_value)
                entry["semantic_decode"] = "decoded"
            elif extension_type == 19:
                entry["name"] = "token_metadata"
                entry["decoded"] = _decode_token_metadata(raw_value)
                entry["semantic_decode"] = "decoded"
        except (ValueError, UnicodeDecodeError, struct.error) as exc:
            entry["semantic_decode"] = "unknown"
            entry["decode_error"] = str(exc)
        extensions.append(entry)
        cursor = end
    return {"status": "decoded", "account_type": account_type, "extensions": extensions}


def decode_mint_account(account, mint_address=None):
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
    token_metadata = next((e.get("decoded") for e in result["extensions"] if e.get("type_id") == 19 and e.get("semantic_decode") == "decoded"), None)
    pointer = next((e.get("decoded") for e in result["extensions"] if e.get("type_id") == 18 and e.get("semantic_decode") == "decoded"), None)
    result["metadata_pointer"] = pointer
    result["metadata_update_authority"] = token_metadata.get("update_authority") if token_metadata else None
    result["metadata_mint_matches_account"] = (
        token_metadata.get("mint") == mint_address if token_metadata and mint_address else None
    )
    if any(e.get("semantic_decode") != "decoded" for e in result["extensions"]):
        result["status"] = "unknown"
        result["reason"] = "one_or_more_extension_types_or_payloads_are_not_fully_decoded"
    if token_metadata and mint_address and token_metadata.get("mint") != mint_address:
        result["status"] = "unknown"
        result["reason"] = "token_metadata_mint_does_not_match_containing_mint"
    if result["mint_authority"]["state"] == "unknown" or result["freeze_authority"]["state"] == "unknown":
        result["status"] = "unknown"
    return result


def derive_pump_bonding_curve_pda(mint_address):
    """Derive the canonical Pump bonding-curve PDA for a mint."""
    mint_bytes = _b58decode(mint_address)
    program_bytes = _b58decode(PUMP_PROGRAM)
    seeds = [b"bonding-curve", mint_bytes]
    for bump in range(255, -1, -1):
        try:
            address = _create_program_address(seeds + [bytes([bump])], program_bytes)
            return {"address": _b58encode(address), "bump": bump}
        except ValueError as exc:
            if str(exc) != "derived_address_is_on_curve":
                raise
    raise ValueError("no_valid_pump_bonding_curve_pda_bump")


def derive_pumpswap_migration_pool_pda(mint_address):
    """Derive the canonical PumpSwap pool and authority PDAs used by Pump migrate.

    Pinned Pump IDL seeds:
      pool authority: ["pool-authority", mint]
      pool: ["pool", u16(0), pool_authority, mint, WSOL]
    The pool-authority PDA is owned by Pump; the pool PDA is owned by PumpSwap.
    """
    mint_bytes = _b58decode(mint_address)
    authority_program_bytes = _b58decode(PUMP_PROGRAM)
    pool_program_bytes = _b58decode(PUMPSWAP_PROGRAM)
    authority_seeds = [b"pool-authority", mint_bytes]
    authority = None
    for bump in range(255, -1, -1):
        try:
            address = _create_program_address(authority_seeds + [bytes([bump])], authority_program_bytes)
            authority = {"address": _b58encode(address), "bump": bump}
            break
        except ValueError as exc:
            if str(exc) != "derived_address_is_on_curve":
                raise
    if authority is None:
        raise ValueError("no_valid_pumpswap_pool_authority_pda_bump")

    pool_seeds = [
        b"pool",
        (0).to_bytes(2, "little"),
        _b58decode(authority["address"]),
        mint_bytes,
        _b58decode(WSOL_MINT),
    ]
    for bump in range(255, -1, -1):
        try:
            address = _create_program_address(pool_seeds + [bytes([bump])], pool_program_bytes)
            return {
                "pool_address": _b58encode(address),
                "pool_bump": bump,
                "pool_authority": authority["address"],
                "pool_authority_bump": authority["bump"],
                "pool_index": 0,
                "base_mint": mint_address,
                "quote_mint": WSOL_MINT,
            }
        except ValueError as exc:
            if str(exc) != "derived_address_is_on_curve":
                raise
    raise ValueError("no_valid_pumpswap_migration_pool_pda_bump")


def decode_bonding_curve_account(account, mint_address=None, curve_address=None):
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
    if data[48] not in (0, 1):
        return {"status": "unknown", "reason": "invalid_complete_boolean", "data_length": len(data)}
    result = {
        "status": "decoded",
        "owner_program": owner,
        "virtual_token_reserves": str(struct.unpack_from("<Q", data, 8)[0]),
        "virtual_sol_reserves": str(struct.unpack_from("<Q", data, 16)[0]),
        "real_token_reserves": str(struct.unpack_from("<Q", data, 24)[0]),
        "real_sol_reserves": str(struct.unpack_from("<Q", data, 32)[0]),
        "token_total_supply": str(struct.unpack_from("<Q", data, 40)[0]),
        "complete": bool(data[48]),
        "data_length": len(data),
        "pump_public_docs_commit": "e244b35ba70864c029411e81ed1bbd4dee4d2926",
        "pump_idl_blob_sha": PUMP_IDL_BLOB_SHA,
        "idl_expected_account_length": PUMP_BONDING_CURVE_IDL_LEN,
        "raw_data_sha256": hashlib.sha256(data).hexdigest(),
        "raw_data_base64": encoded,
    }
    if isinstance(mint_address, str) and isinstance(curve_address, str):
        try:
            expected_curve = derive_pump_bonding_curve_pda(mint_address)
            result["expected_curve_address"] = expected_curve["address"]
            result["curve_pda_bump"] = expected_curve["bump"]
            result["curve_pda_matches"] = curve_address == expected_curve["address"]
        except ValueError:
            result["expected_curve_address"] = None
            result["curve_pda_bump"] = None
            result["curve_pda_matches"] = None
    else:
        result["expected_curve_address"] = None
        result["curve_pda_bump"] = None
        result["curve_pda_matches"] = None
    if len(data) >= 81:
        result["creator_pubkey"] = _b58encode(data[49:81])
    else:
        result["creator_pubkey"] = None
    for offset, field in ((81, "is_mayhem_mode"), (82, "is_cashback_coin"), (123, "can_edit_creator_fee"), (124, "is_holder_reward")):
        if len(data) > offset:
            if data[offset] not in (0, 1):
                return {"status": "unknown", "reason": f"invalid_{field}_boolean", "data_length": len(data)}
            result[field] = bool(data[offset])
        else:
            result[field] = None
    result["quote_mint"] = _b58encode(data[83:115]) if len(data) >= 115 else None
    result["creator_fee_bps_raw"] = str(struct.unpack_from("<Q", data, 115)[0]) if len(data) >= 123 else None

    # Appended fields decoded against the pinned Pump public IDL.
    result["creator_fee_raw"] = str(struct.unpack_from("<Q", data, 125)[0]) if len(data) >= 133 else None
    result["protocol_fees_raw"] = str(struct.unpack_from("<Q", data, 133)[0]) if len(data) >= 141 else None
    result["depth"] = data[141] if len(data) >= 142 else None
    result["initial_virtual_quote_reserves_raw"] = str(struct.unpack_from("<Q", data, 142)[0]) if len(data) >= 150 else None
    result["post_complete_base_out_raw"] = str(struct.unpack_from("<Q", data, 150)[0]) if len(data) >= 158 else None
    result["post_complete_quote_in_raw"] = str(struct.unpack_from("<Q", data, 158)[0]) if len(data) >= 166 else None
    result["created_at_slot"] = str(struct.unpack_from("<Q", data, 166)[0]) if len(data) >= 174 else None
    result["tax_exempt_creator"] = _b58encode(data[174:206]) if len(data) >= 206 else None
    result["idl_fields_complete"] = len(data) >= PUMP_BONDING_CURVE_IDL_LEN
    if len(data) < PUMP_BONDING_CURVE_IDL_LEN:
        result["status"] = "partial"
        result["reason"] = "account_shorter_than_pinned_current_idl"
    result["uninterpreted_trailing_bytes_after_idl_hex"] = data[PUMP_BONDING_CURVE_IDL_LEN:].hex() if len(data) > PUMP_BONDING_CURVE_IDL_LEN else ""
    return result


def decode_pumpswap_pool_account(account):
    if not isinstance(account, dict):
        return {"status": "unknown", "reason": "account_missing"}
    owner = account.get("owner")
    encoded = (account.get("data") or [None, None])[0]
    if owner != PUMPSWAP_PROGRAM:
        return {"status": "unknown", "reason": "unexpected_pumpswap_program_owner", "owner_program": owner}
    if not isinstance(encoded, str):
        return {"status": "unknown", "reason": "account_data_missing", "owner_program": owner}
    try:
        data = base64.b64decode(encoded, validate=True)
    except Exception:
        return {"status": "unknown", "reason": "invalid_base64", "owner_program": owner}
    if len(data) < 245 or data[:8] != PUMPSWAP_POOL_DISCRIMINATOR:
        return {"status": "unknown", "reason": "unknown_or_truncated_pumpswap_pool_layout", "data_length": len(data)}
    if data[243] not in (0, 1) or data[244] not in (0, 1):
        return {"status": "unknown", "reason": "invalid_pool_boolean", "data_length": len(data)}
    result = {
        "status": "decoded",
        "owner_program": owner,
        "pool_bump": data[8],
        "index": struct.unpack_from("<H", data, 9)[0],
        "creator": _b58encode(data[11:43]),
        "base_mint": _b58encode(data[43:75]),
        "quote_mint": _b58encode(data[75:107]),
        "lp_mint": _b58encode(data[107:139]),
        "pool_base_token_account": _b58encode(data[139:171]),
        "pool_quote_token_account": _b58encode(data[171:203]),
        "lp_supply_recorded_raw": str(struct.unpack_from("<Q", data, 203)[0]),
        "coin_creator": _b58encode(data[211:243]),
        "is_mayhem_mode": bool(data[243]),
        "is_cashback_coin": bool(data[244]),
        "data_length": len(data),
        "pump_public_docs_commit": "e244b35ba70864c029411e81ed1bbd4dee4d2926",
        "pumpswap_idl_blob_sha": PUMPSWAP_IDL_BLOB_SHA,
        "idl_expected_account_length": PUMPSWAP_POOL_IDL_LEN,
        "raw_data_sha256": hashlib.sha256(data).hexdigest(),
        "raw_data_base64": encoded,
    }
    result["virtual_quote_reserves_raw"] = str(int.from_bytes(data[245:261], "little", signed=True)) if len(data) >= 261 else None
    result["creator_fee_bps_raw"] = str(struct.unpack_from("<Q", data, 261)[0]) if len(data) >= 269 else None
    if len(data) >= 270:
        if data[269] not in (0, 1):
            return {"status": "unknown", "reason": "invalid_can_edit_creator_fee_boolean", "data_length": len(data)}
        result["can_edit_creator_fee"] = bool(data[269])
    else:
        result["can_edit_creator_fee"] = None
    if len(data) >= 271:
        if data[270] not in (0, 1):
            return {"status": "unknown", "reason": "invalid_holder_reward_boolean", "data_length": len(data)}
        result["is_holder_reward"] = bool(data[270])
    else:
        result["is_holder_reward"] = None
    result["protocol_fees_raw"] = str(struct.unpack_from("<Q", data, 271)[0]) if len(data) >= 279 else None
    result["creator_fees_raw"] = str(struct.unpack_from("<Q", data, 279)[0]) if len(data) >= 287 else None
    result["idl_fields_complete"] = len(data) >= PUMPSWAP_POOL_IDL_LEN
    if len(data) < PUMPSWAP_POOL_IDL_LEN:
        result["status"] = "partial"
        result["reason"] = "account_shorter_than_pinned_current_idl"
    result["uninterpreted_trailing_bytes_hex"] = data[PUMPSWAP_POOL_IDL_LEN:].hex() if len(data) > PUMPSWAP_POOL_IDL_LEN else ""
    result["trailing_bytes_all_zero"] = not any(data[PUMPSWAP_POOL_IDL_LEN:])
    result["lp_supply_semantics"] = "recorded pool supply; compare with current LP mint supply and token-account balances"
    return result




def decode_token_account(account):
    if not isinstance(account, dict):
        return {"status": "unknown", "reason": "account_missing"}
    owner = account.get("owner")
    encoded = (account.get("data") or [None, None])[0]
    if owner not in {TOKEN_LEGACY, TOKEN_2022}:
        return {"status": "unknown", "reason": "unsupported_token_program_owner", "owner_program": owner}
    if not isinstance(encoded, str):
        return {"status": "unknown", "reason": "account_data_missing", "owner_program": owner}
    try:
        data = base64.b64decode(encoded, validate=True)
    except Exception:
        return {"status": "unknown", "reason": "invalid_base64", "owner_program": owner}
    if len(data) < 165:
        return {"status": "unknown", "reason": "token_account_base_truncated", "data_length": len(data)}
    state = data[108]
    if state not in (0, 1, 2):
        return {"status": "unknown", "reason": "invalid_token_account_state", "state": state}
    delegate = _coption_pubkey(data, 72)
    close_authority = _coption_pubkey(data, 129)
    native_tag = struct.unpack_from("<I", data, 109)[0]
    if native_tag not in (0, 1):
        return {"status": "unknown", "reason": "invalid_is_native_option_tag"}
    result = {
        "status": "decoded_base_only",
        "owner_program": owner,
        "token_program": "spl-token" if owner == TOKEN_LEGACY else "token-2022",
        "mint": _b58encode(data[0:32]),
        "token_owner": _b58encode(data[32:64]),
        "amount_raw": str(struct.unpack_from("<Q", data, 64)[0]),
        "delegate": delegate,
        "state": {0: "uninitialized", 1: "initialized", 2: "frozen"}[state],
        "is_native": native_tag == 1,
        "native_reserve_raw": str(struct.unpack_from("<Q", data, 113)[0]) if native_tag == 1 else None,
        "delegated_amount_raw": str(struct.unpack_from("<Q", data, 121)[0]),
        "close_authority": close_authority,
        "data_length": len(data),
        "account_space": account.get("space"),
        "raw_data_sha256": hashlib.sha256(data).hexdigest(),
        "raw_data_base64": encoded,
    }
    if owner == TOKEN_2022:
        if len(data) == 165 and isinstance(account.get("space"), int) and account["space"] > 165:
            result["status"] = "partial"
            result["reason"] = "token2022_token_account_extension_bytes_omitted"
            return result
        if len(data) > 165:
            if data[165] != 2:
                result["status"] = "unknown"
                result["reason"] = "unexpected_token2022_token_account_type"
                result["token2022_account_type"] = data[165]
                return result
            cursor = 166
            extensions = []
            while cursor < len(data):
                if not any(data[cursor:]):
                    break
                if cursor + 4 > len(data):
                    result["status"] = "unknown"
                    result["reason"] = "truncated_token2022_account_extension_header"
                    return result
                extension_type, length = struct.unpack_from("<HH", data, cursor)
                cursor += 4
                end = cursor + length
                if end > len(data):
                    result["status"] = "unknown"
                    result["reason"] = "token2022_account_extension_length_exceeds_data"
                    return result
                extension = {
                    "type_id": extension_type,
                    "length": length,
                    "raw_value_hex": data[cursor:end].hex(),
                    "semantic_decode": "not_implemented",
                }
                if extension_type == 7 and length == 0:
                    extension["name"] = "immutable_owner"
                    extension["semantic_decode"] = "decoded"
                extensions.append(extension)
                cursor = end
            result["token2022_account_type"] = data[165]
            result["token2022_extensions"] = extensions
            if any(e["semantic_decode"] != "decoded" for e in extensions):
                result["status"] = "partial"
                result["reason"] = "one_or_more_token2022_account_extensions_not_semantically_decoded"
            else:
                result["status"] = "decoded"
        if isinstance(account.get("space"), int) and account["space"] > len(data):
            result["status"] = "partial"
            result["reason"] = "token2022_account_data_slice_incomplete"
    return result


def decode_authority_account(account):
    if not isinstance(account, dict):
        return {"status": "unknown", "reason": "authority_account_missing"}
    raw_data = account.get("data")
    encoded = raw_data[0] if isinstance(raw_data, list) and raw_data else None
    try:
        data = base64.b64decode(encoded, validate=True) if isinstance(encoded, str) else b""
    except Exception:
        return {"status": "unknown", "reason": "authority_account_invalid_base64"}
    return {
        "status": "account_metadata_only",
        "owner_program": account.get("owner"),
        "lamports": account.get("lamports"),
        "executable": account.get("executable"),
        "space": account.get("space", len(data)),
        "data_length": len(data),
        "raw_data_sha256": hashlib.sha256(data).hexdigest(),
        "raw_data_base64": encoded,
        "interpretation": "System-owned, non-executable account metadata cannot distinguish an ordinary wallet from a PDA by itself.",
    }



METAPLEX_TOKEN_METADATA_PROGRAM = "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s"
PDA_MARKER = b"ProgramDerivedAddress"
ED25519_FIELD = 2**255 - 19
ED25519_D = (-121665 * pow(121666, ED25519_FIELD - 2, ED25519_FIELD)) % ED25519_FIELD
ED25519_SQRT_M1 = pow(2, (ED25519_FIELD - 1) // 4, ED25519_FIELD)


def _b58decode(value):
    if not isinstance(value, str) or not value:
        raise ValueError("base58_value_missing")
    number = 0
    for char in value:
        if char not in BASE58_ALPHABET:
            raise ValueError("invalid_base58_character")
        number = number * 58 + BASE58_ALPHABET.index(char)
    encoded = number.to_bytes((number.bit_length() + 7) // 8, "big") if number else b""
    leading_zeroes = len(value) - len(value.lstrip("1"))
    result = bytes(leading_zeroes) + encoded
    if len(result) != 32:
        raise ValueError("public_key_must_decode_to_32_bytes")
    return result


def _is_ed25519_curve_point(compressed):
    """Match Solana's compressed Edwards-Y decompression validity check."""
    if len(compressed) != 32:
        return False
    encoded = int.from_bytes(compressed, "little")
    sign = encoded >> 255
    y = encoded & ((1 << 255) - 1)
    if y >= ED25519_FIELD:
        return False
    y2 = y * y % ED25519_FIELD
    numerator = (y2 - 1) % ED25519_FIELD
    denominator = (ED25519_D * y2 + 1) % ED25519_FIELD
    if denominator == 0:
        return False
    x2 = numerator * pow(denominator, ED25519_FIELD - 2, ED25519_FIELD) % ED25519_FIELD
    x = pow(x2, (ED25519_FIELD + 3) // 8, ED25519_FIELD)
    if (x * x - x2) % ED25519_FIELD:
        x = x * ED25519_SQRT_M1 % ED25519_FIELD
    if (x * x - x2) % ED25519_FIELD:
        return False
    if x == 0 and sign:
        return False
    return True


def _create_program_address(seeds, program_id_bytes):
    if len(seeds) > 16 or any(len(seed) > 32 for seed in seeds):
        raise ValueError("pda_seed_limits_exceeded")
    digest = hashlib.sha256(b"".join(seeds) + program_id_bytes + PDA_MARKER).digest()
    if _is_ed25519_curve_point(digest):
        raise ValueError("derived_address_is_on_curve")
    return digest


def derive_metaplex_metadata_pda(mint_address):
    """Derive the canonical Metaplex metadata PDA and bump without external libraries."""
    mint_bytes = _b58decode(mint_address)
    program_bytes = _b58decode(METAPLEX_TOKEN_METADATA_PROGRAM)
    seeds = [b"metadata", program_bytes, mint_bytes]
    for bump in range(255, -1, -1):
        try:
            address = _create_program_address(seeds + [bytes([bump])], program_bytes)
            return {"address": _b58encode(address), "bump": bump}
        except ValueError as exc:
            if str(exc) != "derived_address_is_on_curve":
                raise
    raise ValueError("no_valid_metaplex_metadata_pda_bump")


def _read_metadata_borsh_string(data, cursor):
    if cursor + 4 > len(data):
        raise ValueError("metadata_string_length_truncated")
    length = struct.unpack_from("<I", data, cursor)[0]
    cursor += 4
    if length > len(data) - cursor:
        raise ValueError("metadata_string_exceeds_account_data")
    value = data[cursor:cursor + length].decode("utf-8", errors="strict")
    return value, cursor + length


def decode_metaplex_metadata_account(account, mint_address, metadata_address):
    """Decode the stable MetadataV1 prefix and verify owner, mint and canonical PDA."""
    if not isinstance(account, dict):
        return {"status": "unknown", "reason": "metaplex_metadata_account_missing"}
    owner = account.get("owner")
    if owner != METAPLEX_TOKEN_METADATA_PROGRAM:
        return {"status": "unknown", "reason": "unexpected_metaplex_metadata_program_owner",
                "owner_program": owner}
    if not isinstance(mint_address, str) or not isinstance(metadata_address, str):
        return {"status": "unknown", "reason": "mint_or_metadata_address_missing"}
    try:
        expected = derive_metaplex_metadata_pda(mint_address)
        if metadata_address != expected["address"]:
            return {"status": "unknown", "reason": "metaplex_metadata_pda_mismatch",
                    "expected_metadata_address": expected["address"],
                    "observed_metadata_address": metadata_address,
                    "metadata_pda_matches": False}
        encoded = (account.get("data") or [None, None])[0]
        if not isinstance(encoded, str):
            raise ValueError("metaplex_metadata_data_missing")
        data = base64.b64decode(encoded, validate=True)
        if len(data) < 1 + 32 + 32 or data[0] != 4:
            raise ValueError("unsupported_or_truncated_metadata_v1_account")
        update_authority = _b58encode(data[1:33])
        mint = _b58encode(data[33:65])
        if mint != mint_address:
            return {"status": "unknown", "reason": "metaplex_metadata_mint_mismatch",
                    "owner_program": owner, "mint": mint, "expected_mint": mint_address,
                    "metadata_pda_matches": True}
        cursor = 65
        name, cursor = _read_metadata_borsh_string(data, cursor)
        symbol, cursor = _read_metadata_borsh_string(data, cursor)
        uri, cursor = _read_metadata_borsh_string(data, cursor)
        if cursor + 3 > len(data):
            raise ValueError("metadata_seller_fee_or_creator_option_truncated")
        seller_fee_basis_points = struct.unpack_from("<H", data, cursor)[0]
        cursor += 2
        creators_tag = data[cursor]
        cursor += 1
        if creators_tag == 1:
            if cursor + 4 > len(data):
                raise ValueError("metadata_creator_count_truncated")
            creator_count = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
            if creator_count > 1000:
                raise ValueError("metadata_creator_count_exceeds_safety_limit")
            creator_bytes = creator_count * 34
            if cursor + creator_bytes > len(data):
                raise ValueError("metadata_creator_list_truncated")
            cursor += creator_bytes
        elif creators_tag != 0:
            raise ValueError("invalid_metadata_creators_option")
        if cursor + 2 > len(data):
            raise ValueError("metadata_sale_or_mutability_flags_truncated")
        primary_sale_happened = data[cursor]
        is_mutable = data[cursor + 1]
        if primary_sale_happened not in (0, 1) or is_mutable not in (0, 1):
            raise ValueError("invalid_metadata_boolean")
        return {
            "status": "decoded",
            "owner_program": owner,
            "metadata_address": metadata_address,
            "expected_metadata_address": expected["address"],
            "metadata_pda_bump": expected["bump"],
            "metadata_pda_matches": True,
            "mint": mint,
            "update_authority": update_authority,
            "name": name.rstrip("\x00"),
            "symbol": symbol.rstrip("\\x00"),
            "uri": uri.rstrip("\\x00"),
            "seller_fee_basis_points": seller_fee_basis_points,
            "primary_sale_happened": bool(primary_sale_happened),
            "is_mutable": bool(is_mutable),
            "decoded_prefix_length": cursor + 2,
            "remaining_account_bytes": len(data) - (cursor + 2),
            "data_length": len(data),
            "raw_data_sha256": hashlib.sha256(data).hexdigest(),
            "raw_data_base64": encoded,
        }
    except (ValueError, UnicodeDecodeError, struct.error) as exc:
        return {"status": "unknown", "reason": str(exc), "owner_program": owner,
                "metadata_address": metadata_address, "mint": mint_address}

def decode_snapshot(snapshot):
    output = []
    for item in snapshot.get("accounts", []):
        account = item.get("account")
        roles = item.get("roles", [])
        for role in roles:
            if role.get("role") in {"mint", "lp_mint", "base_mint", "quote_mint"}:
                decoded = decode_mint_account(account, mint_address=role.get("mint") or item.get("address"))
            elif role.get("role") == "bonding_curve":
                decoded = decode_bonding_curve_account(
                    account,
                    mint_address=role.get("mint") or item.get("mint"),
                    curve_address=item.get("address"),
                )
            elif role.get("role") == "metaplex_metadata":
                decoded = decode_metaplex_metadata_account(
                    account,
                    mint_address=role.get("mint") or item.get("mint"),
                    metadata_address=item.get("address"),
                )
            elif role.get("role") == "pumpswap_pool":
                decoded = decode_pumpswap_pool_account(account)
            elif role.get("role") in {"pool_base_vault", "pool_quote_vault", "token_account"}:
                decoded = decode_token_account(account)
            elif role.get("role") == "authority_account":
                decoded = decode_authority_account(account)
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
            "Metadata update authority is decoded for Token-2022; Metaplex MetadataV1 can be decoded "
            "and PDA/mint-bound when supplied as an explicit metaplex_metadata role. LP disposition "
            "and sellability remain unverified."
        ),
    }
