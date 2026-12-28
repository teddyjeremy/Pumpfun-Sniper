"""Deterministic, fail-closed security policy v1 for decoded Pump.fun evidence.

This module evaluates normalized facts; it does not fetch chain state, infer facts,
or claim that a token is profitable. Missing/unsupported evidence abstains.
"""
import re

from analysis.security_fixture_decoder import (
    TOKEN_LEGACY, TOKEN_2022, PUMP_PROGRAM, PUMPSWAP_PROGRAM, WSOL_MINT,
    derive_pumpswap_migration_pool_pda, derive_pump_bonding_curve_pda,
)

POLICY_VERSION = "pumpfun-security-policy-v1"
SYSTEM_PROGRAM = "11111111111111111111111111111111"
METAPLEX_TOKEN_METADATA_PROGRAM = "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s"
ALLOWED_TOKEN2022_MINT_EXTENSIONS = {18, 19}  # MetadataPointer + TokenMetadata only


def _check(status, reason=None, evidence=None):
    result = {"status": status}
    if reason:
        result["reason"] = reason
    if evidence is not None:
        result["evidence"] = evidence
    return result


def _authority_check(mint, field):
    value = mint.get(field) if isinstance(mint, dict) else None
    if not isinstance(value, dict):
        return _check("unknown", f"{field}_missing_or_malformed")
    state = value.get("state")
    if state == "none" and value.get("pubkey") is None:
        return _check("pass", evidence={"state": "none"})
    if state == "some" and isinstance(value.get("pubkey"), str) and value["pubkey"]:
        return _check("fail", f"{field}_is_still_set", {"state": "some", "authority": value["pubkey"]})
    return _check("unknown", f"{field}_state_not_decoded")


def _token_program_check(mint):
    if not isinstance(mint, dict) or mint.get("status") != "decoded":
        return _check("unknown", "mint_decode_not_complete")
    owner = mint.get("owner_program")
    if owner not in {TOKEN_LEGACY, TOKEN_2022}:
        return _check("unknown", "unsupported_or_missing_token_program")
    if mint.get("initialized") is not True:
        return _check("fail", "mint_not_initialized")
    return _check("pass", evidence={"owner_program": owner})


def _extension_check(mint):
    if not isinstance(mint, dict) or mint.get("status") != "decoded":
        return _check("unknown", "mint_or_extension_decode_incomplete")
    if mint.get("owner_program") == TOKEN_LEGACY:
        return _check("pass", evidence={"token_program": "spl-token", "extensions": []})
    if mint.get("owner_program") != TOKEN_2022 or mint.get("extension_parse_status") != "decoded":
        return _check("unknown", "token2022_extension_region_not_fully_decoded")
    extensions = mint.get("extensions")
    if not isinstance(extensions, list):
        return _check("unknown", "extension_list_missing")
    ids = []
    for item in extensions:
        if not isinstance(item, dict) or type(item.get("type_id")) is not int:
            return _check("unknown", "malformed_extension_entry")
        ids.append(item["type_id"])
        if item["type_id"] not in ALLOWED_TOKEN2022_MINT_EXTENSIONS:
            return _check("unknown", f"unsupported_token2022_extension_{item['type_id']}")
        if item.get("semantic_decode") != "decoded" or not isinstance(item.get("decoded"), dict):
            return _check("unknown", f"extension_{item['type_id']}_semantic_decode_incomplete")
    return _check("pass", evidence={"allowlisted_extension_ids": ids})


def _metadata_check(mint, mint_address, legacy_metadata):
    if not isinstance(mint, dict) or mint.get("status") != "decoded":
        return _check("unknown", "mint_metadata_decode_incomplete")
    if mint.get("owner_program") == TOKEN_LEGACY:
        if isinstance(legacy_metadata, dict) and legacy_metadata.get("mint") not in (None, mint_address):
            return _check("fail", "legacy_metadata_mint_mismatch")
        if not isinstance(legacy_metadata, dict) or legacy_metadata.get("status") != "decoded":
            return _check("unknown", "legacy_metaplex_metadata_not_verified")
        if legacy_metadata.get("mint") != mint_address:
            return _check("fail", "legacy_metadata_mint_mismatch")
        if legacy_metadata.get("owner_program") != METAPLEX_TOKEN_METADATA_PROGRAM or legacy_metadata.get("metadata_pda_matches") is not True:
            return _check("unknown", "legacy_metaplex_program_or_metadata_pda_not_verified")
        if legacy_metadata.get("is_mutable") is True:
            return _check("fail", "legacy_metadata_is_mutable")
        if legacy_metadata.get("is_mutable") is not False or "update_authority" not in legacy_metadata:
            return _check("unknown", "legacy_metadata_immutability_not_proven")
        return _check("pass", evidence={"metadata_program": legacy_metadata.get("owner_program"), "is_mutable": False})
    extension_entries = mint.get("extensions", [])
    decoded_ids = {e.get("type_id") for e in extension_entries
                   if isinstance(e, dict) and e.get("semantic_decode") == "decoded"
                   and isinstance(e.get("decoded"), dict)}
    if not {18, 19}.issubset(decoded_ids):
        return _check("unknown", "token2022_metadata_pointer_or_metadata_extension_missing")
    pointer = mint.get("metadata_pointer")
    metadata = next((e.get("decoded") for e in extension_entries
                     if isinstance(e, dict) and e.get("type_id") == 19
                     and e.get("semantic_decode") == "decoded"), None)
    if not isinstance(pointer, dict) or not isinstance(metadata, dict):
        return _check("unknown", "token2022_metadata_pointer_or_metadata_missing")
    if pointer.get("metadata_address") != mint_address or metadata.get("mint") != mint_address:
        return _check("fail", "token2022_metadata_not_bound_to_mint")
    if pointer.get("authority") is not None or metadata.get("update_authority") is not None:
        return _check("fail", "token2022_metadata_remains_mutable")
    return _check("pass", evidence={"metadata_address": mint_address, "pointer_authority": None, "update_authority": None})


def _curve_check(curve, curve_address_matches):
    if not isinstance(curve, dict) or curve.get("status") != "decoded" or curve.get("idl_fields_complete") is not True:
        return _check("unknown", "bonding_curve_layout_or_idl_fields_incomplete")
    if curve_address_matches is not True:
        return _check("unknown", "bonding_curve_pda_derivation_not_verified")
    if curve.get("quote_mint") != SYSTEM_PROGRAM:
        return _check("unknown", "bonding_curve_quote_asset_is_not_verified_native_sol")
    try:
        virtual_sol = int(curve["virtual_sol_reserves"])
        real_token = int(curve["real_token_reserves"])
    except (KeyError, TypeError, ValueError):
        return _check("unknown", "bonding_curve_reserves_missing_or_invalid")
    if virtual_sol <= 0 or real_token <= 0:
        return _check("fail", "bonding_curve_has_no_positive_sol_or_token_reserves")
    return _check("pass", evidence={"pda_match": True, "quote_asset": "native SOL",
                                    "virtual_sol_reserves_raw": str(virtual_sol),
                                    "real_token_reserves_raw": str(real_token)})


PUMP_MIGRATION_SEMANTICS_SOURCE = (
    "https://github.com/pump-fun/pump-public-docs/blob/"
    "e244b35ba70864c029411e81ed1bbd4dee4d2926/docs/PUMP_PROGRAM_README.md"
)


def verify_curve_migration_state(curve, curve_address_matches):
    """Verify only the pre-migration state proven by the pinned Pump semantics.

    Pump docs state complete starts false, becomes true only when
    real_token_reserves reaches zero, and migrate accepts only that completed
    state. A completed curve is not proof that migration has happened.
    """
    if (not isinstance(curve, dict) or curve.get("status") != "decoded"
            or curve.get("owner_program") != PUMP_PROGRAM
            or curve.get("idl_fields_complete") is not True
            or curve_address_matches is not True):
        return {"status": "unknown", "reason": "curve_layout_owner_or_pda_not_verified"}
    if type(curve.get("complete")) is not bool:
        return {"status": "unknown", "reason": "curve_complete_flag_not_decoded"}
    try:
        real_token_reserves = int(curve["real_token_reserves"])
    except (KeyError, TypeError, ValueError):
        return {"status": "unknown", "reason": "curve_real_token_reserves_missing_or_invalid"}
    if real_token_reserves < 0:
        return {"status": "unknown", "reason": "curve_real_token_reserves_negative"}
    if curve["complete"] is False and real_token_reserves > 0:
        return {
            "status": "verified",
            "state": "not_migrated",
            "curve_verified": True,
            "evidence": {
                "state": "not_migrated",
                "complete": False,
                "real_token_reserves_raw": str(real_token_reserves),
                "protocol_semantics_source": PUMP_MIGRATION_SEMANTICS_SOURCE,
                "interpretation": "At this observed slot, the curve is not complete; Pump migration requires a completed curve.",
            },
        }
    if curve["complete"] is True and real_token_reserves == 0:
        return {
            "status": "unknown",
            "state": "completed",
            "reason": "completed_curve_may_be_awaiting_or_past_migration_pool_link_required",
            "evidence": {
                "complete": True,
                "real_token_reserves_raw": "0",
                "protocol_semantics_source": PUMP_MIGRATION_SEMANTICS_SOURCE,
            },
        }
    return {
        "status": "unknown",
        "reason": "curve_completion_flag_and_real_token_reserves_are_inconsistent",
        "evidence": {
            "complete": curve["complete"],
            "real_token_reserves_raw": str(real_token_reserves),
            "protocol_semantics_source": PUMP_MIGRATION_SEMANTICS_SOURCE,
        },
    }


def verify_pumpswap_migration_pool(*, mint_address, curve, curve_address_matches,
                                    curve_address, pool, pool_address, migration_transaction):
    """Require canonical Pump migrate pool linkage plus a successful migrate tx proof."""
    if (not isinstance(curve, dict) or curve.get("status") != "decoded"
            or curve.get("owner_program") != PUMP_PROGRAM
            or curve.get("idl_fields_complete") is not True
            or curve_address_matches is not True
            or curve.get("complete") is not True):
        return {"status": "unknown", "reason": "completed_pump_curve_or_curve_pda_not_verified"}
    try:
        if int(curve.get("real_token_reserves")) != 0:
            return {"status": "unknown", "reason": "completed_curve_has_nonzero_real_token_reserves"}
    except (TypeError, ValueError):
        return {"status": "unknown", "reason": "curve_real_token_reserves_missing_or_invalid"}
    if curve.get("quote_mint") != SYSTEM_PROGRAM:
        return {"status": "unknown", "reason": "completed_curve_quote_asset_is_not_native_sol"}
    try:
        expected_curve = derive_pump_bonding_curve_pda(mint_address)["address"]
    except (TypeError, ValueError):
        return {"status": "unknown", "reason": "canonical_pump_curve_pda_could_not_be_derived"}
    if curve_address != expected_curve:
        return {"status": "unknown", "reason": "completed_curve_address_does_not_match_mint_pda"}
    if (not isinstance(pool, dict) or pool.get("status") != "decoded"
            or pool.get("owner_program") != PUMPSWAP_PROGRAM
            or pool.get("idl_fields_complete") is not True):
        return {"status": "unknown", "reason": "full_pumpswap_pool_account_not_verified"}
    try:
        expected = derive_pumpswap_migration_pool_pda(mint_address)
    except (TypeError, ValueError):
        return {"status": "unknown", "reason": "canonical_pumpswap_migration_pool_pda_could_not_be_derived"}
    if (pool_address != expected["pool_address"]
            or pool.get("base_mint") != mint_address
            or pool.get("quote_mint") != WSOL_MINT
            or pool.get("creator") != expected["pool_authority"]):
        return {"status": "unknown", "reason": "pumpswap_pool_does_not_match_canonical_pump_migration_link"}
    tx = migration_transaction
    if (not isinstance(tx, dict) or tx.get("status") != "verified"
            or tx.get("success") is not True
            or tx.get("instruction_program_id") != PUMP_PROGRAM
            or tx.get("instruction_discriminator_hex") != "9beae792ec9ea21e"
            or tx.get("mint") != mint_address
            or tx.get("curve_address") != curve_address
            or tx.get("pool_address") != pool_address
            or not isinstance(tx.get("signature"), str) or not tx["signature"]
            or type(tx.get("slot")) is not int or tx["slot"] < 0):
        return {"status": "unknown", "reason": "successful_migrate_transaction_proof_missing_or_unlinked"}
    return {
        "status": "verified",
        "state": "migrated",
        "pool_link_verified": True,
        "evidence": {
            "state": "migrated",
            "pool_address": pool_address,
            "pool_authority": expected["pool_authority"],
            "pool_index": 0,
            "base_mint": mint_address,
            "quote_mint": WSOL_MINT,
            "migration_signature": tx["signature"],
            "migration_slot": tx["slot"],
            "migration_transaction_verified": True,
        },
    }


def _migration_check(migration):
    if not isinstance(migration, dict) or migration.get("status") != "verified":
        reason = migration.get("reason") if isinstance(migration, dict) else None
        return _check("unknown", reason or "migration_state_not_verified")
    state = migration.get("state")
    if state == "not_migrated" and migration.get("curve_verified") is True:
        return _check("pass", evidence=migration.get("evidence") or {
            "state": "not_migrated", "curve_verified": True
        })
    if state == "migrated" and migration.get("pool_link_verified") is True:
        return _check("pass", evidence=migration.get("evidence") or {
            "state": "migrated", "pool_link_verified": True
        })
    return _check("unknown", "migration_state_lacks_required_account_linkage")


def _liquidity_check(migration, liquidity):
    if isinstance(migration, dict) and migration.get("status") == "verified" and migration.get("state") == "not_migrated" and migration.get("curve_verified") is True:
        return _check("not_applicable", evidence={"state": "pre_migration_curve"})
    if not isinstance(liquidity, dict) or liquidity.get("status") != "verified":
        return _check("unknown", "liquidity_disposition_not_verified")
    disposition = liquidity.get("disposition")
    if disposition == "canonical_lp_burn":
        if liquidity.get("burn_transaction_verified") is True and liquidity.get("supply_reconciled") is True:
            return _check("pass", evidence={"disposition": disposition, "burn_verified": True, "supply_reconciled": True})
        return _check("unknown", "canonical_lp_burn_or_supply_reconciliation_incomplete")
    if disposition == "third_party_lock":
        required = ("locker_program_supported", "lock_account_verified", "amount_covers_lp_supply",
                    "withdrawal_restrictions_verified")
        if all(liquidity.get(field) is True for field in required):
            return _check("pass", evidence={"disposition": disposition, "lock_verified": True})
        return _check("unknown", "third_party_lock_terms_or_coverage_not_fully_verified")
    return _check("unknown", "unsupported_liquidity_disposition")


def _sellability_check(sellability):
    if not isinstance(sellability, dict) or sellability.get("status") != "simulated":
        return _check("unknown", "sell_instruction_simulation_missing")
    if sellability.get("success") is False:
        return _check("fail", "sell_instruction_simulation_failed")
    route = sellability.get("route")
    amount = sellability.get("input_amount_raw")
    slot = sellability.get("simulation_slot")
    # Raw token amounts must be exact base-10 integers. In Python bool is
    # an int subclass, and int(1.5) silently truncates; neither is valid evidence.
    if type(amount) is int:
        amount_value = amount
    elif isinstance(amount, str) and re.fullmatch(r"[0-9]+", amount):
        amount_value = int(amount)
    else:
        amount_value = 0
    if (sellability.get("success") is not True or not isinstance(route, str) or not route
            or amount_value <= 0 or type(slot) is not int or slot < 0):
        return _check("unknown", "sell_simulation_lacks_valid_route_size_or_slot")
    return _check("pass", evidence={"route": route, "input_amount_raw": str(amount_value),
                                    "simulation_slot": slot})


def evaluate_security_facts(*, mint_address, mint, curve, curve_address_matches,
                            migration, liquidity=None, sellability=None,
                            legacy_metadata=None):
    """Map decoded facts to contract-compatible statuses; never infer missing facts."""
    checks = {
        "mint_authority": _authority_check(mint, "mint_authority"),
        "freeze_authority": _authority_check(mint, "freeze_authority"),
        "token_program": _token_program_check(mint),
        "token_extensions": _extension_check(mint),
        "metadata_authority": _metadata_check(mint, mint_address, legacy_metadata),
        "bonding_curve": _curve_check(curve, curve_address_matches),
        "migration": _migration_check(migration),
        "liquidity": _liquidity_check(migration, liquidity),
        "sellability": _sellability_check(sellability),
    }
    statuses = {name: item["status"] for name, item in checks.items()}
    if "fail" in statuses.values():
        decision = "reject"
    elif any(value in {"unknown", "stale"} for value in statuses.values()):
        decision = "abstain"
    else:
        decision = "eligible_for_strategy_screen"
    return {
        "policy_version": POLICY_VERSION,
        "decision": decision,
        "checks": checks,
        "interpretation": "Security screening only; not a profitability or execution guarantee.",
    }
