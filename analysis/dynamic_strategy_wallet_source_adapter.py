"""Source-native wallet intelligence diagnostics for strict-slot archive context.

This adapter deliberately does NOT coerce the source into the older
pumpfun-wallet-intelligence-v1 contract. The collector does not observe
linked-creator wallets, graph clusters, known snipers, fresh-wallet share,
early concentration, or creator sell-pressure ratio. Those remain unknown.

All wallet-history observations are strictly lower-slot only. Diagnostics are
descriptive evidence, never proof of bot/insider identity or wallet skill.
"""
from __future__ import annotations

import math

SOURCE_SCHEMA = "pumpfun-wallet-asof-context-v1"

_RATIO_FIELDS = {
    "wallet_prior_history_coverage",
    "wallet_prior_other_mint_history_coverage",
    "share_prior_multi_other_mint_among_history_wallets",
    "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets",
    "share_prior_other_mint_creator_role_among_cross_mint_history_wallets",
    "top_indexed_wallet_prior_other_mint_volume_share",
}
_COUNT_FIELDS = {
    "external_wallet_count",
    "indexed_external_wallet_count",
    "wallets_with_prior_archive_history",
    "wallets_without_prior_archive_history",
    "wallets_with_prior_other_mint_history",
    "wallets_with_prior_same_mint_history",
    "launch_creator_prior_launch_count",
    "launch_creator_prior_launch_mints",
    "launch_creator_prior_other_mint_trade_events",
}
_MEAN_FIELDS = {
    "mean_prior_trade_events_per_indexed_external_wallet",
    "mean_prior_distinct_mints_per_indexed_external_wallet",
    "mean_prior_other_mint_trade_events_per_indexed_external_wallet",
    "mean_prior_distinct_other_mints_per_indexed_external_wallet",
    "mean_prior_other_mint_trade_events_per_history_wallet",
    "mean_prior_distinct_other_mints_per_history_wallet",
}


def _finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def validate_source_wallet_context(context, *, decision_id, mint, decision_slot):
    """Validate identity and strictly-prior-slot provenance; preserve nulls."""
    errors = []
    if not isinstance(context, dict):
        return ["wallet_source_context_invalid"]
    if context.get("schema_version") != SOURCE_SCHEMA:
        errors.append("wallet_source_schema_invalid")
    if context.get("decision_id") != decision_id:
        errors.append("wallet_source_decision_id_mismatch")
    if context.get("mint") != mint:
        errors.append("wallet_source_mint_mismatch")
    slot = context.get("as_of_slot")
    if (not isinstance(slot, int) or isinstance(slot, bool) or slot < 0
            or not isinstance(decision_slot, int) or isinstance(decision_slot, bool)
            or decision_slot < 0 or slot > decision_slot):
        errors.append("wallet_source_slot_invalid")
    if context.get("history_basis") != "strictly_lower_slot_only":
        errors.append("wallet_source_history_basis_unverified")
    if context.get("same_slot_activity") != "excluded_order_ambiguous":
        errors.append("wallet_source_same_slot_policy_unverified")
    for name in sorted(_RATIO_FIELDS):
        value = context.get(name)
        if value is not None and (not _finite(value) or not 0.0 <= float(value) <= 1.0):
            errors.append("wallet_source_ratio_invalid:" + name)
    for name in sorted(_COUNT_FIELDS):
        value = context.get(name)
        if value is not None and (
            not isinstance(value, int) or isinstance(value, bool) or value < 0
        ):
            errors.append("wallet_source_count_invalid:" + name)
    for name in sorted(_MEAN_FIELDS):
        value = context.get(name)
        if value is not None and (not _finite(value) or float(value) < 0):
            errors.append("wallet_source_mean_invalid:" + name)
    return errors


def _observation(value):
    if value is None:
        return "unknown"
    return "observed" if value > 0 else "not_observed"


def classify_source_wallet_intelligence(context, *, decision_id, mint, decision_slot):
    """Return interpretable source-native diagnostics, never a wallet quality score."""
    errors = validate_source_wallet_context(
        context, decision_id=decision_id, mint=mint, decision_slot=decision_slot)
    if errors:
        return {"status": "unknown", "reason_codes": errors}

    return {
        "status": "available",
        "schema_version": "pumpfun-wallet-source-diagnostics-v1",
        "history_basis": "strictly_lower_slot_only",
        "decision_id": decision_id,
        "mint": mint,
        "as_of_slot": context["as_of_slot"],
        "coverage": {
            "indexed_external_wallets": context.get("indexed_external_wallet_count"),
            "external_wallets": context.get("external_wallet_count"),
            "prior_history_share": context.get("wallet_prior_history_coverage"),
            "prior_other_mint_history_share": context.get(
                "wallet_prior_other_mint_history_coverage"),
        },
        "creator_history": {
            "prior_launch_count": context.get("launch_creator_prior_launch_count"),
            "prior_other_mint_trade_events": context.get(
                "launch_creator_prior_other_mint_trade_events"),
            "prior_launches": _observation(
                context.get("launch_creator_prior_launch_count")),
            "prior_other_mint_activity": _observation(
                context.get("launch_creator_prior_other_mint_trade_events")),
        },
        "external_wallet_behaviour": {
            "multi_other_mint_share_among_history_wallets": context.get(
                "share_prior_multi_other_mint_among_history_wallets"),
            "sell_heavy_share_among_cross_mint_history_wallets": context.get(
                "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets"),
            "creator_role_share_among_cross_mint_history_wallets": context.get(
                "share_prior_other_mint_creator_role_among_cross_mint_history_wallets"),
            "top_indexed_wallet_other_mint_volume_share": context.get(
                "top_indexed_wallet_prior_other_mint_volume_share"),
        },
        "unavailable_contract_features": [
            "linked_creator_wallet_count",
            "wallet_graph_cluster_count",
            "creator_sell_pressure_ratio",
            "early_wallet_concentration",
            "known_sniper_buy_share",
            "fresh_wallet_buy_share",
            "repeat_wallet_buy_share",
            "creator_net_sell_sol",
        ],
        "interpretation_limits": [
            "No prior archive observation is not proof a wallet is new.",
            "Cross-mint sell-heavy history is not proof of manipulation or future selling.",
            "Prior gross volume is not realized PnL or wallet skill.",
            "Creator-role trade observations do not prove beneficial ownership.",
            "These diagnostics are not entry vetoes or trade authorization.",
        ],
    }
