"""Explicit, auditable net-utility arithmetic for strategy research.

All return/impact/slippage/delay/uncertainty inputs are basis points of the
hypothetical entry stake. Network fees are round-trip lamports. No defaults,
market forecasts, quote generation, or execution assumptions are supplied.
"""
import math


LAMPORT_FIELDS = ("network_fee_entry_lamports", "network_fee_exit_lamports", "stake_lamports")
MAX_U64 = (1 << 64) - 1


REQUIRED = (
    "expected_gross_edge_bps",
    "protocol_fee_bps",
    "creator_fee_bps",
    "entry_impact_bps",
    "exit_impact_bps",
    "entry_slippage_bps",
    "exit_slippage_bps",
    "delay_adverse_bps",
    "uncertainty_sd_bps",
    "network_fee_entry_lamports",
    "network_fee_exit_lamports",
    "stake_lamports",
)


def _finite(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def estimate_entry_net_utility(inputs, confidence_multiplier=1.645):
    """Return conservative net utility in bps, or abstain with missing-input reasons.

    The confidence multiplier is explicit and versionable. The default 1.645
    represents a one-sided 95% normal approximation only if the supplied
    uncertainty is a calibrated standard deviation; it is not calibration.
    """
    if not isinstance(inputs, dict):
        return {"status": "abstain", "reason_codes": ["utility_inputs_missing"]}
    missing = [key for key in REQUIRED if key not in inputs]
    invalid_numeric = [key for key in REQUIRED
                       if key in inputs and not _finite(inputs[key])]
    if not _finite(confidence_multiplier) or confidence_multiplier < 0:
        return {"status": "abstain", "reason_codes": ["confidence_multiplier_invalid"]}
    if missing:
        return {"status": "abstain", "reason_codes": ["utility_inputs_incomplete"],
                "missing_fields": missing}
    if invalid_numeric:
        return {"status": "abstain", "reason_codes": ["utility_input_invalid_type_or_non_finite"],
                "invalid_fields": invalid_numeric}
    invalid_lamports = [
        key for key in LAMPORT_FIELDS
        if type(inputs[key]) is not int
        or inputs[key] < (1 if key == "stake_lamports" else 0)
        or inputs[key] > MAX_U64
    ]
    nonnegative = [key for key in REQUIRED
                  if key not in {"expected_gross_edge_bps", *LAMPORT_FIELDS}]
    invalid = [key for key in nonnegative if inputs[key] < 0]
    if invalid_lamports or invalid:
        return {"status": "abstain", "reason_codes": ["utility_input_out_of_range"],
                "invalid_fields": invalid + invalid_lamports}

    stake = inputs["stake_lamports"]
    network_fee_bps = (
        float(inputs["network_fee_entry_lamports"])
        + float(inputs["network_fee_exit_lamports"])
    ) / stake * 10_000.0
    costs = {
        "protocol_fee_bps": float(inputs["protocol_fee_bps"]),
        "creator_fee_bps": float(inputs["creator_fee_bps"]),
        "entry_impact_bps": float(inputs["entry_impact_bps"]),
        "exit_impact_bps": float(inputs["exit_impact_bps"]),
        "entry_slippage_bps": float(inputs["entry_slippage_bps"]),
        "exit_slippage_bps": float(inputs["exit_slippage_bps"]),
        "delay_adverse_bps": float(inputs["delay_adverse_bps"]),
        "network_fee_bps": network_fee_bps,
    }
    total_cost_bps = sum(costs.values())
    uncertainty_penalty_bps = float(confidence_multiplier) * float(inputs["uncertainty_sd_bps"])
    gross = float(inputs["expected_gross_edge_bps"])
    net_mean = gross - total_cost_bps
    lower_bound = net_mean - uncertainty_penalty_bps
    return {
        "status": "pass",
        "expected_gross_edge_bps": gross,
        "costs_bps": costs,
        "total_cost_bps": total_cost_bps,
        "net_mean_bps": net_mean,
        "uncertainty_sd_bps": float(inputs["uncertainty_sd_bps"]),
        "confidence_multiplier": float(confidence_multiplier),
        "uncertainty_penalty_bps": uncertainty_penalty_bps,
        "net_utility_lcb_bps": lower_bound,
        "net_utility_lcb_return": lower_bound / 10_000.0,
        "assumption": "Conservative arithmetic only; gross-edge and uncertainty calibration are external and unverified.",
    }
