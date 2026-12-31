"""Integrated deterministic rule-based Pump.fun policy facade.

This module wires existing point-in-time market, wallet, regime, evidence-gate,
utility and exit contracts into one decision path. It does not fetch chain data,
sign transactions, fit online models or authorize live execution.

Regime weights and entry-family conditions are research hypotheses. The
independent utility-estimator approval registry remains empty by default, so
no candidate can become ENTER until the evidence gate is independently approved.
"""
from __future__ import annotations

import math
from typing import Any

from analysis.dynamic_regime_experts import infer_regimes
from analysis.dynamic_strategy_evidence_gate import (
    evaluate_selective_entry,
    validate_exit_quote_evidence,
)
from analysis.dynamic_strategy_market_snapshot import (
    validate_market_state_snapshot,
)
from analysis.dynamic_strategy_contract import (
    validate_wallet_intelligence_snapshot,
)

POLICY_ID = "pumpfun-integrated-rule-policy-v1"
ENTRY_FAMILY_SCHEMA = "pumpfun-entry-family-evidence-v1"
FLOW_EXIT_SCHEMA = "pumpfun-flow-exhaustion-evidence-v1"

# Run16 sensitivity candidates; research tiers, not validated live thresholds.
PRESSURE_STRICT_THRESHOLD = 0.10
PRESSURE_BROAD_THRESHOLD = 0.08
MIN_EXIT_EXTERNAL_SELLS = 2

# Each family is deliberately separate. These are minimum causal conditions,
# not fitted coefficients or proof of positive expectancy.
_IMPULSE_REQUIRED_Z = (
    "net_buy_depth", "buy_acceleration", "price_impact", "sell_depth",
)
_IMPULSE_CONTEXT_Z = ("unique_buyer_rate", "effective_buyers")
_ABSORPTION_REQUIRED = (
    "sell_burst_depth_z", "absorption_ratio", "post_sell_low_held",
    "price_response_efficiency_z", "seller_acceleration_z",
    "post_initiator_flow_z", "signal_fresh",
)
_RECLAIM_REQUIRED = (
    "prior_impulse_confirmed", "pullback_within_volatility_band",
    "structure_low_held", "reclaim_confirmed", "flow_reaccelerated",
    "signal_fresh",
)


def _finite(value: Any) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _complete(snapshot: dict, name: str) -> bool:
    return (isinstance(snapshot, dict)
            and isinstance(snapshot.get("coverage"), dict)
            and snapshot["coverage"].get(name) == "complete"
            and isinstance(snapshot.get("features"), dict)
            and _finite(snapshot["features"].get(name)))


def _z_complete(z_features: dict, names: tuple[str, ...]) -> bool:
    return (isinstance(z_features, dict)
            and all(_finite(z_features.get(name)) for name in names))


def _family_evidence_valid(evidence, *, mint, decision_as_of_ms, observed_slot):
    errors = []
    if not isinstance(evidence, dict):
        return ["entry_family_evidence_missing"]
    if evidence.get("schema_version") != ENTRY_FAMILY_SCHEMA:
        errors.append("entry_family_schema_invalid")
    if evidence.get("mint") != mint:
        errors.append("entry_family_mint_mismatch")
    if evidence.get("as_of_ms") != decision_as_of_ms:
        errors.append("entry_family_not_current_as_of")
    evidence_slot = evidence.get("as_of_slot")
    if (not isinstance(evidence_slot, int)
            or isinstance(evidence_slot, bool)):
        errors.append("entry_family_slot_invalid")
    elif evidence_slot != observed_slot:
        # Supplemental evidence must describe the exact decision position.
        # An earlier slot is stale; a later slot is lookahead. Neither can
        # confirm an entry family at the current market snapshot.
        errors.append("entry_family_slot_mismatch")
    manifest = evidence.get("source_manifest_sha256")
    if (not isinstance(manifest, str) or len(manifest) != 64
            or any(c not in "0123456789abcdef" for c in manifest)):
        errors.append("entry_family_manifest_invalid")
    return errors


def classify_entry_families(*, market_snapshot, wallet_snapshot,
                            causal_z_features, supplemental_evidence):
    """Return pass/unknown/fail diagnostics for the three causal entry families.

    Market and wallet snapshots are already validated by the shared contracts.
    Absorption and reclaim use a separate point-in-time evidence envelope so
    unavailable measurements remain UNKNOWN rather than being treated as zero.
    """
    market = market_snapshot.get("features", {})
    wallet = wallet_snapshot.get("features", {})
    z = causal_z_features if isinstance(causal_z_features, dict) else {}
    extra = supplemental_evidence if isinstance(supplemental_evidence, dict) else {}
    result = {}

    # G1: impulse continuation. No first-buy, raw buyer-count or whale-only
    # shortcut. The pressure-candidate archives showed that positive buyer-
    # breadth z-scores are not a universal property of the candidate cohort;
    # breadth/effective buyers are therefore context, not mandatory vetoes.
    # Net-buy depth, buy acceleration and price impact remain confirmation
    # hypotheses, not validated standalone predictors.
    needed_market = (
        "normalized_external_net_sol_flow", "price_change_30s",
        "recent_5_buy_count", "recent_5_sell_count",
    )
    market_ready = all(_complete(market_snapshot, name) for name in needed_market)
    impulse_ready = _z_complete(z, _IMPULSE_REQUIRED_Z)
    if not market_ready or not impulse_ready:
        result["impulse_continuation"] = {
            "status": "unknown", "reason_codes": ["impulse_features_incomplete"]}
    else:
        pressure = market["normalized_external_net_sol_flow"]
        pressure_tier = (
            "strict" if pressure > PRESSURE_STRICT_THRESHOLD
            else "broad" if pressure > PRESSURE_BROAD_THRESHOLD
            else None
        )
        positive_market = (
            pressure_tier is not None
            and market["price_change_30s"] > 0
            and market["recent_5_buy_count"] > market["recent_5_sell_count"]
        )
        structural = (
            z["net_buy_depth"] > 0
            and z["buy_acceleration"] > 0
            and z["price_impact"] > 0
            and z["sell_depth"] <= 0
        )
        result["impulse_continuation"] = {
            "status": "pass" if positive_market and structural else "fail",
            "reason_codes": (["impulse_demand_and_price_confirmed"]
                             if positive_market and structural
                             else ["impulse_demand_or_price_confirmation_failed"]),
            "pressure_tier": pressure_tier if positive_market and structural else None,
            "diagnostics": {
                "normalized_external_net_sol_flow": pressure,
                "strict_pressure_threshold": PRESSURE_STRICT_THRESHOLD,
                "broad_pressure_threshold": PRESSURE_BROAD_THRESHOLD,
                "raw_unique_external_buyers": market.get("unique_external_buyers"),
                "top_buyer_share": market.get("top_buyer_share"),
                "unique_buyer_rate_z": z.get("unique_buyer_rate"),
                "effective_buyers_z": z.get("effective_buyers"),
                "breadth_context_complete": _z_complete(z, _IMPULSE_CONTEXT_Z),
                "wallet_history_coverage": wallet.get("cross_mint_history_coverage"),
                "repeat_wallet_buy_share": wallet.get("repeat_wallet_buy_share"),
                "creator_sell_pressure_ratio": wallet.get("creator_sell_pressure_ratio"),
            },
        }

    # Validate the optional evidence envelope once. Its missingness only blocks
    # the family that depends on it, not the other entry families.
    extra_errors = _family_evidence_valid(
        extra, mint=market_snapshot.get("mint"),
        decision_as_of_ms=market_snapshot.get("as_of_ms"),
        observed_slot=market_snapshot.get("as_of_slot"),
    )
    family_rows = extra.get("families", {}) if not extra_errors else {}
    if not isinstance(family_rows, dict):
        family_rows = {}

    # G2: post-sell absorption. Require exact causal evidence that the low held,
    # supply was absorbed, response improved, and demand persisted after initiator.
    absorption = family_rows.get("post_sell_absorption")
    if not isinstance(absorption, dict):
        result["post_sell_absorption"] = {
            "status": "unknown", "reason_codes": extra_errors or ["absorption_evidence_missing"]}
    else:
        coverage = absorption.get("coverage", {})
        values = absorption.get("features", {})
        complete = (isinstance(coverage, dict) and isinstance(values, dict)
                    and all(coverage.get(k) == "complete" for k in _ABSORPTION_REQUIRED))
        valid_types = (
            _finite(values.get("sell_burst_depth_z"))
            and _finite(values.get("absorption_ratio"))
            and isinstance(values.get("post_sell_low_held"), bool)
            and _finite(values.get("price_response_efficiency_z"))
            and _finite(values.get("seller_acceleration_z"))
            and _finite(values.get("post_initiator_flow_z"))
            and isinstance(values.get("signal_fresh"), bool)
        )
        passed = (complete and valid_types
                  and values["sell_burst_depth_z"] > 0
                  and values["absorption_ratio"] >= 1.0
                  and values["post_sell_low_held"] is True
                  and values["price_response_efficiency_z"] > 0
                  and values["seller_acceleration_z"] <= 0
                  and values["post_initiator_flow_z"] >= 0
                  and values["signal_fresh"] is True)
        result["post_sell_absorption"] = {
            "status": "pass" if passed else ("fail" if complete and valid_types else "unknown"),
            "reason_codes": (["sell_burst_absorbed_and_low_held"]
                             if passed else ["absorption_conditions_not_proven"]),
        }

    # G3: pullback/reclaim. All six conditions must be explicit, current and true.
    reclaim = family_rows.get("pullback_reclaim")
    if not isinstance(reclaim, dict):
        result["pullback_reclaim"] = {
            "status": "unknown", "reason_codes": extra_errors or ["reclaim_evidence_missing"]}
    else:
        coverage = reclaim.get("coverage", {})
        values = reclaim.get("features", {})
        complete = (isinstance(coverage, dict) and isinstance(values, dict)
                    and all(coverage.get(k) == "complete" for k in _RECLAIM_REQUIRED))
        typed = all(isinstance(values.get(k), bool) for k in _RECLAIM_REQUIRED)
        passed = complete and typed and all(values[k] is True for k in _RECLAIM_REQUIRED)
        result["pullback_reclaim"] = {
            "status": "pass" if passed else ("fail" if complete and typed else "unknown"),
            "reason_codes": (["pullback_reclaim_confirmed"]
                             if passed else ["pullback_reclaim_not_fully_confirmed"]),
        }
    return result


def evaluate_integrated_entry(*, market_snapshot, wallet_intelligence_snapshot,
                              causal_z_features, entry_family_evidence,
                              security_evidence, execution_evidence,
                              portfolio_evidence, utility_evidence,
                              mint, decision_as_of_ms, observed_slot,
                              minimum_volume_usd, minimum_holdout_mints,
                              min_market_cap_usd=5_000.0,
                              max_market_cap_usd=10_000.0,
                              max_entry_age_ms=300_000):
    """Single entry path: validate -> classify -> family -> utility -> hard gates."""
    market_errors = validate_market_state_snapshot(
        market_snapshot, mint=mint, decision_as_of_ms=decision_as_of_ms,
        observed_slot=observed_slot)
    if market_errors:
        return {"action": "abstain", "reason_codes": market_errors,
                "policy_id": POLICY_ID}
    wallet_errors = validate_wallet_intelligence_snapshot(
        wallet_intelligence_snapshot, mint=mint,
        observed_at_ms=decision_as_of_ms, observed_slot=observed_slot)
    if wallet_errors:
        return {"action": "abstain",
                "reason_codes": ["wallet_intelligence_snapshot_invalid", *wallet_errors],
                "policy_id": POLICY_ID}

    regime = infer_regimes(causal_z_features or {})
    families = classify_entry_families(
        market_snapshot=market_snapshot,
        wallet_snapshot=wallet_intelligence_snapshot,
        causal_z_features=causal_z_features or {},
        supplemental_evidence=entry_family_evidence,
    )
    passed = [name for name, row in families.items() if row["status"] == "pass"]
    unknown = [name for name, row in families.items() if row["status"] == "unknown"]
    if regime.get("state") == "unknown":
        return {"action": "abstain", "reason_codes": ["market_regime_unknown"],
                "regime": regime, "entry_families": families, "policy_id": POLICY_ID}
    if not passed:
        action = "abstain" if unknown else "monitor"
        return {"action": action,
                "reason_codes": ["no_entry_family_confirmed"],
                "regime": regime, "entry_families": families,
                "policy_id": POLICY_ID}

    # The existing evidence gate is authoritative. Its estimator registry is
    # intentionally empty until an independent holdout is reviewed and approved.
    decision = evaluate_selective_entry(
        market_snapshot=market_snapshot,
        wallet_intelligence_snapshot=wallet_intelligence_snapshot,
        security_evidence=security_evidence,
        execution_evidence=execution_evidence,
        portfolio_evidence=portfolio_evidence,
        regime_state=regime["state"],
        mint=mint, decision_as_of_ms=decision_as_of_ms,
        observed_slot=observed_slot, minimum_volume_usd=minimum_volume_usd,
        utility_evidence=utility_evidence,
        minimum_holdout_mints=minimum_holdout_mints,
        min_market_cap_usd=min_market_cap_usd,
        max_market_cap_usd=max_market_cap_usd,
        max_entry_age_ms=max_entry_age_ms,
    )
    decision.update({
        "policy_id": POLICY_ID,
        "regime": regime,
        "entry_families": families,
        "eligible_entry_families": passed,
        "unresolved_entry_families": unknown,
    })
    return decision


def evaluate_flow_exhaustion(*, evidence, mint, position_id,
                             decision_as_of_ms, observed_slot):
    """Return a causal exit candidate from the frozen five-event flow rule.

    This emits a research trigger, not a fill. Exact event order, creator
    attribution, post-entry location and a fresh quote are mandatory.
    """
    errors = []
    if not isinstance(evidence, dict):
        return {"status": "abstain", "reason_codes": ["flow_exit_evidence_missing"]}
    if evidence.get("schema_version") != FLOW_EXIT_SCHEMA:
        errors.append("flow_exit_schema_invalid")
    if evidence.get("mint") != mint or evidence.get("position_id") != position_id:
        errors.append("flow_exit_position_binding_mismatch")
    if evidence.get("as_of_ms") != decision_as_of_ms:
        errors.append("flow_exit_not_current_as_of")
    slot = evidence.get("as_of_slot")
    if (not isinstance(slot, int) or isinstance(slot, bool)):
        errors.append("flow_exit_slot_invalid")
    elif slot != observed_slot:
        # Exit-flow evidence must be from the exact decision position. A
        # prior slot is stale and a later slot is lookahead.
        errors.append("flow_exit_slot_mismatch")
    for field in ("chain_component_id", "entry_chain_component_id"):
        if not isinstance(evidence.get(field), str) or not evidence[field]:
            errors.append(field + "_missing")
    for field in ("chain_position", "entry_chain_position"):
        value = evidence.get(field)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            errors.append(field + "_invalid")
    if (evidence.get("chain_component_id") != evidence.get("entry_chain_component_id")):
        errors.append("flow_exit_chain_component_mismatch")
    if (isinstance(evidence.get("chain_position"), int)
            and isinstance(evidence.get("entry_chain_position"), int)
            and evidence["chain_position"] <= evidence["entry_chain_position"]):
        errors.append("flow_exit_not_after_entry")
    if evidence.get("window_event_count") != 5:
        errors.append("flow_exit_requires_exact_five_external_events")
    sell_count = evidence.get("window_external_sell_count")
    if (not isinstance(sell_count, int) or isinstance(sell_count, bool)
            or sell_count < 0 or sell_count > 5):
        errors.append("flow_exit_external_sell_count_invalid")
    elif sell_count < MIN_EXIT_EXTERNAL_SELLS:
        errors.append("flow_exit_requires_two_external_sells")
    if evidence.get("event_order_verified") is not True:
        errors.append("flow_exit_event_order_unverified")
    if evidence.get("creator_attribution_complete") is not True:
        errors.append("flow_exit_creator_attribution_incomplete")
    if evidence.get("reserve_chain_continuity") is not True:
        errors.append("flow_exit_reserve_chain_discontinuous")
    net_flow = evidence.get("external_net_sol_flow_lamports")
    if not isinstance(net_flow, int) or isinstance(net_flow, bool):
        errors.append("flow_exit_net_flow_invalid")
    manifest = evidence.get("source_manifest_sha256")
    if (not isinstance(manifest, str) or len(manifest) != 64
            or any(c not in "0123456789abcdef" for c in manifest)):
        errors.append("flow_exit_manifest_invalid")
    if errors:
        return {"status": "abstain", "reason_codes": errors}
    if net_flow > 0:
        return {"status": "hold_candidate",
                "reason_codes": ["five_event_external_net_flow_still_positive"]}
    return {"status": "exit_candidate",
            "reason_codes": ["five_event_external_net_flow_non_positive",
                             "two_or_more_external_sells_confirmed"],
            "net_flow_lamports": net_flow,
            "external_sell_count": sell_count,
            "note": "Trigger only; requires a fresh position-bound sell quote and separate fill evidence."}


def evaluate_integrated_exit(*, position_open, emergency_invalidation,
                             flow_exhaustion_evidence, exit_quote_evidence,
                             continuation_utility_evidence, mint, position_id,
                             decision_as_of_ms, observed_slot,
                             minimum_holdout_mints):
    """Combine structural/flow invalidation with the existing quote-bound exit gate."""
    if position_open is not True:
        return {"action": "no_position", "reason_codes": ["position_not_open"],
                "policy_id": POLICY_ID}
    flow = evaluate_flow_exhaustion(
        evidence=flow_exhaustion_evidence, mint=mint,
        position_id=position_id, decision_as_of_ms=decision_as_of_ms,
        observed_slot=observed_slot)
    quote = validate_exit_quote_evidence(
        exit_quote_evidence, mint=mint, position_id=position_id,
        decision_as_of_ms=decision_as_of_ms, observed_slot=observed_slot)
    if quote.get("status") != "pass":
        return {"action": "abstain",
                "reason_codes": ["fresh_position_bound_exit_quote_required",
                                 *quote.get("reason_codes", [])],
                "flow_exhaustion": flow, "policy_id": POLICY_ID}
    invalidated = emergency_invalidation is True or flow.get("status") == "exit_candidate"
    if invalidated:
        return {"action": "exit_candidate",
                "reason_codes": (["verified_emergency_invalidation"]
                                 if emergency_invalidation is True
                                 else flow["reason_codes"]),
                "exit_quote_id": quote["quote_id"],
                "exit_now_net_value": quote["exit_now_net_value"],
                "flow_exhaustion": flow,
                "policy_id": POLICY_ID,
                "note": "No fill is assumed. A supported successor quote/fill event must confirm the close."}
    # Non-emergency continuation comparison remains behind independent approval.
    from analysis.dynamic_strategy_evidence_gate import evaluate_exit_with_evidence
    result = evaluate_exit_with_evidence(
        utility_evidence=continuation_utility_evidence,
        decision_as_of_ms=decision_as_of_ms,
        minimum_holdout_mints=minimum_holdout_mints,
        mint=mint, position_id=position_id, observed_slot=observed_slot,
        exit_quote_evidence=exit_quote_evidence,
        position_open=True, emergency_invalidation=False,
    )
    result["flow_exhaustion"] = flow
    result["policy_id"] = POLICY_ID
    return result
