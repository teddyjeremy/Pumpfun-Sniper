"""Point-in-time market/launch snapshot validation and selective candidate screen.

The screen is not an entry signal. It enforces launch-age, market-cap and volume
eligibility before the separate calibrated net-utility gate is considered.
"""
import math
import re

MARKET_STATE_SCHEMA = "pumpfun-market-state-v1"
SOL_MINT = "So11111111111111111111111111111111111111112"
DEFAULT_MIN_MARKET_CAP_USD = 5_000.0
DEFAULT_MAX_MARKET_CAP_USD = 10_000.0
DEFAULT_MAX_ENTRY_AGE_MS = 300_000

_NUMERIC_NONNEGATIVE = {
    "market_cap_usd", "volume_since_launch_usd", "volume_last_30s_usd",
}
_RAW_AMOUNTS = {"quote_reserve_raw", "token_reserve_raw"}
_SIGNED_INTEGER = {
    "external_net_sol_flow_lamports",
    "recent_5_external_net_sol_flow_lamports",
    "creator_net_sell_lamports",
}
_FINITE = {
    "normalized_external_net_sol_flow",
    "normalized_recent_5_net_flow",
    "price_change_30s",
    "realized_volatility_30s",
}
_COUNTS = {
    "recent_5_buy_count", "recent_5_sell_count", "unique_external_buyers",
}
_SHARES = {"top_buyer_share", "curve_progress"}
_REQUIRED = _NUMERIC_NONNEGATIVE | _RAW_AMOUNTS | _SIGNED_INTEGER | _FINITE | _COUNTS | _SHARES
_SOL_ONLY = {
    "external_net_sol_flow_lamports",
    "recent_5_external_net_sol_flow_lamports",
    "creator_net_sell_lamports",
    "normalized_external_net_sol_flow",
    "normalized_recent_5_net_flow",
}
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _uint(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_market_state_snapshot(snapshot, *, mint, decision_as_of_ms,
                                    observed_slot):
    errors = []
    if not isinstance(snapshot, dict):
        return ["market_state_snapshot_invalid"]
    if snapshot.get("schema_version") != MARKET_STATE_SCHEMA:
        errors.append("market_state_schema_invalid")
    if snapshot.get("mint") != mint:
        errors.append("market_state_mint_mismatch")
    for field in ("launch_time_ms", "as_of_ms", "as_of_slot", "quote_asset_decimals"):
        if not _uint(snapshot.get(field)):
            errors.append("market_state_" + field + "_invalid")
    if (_uint(snapshot.get("launch_time_ms")) and _uint(snapshot.get("as_of_ms"))
            and snapshot["launch_time_ms"] > snapshot["as_of_ms"]):
        errors.append("market_state_launch_time_after_snapshot")
    if snapshot.get("as_of_ms") != decision_as_of_ms:
        errors.append("market_state_not_current_as_of")
    if (_uint(snapshot.get("as_of_slot")) and _uint(observed_slot)
            and snapshot["as_of_slot"] > observed_slot):
        errors.append("market_state_slot_after_decision")
    quote_mint = snapshot.get("quote_asset_mint")
    if not isinstance(quote_mint, str) or not quote_mint.strip():
        errors.append("market_state_quote_asset_missing")
    decimals = snapshot.get("quote_asset_decimals")
    if _uint(decimals) and decimals > 18:
        errors.append("market_state_quote_decimals_invalid")
    if quote_mint == SOL_MINT and snapshot.get("quote_asset_decimals") != 9:
        errors.append("sol_quote_decimals_must_be_nine")
    for field in ("source_manifest_sha256",):
        value = snapshot.get(field)
        if not isinstance(value, str) or not _SHA256.fullmatch(value):
            errors.append("market_state_" + field + "_invalid")
    features = snapshot.get("features")
    coverage = snapshot.get("coverage")
    if not isinstance(features, dict):
        errors.append("market_state_features_invalid")
        features = {}
    if not isinstance(coverage, dict):
        errors.append("market_state_coverage_invalid")
        coverage = {}
    for name in sorted(_REQUIRED):
        if name not in features or name not in coverage:
            errors.append("market_feature_or_coverage_missing:" + name)
            continue
        value = features[name]
        status = coverage[name]
        if status not in ("complete", "partial", "unknown"):
            errors.append("market_feature_coverage_status_invalid:" + name)
            continue
        if status != "complete":
            if value is not None:
                errors.append("unverified_market_feature_must_be_null:" + name)
            continue
        if name in _NUMERIC_NONNEGATIVE:
            if not _finite(value) or float(value) < 0:
                errors.append("market_feature_nonnegative_invalid:" + name)
        elif name in _RAW_AMOUNTS:
            invalid_raw = (not isinstance(value, str) or not value.isascii()
                           or not value.isdigit()
                           or (len(value) > 1 and value.startswith("0")))
            if not invalid_raw:
                invalid_raw = (len(value) > 20 or
                               (len(value) == 20 and value > "18446744073709551615"))
            if invalid_raw:
                errors.append("market_feature_raw_amount_invalid:" + name)
        elif name in _SIGNED_INTEGER:
            if not isinstance(value, int) or isinstance(value, bool):
                errors.append("market_feature_integer_invalid:" + name)
        elif name in _FINITE:
            if not _finite(value):
                errors.append("market_feature_numeric_invalid:" + name)
        elif name in _COUNTS:
            if not _uint(value):
                errors.append("market_feature_count_invalid:" + name)
        elif name in _SHARES:
            if not _finite(value) or not 0.0 <= float(value) <= 1.0:
                errors.append("market_feature_share_invalid:" + name)
        if (quote_mint != SOL_MINT and name in _SOL_ONLY
                and (status == "complete" or value is not None)):
            errors.append("non_sol_quote_cannot_populate_sol_feature:" + name)
    usd_features_complete = any(
        coverage.get(name) == "complete"
        for name in ("market_cap_usd", "volume_since_launch_usd", "volume_last_30s_usd")
    )
    if usd_features_complete:
        if not isinstance(snapshot.get("usd_conversion_source"), str) or not snapshot["usd_conversion_source"].strip():
            errors.append("usd_conversion_source_missing")
        if (not _uint(snapshot.get("usd_conversion_as_of_ms"))
                or snapshot["usd_conversion_as_of_ms"] > snapshot.get("as_of_ms", -1)):
            errors.append("usd_conversion_not_point_in_time")
    return errors


def screen_candidate(snapshot, *, mint, decision_as_of_ms, observed_slot,
                    minimum_volume_usd, min_market_cap_usd=DEFAULT_MIN_MARKET_CAP_USD,
                    max_market_cap_usd=DEFAULT_MAX_MARKET_CAP_USD,
                    max_entry_age_ms=DEFAULT_MAX_ENTRY_AGE_MS):
    """Return candidate/monitor/abstain; never authorizes a trade."""
    validation = validate_market_state_snapshot(
        snapshot, mint=mint, decision_as_of_ms=decision_as_of_ms,
        observed_slot=observed_slot)
    if validation:
        return {"action": "abstain", "reason_codes": validation}
    if (not _finite(minimum_volume_usd) or minimum_volume_usd < 0
            or not _finite(min_market_cap_usd) or min_market_cap_usd <= 0
            or not _finite(max_market_cap_usd) or max_market_cap_usd <= min_market_cap_usd
            or not _uint(max_entry_age_ms) or max_entry_age_ms == 0):
        return {"action": "abstain", "reason_codes": ["candidate_screen_configuration_invalid"]}
    age_ms = snapshot["as_of_ms"] - snapshot["launch_time_ms"]
    if age_ms > max_entry_age_ms:
        return {"action": "reject", "reason_codes": ["launch_older_than_entry_window"],
                "details": {"launch_age_ms": age_ms}}
    coverage = snapshot["coverage"]
    if (coverage.get("market_cap_usd") != "complete"
            or coverage.get("volume_since_launch_usd") != "complete"):
        return {"action": "abstain", "reason_codes": ["market_cap_or_volume_incomplete"]}
    market_cap = float(snapshot["features"]["market_cap_usd"])
    volume = float(snapshot["features"]["volume_since_launch_usd"])
    if not min_market_cap_usd <= market_cap <= max_market_cap_usd:
        return {"action": "monitor", "reason_codes": ["market_cap_outside_initial_screen"],
                "details": {"market_cap_usd": market_cap, "launch_age_ms": age_ms}}
    if volume < minimum_volume_usd:
        return {"action": "monitor", "reason_codes": ["volume_below_minimum"],
                "details": {"volume_since_launch_usd": volume, "launch_age_ms": age_ms}}
    return {"action": "candidate", "reason_codes": ["initial_market_screen_passed"],
            "details": {"market_cap_usd": market_cap,
                        "volume_since_launch_usd": volume,
                        "launch_age_ms": age_ms}}
