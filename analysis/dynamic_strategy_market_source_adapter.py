"""Source-native market diagnostics for paired exact-reserve-chain decisions.

The archive is not a complete market snapshot. This adapter preserves the
collector's actual units and temporal basis and explicitly reports unavailable
market-contract fields. It never infers USD metrics or 30-second features.
"""
from __future__ import annotations

import math

SOURCE_SCHEMA = "pumpfun-chain-paired-example-v1"
SOURCE_FEATURE_SCHEMA = 1
U64_MAX = 18_446_744_073_709_551_615

_RATIO_FIELDS = {"top_buyer_share"}
_NONNEGATIVE_SOL_FIELDS = {"external_buy_sol", "external_sell_sol"}
_SIGNED_SOL_FIELDS = {
    "external_net_sol",
    "recent_5_event_external_net_sol",
    "launch_creator_net_sell_sol",
}
_COUNT_FIELDS = {
    "unique_external_buyers", "recent_5_event_external_buy_count",
    "recent_5_event_external_sell_count", "recent_5_event_external_count",
    "chain_events_seen",
}


def _finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _uint(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def validate_source_market_decision(decision, *, decision_id, mint, decision_slot):
    """Validate exact identity, schema, units and source point-in-time boundary."""
    errors = []
    if not isinstance(decision, dict):
        return ["market_source_decision_invalid"]
    if decision.get("schema_version") != SOURCE_SCHEMA:
        errors.append("market_source_schema_invalid")
    if decision.get("feature_schema_version") != SOURCE_FEATURE_SCHEMA:
        errors.append("market_source_feature_schema_invalid")
    if decision.get("decision_id") != decision_id:
        errors.append("market_source_decision_id_mismatch")
    if decision.get("mint") != mint:
        errors.append("market_source_mint_mismatch")
    slot = decision.get("as_of_slot")
    if (not _uint(slot) or not _uint(decision_slot) or slot > decision_slot):
        errors.append("market_source_slot_invalid")
    if decision.get("feature_basis") != "exact_linear_reserve_chain_order":
        errors.append("market_source_feature_basis_unverified")
    features = decision.get("features")
    if not isinstance(features, dict):
        errors.append("market_source_features_invalid")
        features = {}
    for name in sorted(_NONNEGATIVE_SOL_FIELDS):
        value = features.get(name)
        if not _finite(value) or float(value) < 0:
            errors.append("market_source_sol_amount_invalid:" + name)
    for name in sorted(_SIGNED_SOL_FIELDS):
        value = features.get(name)
        if not _finite(value):
            errors.append("market_source_signed_sol_amount_invalid:" + name)
    for name in sorted(_COUNT_FIELDS):
        value = features.get(name)
        if not _uint(value):
            errors.append("market_source_count_invalid:" + name)
    for name in sorted(_RATIO_FIELDS):
        value = features.get(name)
        if not _finite(value) or not 0.0 <= float(value) <= 1.0:
            errors.append("market_source_ratio_invalid:" + name)
    spot_change = features.get("reserve_spot_price_change")
    if spot_change is not None and not _finite(spot_change):
        errors.append("market_source_reserve_spot_change_invalid")
    reserves = decision.get("entry_state_post_reserves")
    if (not isinstance(reserves, list) or len(reserves) != 2
            or any(not _uint(value) or value > U64_MAX for value in reserves)
            or any(value == 0 for value in reserves if _uint(value))):
        errors.append("market_source_virtual_reserves_invalid")
    return errors


def classify_source_market_diagnostics(decision, *, decision_id, mint, decision_slot):
    """Expose measured source fields and preserve unavailable contract fields."""
    errors = validate_source_market_decision(
        decision, decision_id=decision_id, mint=mint, decision_slot=decision_slot)
    if errors:
        return {"status": "unknown", "reason_codes": errors}

    features = decision["features"]
    reserves = decision["entry_state_post_reserves"]
    return {
        "status": "available",
        "schema_version": "pumpfun-market-source-diagnostics-v1",
        "decision_id": decision_id,
        "mint": mint,
        "as_of_slot": decision["as_of_slot"],
        "feature_basis": "exact_linear_reserve_chain_order",
        "observed": {
            "external_buy_sol_cumulative": features["external_buy_sol"],
            "external_sell_sol_cumulative": features["external_sell_sol"],
            "external_net_sol_cumulative": features["external_net_sol"],
            "recent_five_external_net_sol": features["recent_5_event_external_net_sol"],
            "recent_five_external_buy_count": features["recent_5_event_external_buy_count"],
            "recent_five_external_sell_count": features["recent_5_event_external_sell_count"],
            "recent_five_external_event_count": features["recent_5_event_external_count"],
            "unique_external_buyers_cumulative": features["unique_external_buyers"],
            "top_buyer_share_cumulative": features["top_buyer_share"],
            "launch_creator_net_sell_sol_cumulative": features["launch_creator_net_sell_sol"],
            "reserve_spot_price_change_since_chain_start": features.get("reserve_spot_price_change"),
            "chain_events_seen": features["chain_events_seen"],
            "post_event_virtual_sol_reserves_lamports": reserves[0],
            "post_event_virtual_token_reserves_raw": reserves[1],
        },
        "unavailable_contract_features": [
            "market_cap_usd",
            "volume_since_launch_usd",
            "volume_last_30s_usd",
            "normalized_external_net_sol_flow",
            "normalized_recent_5_net_flow",
            "price_change_30s",
            "realized_volatility_30s",
            "recent_5_buy_count",
            "recent_5_sell_count",
            "quote_reserve_raw",
            "token_reserve_raw",
            "curve_progress",
            "creator_net_sell_lamports",
            "event_time_launch_age_ms",
            "point_in_time_usd_conversion",
        ],
        "interpretation_limits": [
            "Cumulative flow and buyer counts are not 30-second measurements.",
            "Recent-five counts refer to external events in the exact reserve-chain order.",
            "Reserve spot change is measured from the first state in this chain component, not a 30-second window.",
            "Virtual reserve values are not USD market cap, volume, or migrated-pool liquidity.",
            "The archive does not supply a point-in-time USD conversion or event-time launch timestamp here.",
            "These diagnostics do not satisfy market_state_v1 or authorize a candidate or entry.",
        ],
    }
