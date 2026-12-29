"""Strict structural validation for Pump SDK size-specific quote evidence.

This module does not calculate quotes, call RPC, sign, submit, or authorize trades.
It validates an independently produced official-SDK quote envelope and keeps
structural quote validity separate from execution-cost completeness.
"""
import re

SCHEMA_VERSION = "pumpfun-sdk-curve-quote-evidence-v1"
SOL_MINT = "So11111111111111111111111111111111111111112"
NATIVE_SOL_MINT = "11111111111111111111111111111111"
SOL_QUOTE_MINTS = frozenset((SOL_MINT, NATIVE_SOL_MINT))
PROVIDER_ID = "@pump-fun/pump-sdk"
FEE_FIELDS = ("protocol", "creator", "lp", "block0")


def _uint(value):
    return type(value) is int and 0 <= value <= 2**64 - 1


def _sha256(value):
    return (isinstance(value, str) and len(value) == 64
            and re.fullmatch(r"[0-9a-f]{64}", value) is not None)


def validate_sdk_curve_quote(evidence, *, expected_context):
    """Validate one exact-size SOL bonding-curve quote against its state context.

    A pass means the quote envelope is internally bound and structurally valid.
    It is not an execution-cost approval: network/priority fees, ATA/rent,
    inclusion, latency, realized slippage and future exit state remain separate.
    """
    if not isinstance(evidence, dict) or not isinstance(expected_context, dict):
        return {"status": "unknown", "reason": "quote_or_context_missing",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if evidence.get("schema_version") != SCHEMA_VERSION:
        return {"status": "unknown", "reason": "quote_schema_invalid",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if evidence.get("provider_id") != PROVIDER_ID:
        return {"status": "unknown", "reason": "quote_provider_not_official_sdk",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    for field in ("provider_version", "quote_id", "mint", "quote_mint",
                  "venue", "quote_kind", "snapshot_blockhash"):
        if not isinstance(evidence.get(field), str) or not evidence[field].strip():
            return {"status": "unknown", "reason": "quote_lineage_incomplete",
                    "execution_cost_evidence_complete": False,
                    "strategy_authorization": False}
    if evidence["mint"] != expected_context.get("mint"):
        return {"status": "unknown", "reason": "quote_mint_identity_mismatch",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if (evidence["quote_mint"] not in SOL_QUOTE_MINTS\n            or expected_context.get("quote_mint") != evidence["quote_mint"]):
        return {"status": "unknown", "reason": "quote_asset_not_native_sol",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if evidence["venue"] != "pump_bonding_curve":
        return {"status": "unknown", "reason": "quote_venue_not_supported",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if evidence["quote_kind"] not in ("buy_exact_quote_in_v2", "sell_v2"):
        return {"status": "unknown", "reason": "quote_instruction_not_supported",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    slot = evidence.get("snapshot_slot")
    expected_slot = expected_context.get("snapshot_slot")
    if not _uint(slot) or not _uint(expected_slot) or slot != expected_slot:
        return {"status": "unknown", "reason": "quote_snapshot_slot_mismatch",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if evidence["snapshot_blockhash"] != expected_context.get("snapshot_blockhash"):
        return {"status": "unknown", "reason": "quote_snapshot_blockhash_mismatch",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    state_hash = evidence.get("bonding_curve_state_sha256")
    if not _sha256(state_hash) or state_hash != expected_context.get("bonding_curve_state_sha256"):
        return {"status": "unknown", "reason": "quote_state_hash_mismatch",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    for field in ("input_amount", "output_amount", "minimum_output_amount",
                  "slippage_bps", "total_fee_quote_units"):
        if not _uint(evidence.get(field)):
            return {"status": "unknown", "reason": "quote_amount_or_slippage_invalid",
                    "execution_cost_evidence_complete": False,
                    "strategy_authorization": False}
    if evidence["input_amount"] <= 0 or evidence["output_amount"] <= 0:
        return {"status": "unknown", "reason": "quote_amount_zero",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if evidence["minimum_output_amount"] > evidence["output_amount"]:
        return {"status": "unknown", "reason": "quote_minimum_exceeds_expected_output",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    fees = evidence.get("fee_components_quote_units")
    if not isinstance(fees, dict) or set(fees) != set(FEE_FIELDS):
        return {"status": "unknown", "reason": "quote_fee_components_incomplete",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if any(not _uint(fees.get(name)) for name in FEE_FIELDS):
        return {"status": "unknown", "reason": "quote_fee_component_invalid",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if sum(fees.values()) != evidence["total_fee_quote_units"]:
        return {"status": "unknown", "reason": "quote_fee_total_mismatch",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if evidence.get("curve_complete") is not False:
        return {"status": "unknown", "reason": "curve_not_proven_active",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    if evidence.get("crosses_completion") is not False:
        return {"status": "unknown", "reason": "synthetic_migration_or_completion_unsupported",
                "execution_cost_evidence_complete": False,
                "strategy_authorization": False}
    return {
        "status": "pass",
        "reason": "official_sdk_quote_structurally_bound",
        "quote_id": evidence["quote_id"],
        "provider_version": evidence["provider_version"],
        "quote_kind": evidence["quote_kind"],
        "input_amount": evidence["input_amount"],
        "output_amount": evidence["output_amount"],
        "total_fee_quote_units": evidence["total_fee_quote_units"],
        "execution_cost_evidence_complete": False,
        "strategy_authorization": False,
        "limitations": [
            "SDK quote is not a transaction simulation or fill",
            "network and priority fees are not included unless separately evidenced",
            "account creation and rent costs are not included unless separately evidenced",
            "future exit-state quote and realized slippage are not established",
            "quote freshness and execution inclusion must be checked independently",
        ],
    }
