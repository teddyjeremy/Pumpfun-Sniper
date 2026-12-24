"""Interpretable regime experts and evidence-backed policy estimates.

Feature inputs are causal robust z-scores from the sequential pipeline. This
module deliberately contains no fitted coefficients or claimed profitable
thresholds: expert weights are transparent priors to be calibrated walk-forward.
Research / paper simulation only.
"""
from math import sqrt
from analysis.dynamic_regime_adaptation import RegimeGate, mixture_utility

# Positive weights indicate evidence for a regime; negative weights oppose it.
# These are structural hypotheses, not learned coefficients.
EXPERT_WEIGHTS = {
    "coordinated_accumulation": {
        "same_slot_buyer_breadth": 1.3, "wallet_recurrence": 1.1,
        "buy_acceleration": 0.7, "net_buy_depth": 0.5,
        "top_buyer_share": -0.4, "sell_depth": -0.8,
    },
    "organic_expansion": {
        "unique_buyer_rate": 1.2, "effective_buyers": 1.0,
        "net_buy_depth": 0.8, "buy_acceleration": 0.5,
        "top_buyer_share": -0.8, "creator_net_sell": -1.0,
        "sell_depth": -0.7,
    },
    "whale_impulse": {
        "top_buyer_share": 1.2, "largest_buy_depth": 1.2,
        "net_buy_depth": 0.6, "price_impact": 0.7,
        "effective_buyers": -0.5,
    },
    "second_wave": {
        "late_net_flow": 1.2, "buy_acceleration": 1.0,
        "unique_buyer_rate": 0.5, "price_reclaim": 0.8,
        "sell_depth": -0.5,
    },
    "exhaustion": {
        "sell_acceleration": 1.2, "buy_flow_decay": 1.0,
        "sell_depth": 0.9, "negative_net_flow": 0.8,
        "creator_net_sell": 0.8,
    },
    "distribution": {
        "sell_depth": 1.2, "creator_net_sell": 1.2,
        "top_buyer_share": 0.7, "buy_flow_decay": 0.7,
        "unique_buyer_rate": -0.4,
    },
}

def score_regimes(z_features, weights=None):
    """Return linear regime logits and per-regime observed feature coverage."""
    weights = weights or EXPERT_WEIGHTS
    logits, coverage = {}, {}
    for regime, coefficients in weights.items():
        present = [k for k in coefficients if k in z_features and z_features[k] is not None]
        total_abs = sum(abs(v) for v in coefficients.values()) or 1.0
        observed_abs = sum(abs(coefficients[k]) for k in present)
        # Missing features contribute zero, never an invented favorable value.
        logits[regime] = sum(coefficients[k] * float(z_features[k]) for k in present)
        coverage[regime] = observed_abs / total_abs
    return logits, coverage

def infer_regimes(z_features, gate=None, weights=None, min_coverage=0.55):
    """Infer soft regime probabilities; abstain if evidence coverage is poor."""
    logits, coverage = score_regimes(z_features, weights)
    gate = gate or RegimeGate()
    result = gate.predict(logits)
    best_coverage = max(coverage.values(), default=0.0)
    if best_coverage < min_coverage:
        result["state"] = "unknown"
    result["feature_coverage"] = coverage
    result["max_feature_coverage"] = best_coverage
    result["logits"] = logits
    return result

class RegimeOutcomeLedger:
    """Beta-binomial TP/SL evidence by regime; unresolved labels stay separate.

    TP/SL probabilities are smoothed toward a neutral prior. Until a regime has
    enough resolved observations, it is marked uncalibrated and receives no
    positive expected edge. Time exits are tracked separately, not relabelled.
    """
    def __init__(self, prior_tp=1.0, prior_sl=1.0, min_resolved=20):
        self.prior_tp = float(prior_tp)
        self.prior_sl = float(prior_sl)
        self.min_resolved = int(min_resolved)
        self.rows = {}

    def _row(self, regime):
        return self.rows.setdefault(regime, {"tp": 0, "sl": 0, "time": 0, "unresolved": 0})

    def record(self, regime, outcome):
        if outcome not in {"tp", "sl", "time", "unresolved"}:
            raise ValueError("outcome must be tp, sl, time, or unresolved")
        self._row(regime)[outcome] += 1

    def estimate(self, regime, tp_gain, sl_loss, round_trip_cost=0.0,
                 gap_risk_penalty=None):
        row = self._row(regime)
        resolved = row["tp"] + row["sl"]
        a = self.prior_tp + row["tp"]
        b = self.prior_sl + row["sl"]
        p_tp = a / (a + b)
        p_sl = b / (a + b)
        calibrated = resolved >= self.min_resolved

        # Unresolved/time paths are execution uncertainty, not realised losses.
        nonbinary = row["unresolved"] + row["time"]
        observed = resolved + nonbinary
        gap_a = 1.0 + nonbinary
        gap_b = 1.0 + resolved
        p_gap = gap_a / (gap_a + gap_b)
        sd_gap = sqrt(gap_a * gap_b / (((gap_a + gap_b) ** 2) * (gap_a + gap_b + 1)))

        gap_penalty = float(sl_loss if gap_risk_penalty is None else gap_risk_penalty)
        conditional_mean = p_tp * float(tp_gain) - p_sl * float(sl_loss)
        mean = (1.0 - p_gap) * conditional_mean - p_gap * gap_penalty - float(round_trip_cost)
        sd_p = sqrt(a*b / (((a+b)**2) * (a+b+1)))
        uncertainty = (
            (1.0 - p_gap) * sd_p * (abs(float(tp_gain)) + abs(float(sl_loss)))
            + sd_gap * (abs(conditional_mean) + gap_penalty)
        )
        if not calibrated:
            mean = min(0.0, mean)
            uncertainty = max(uncertainty, abs(float(tp_gain)) + abs(float(sl_loss)) * 0.5)
        return {
            "mean": mean, "sd": uncertainty, "p_tp": p_tp, "p_sl": p_sl,
            "p_unresolved_path": p_gap, "gap_risk_penalty": gap_penalty,
            "resolved": resolved, "time_exits": row["time"],
            "unresolved": row["unresolved"], "observed_outcomes": observed,
            "calibrated": calibrated,
        }

def policy_decision(regime_result, ledger, tp_gain, sl_loss,
                    round_trip_cost=0.0, uncertainty_penalty=1.5,
                    minimum_utility=0.0, gap_risk_penalty=None):
    """Combine regime probabilities and learned expert outcomes into abstention."""
    probs = regime_result.get("probabilities", {})
    estimates = {
        regime: ledger.estimate(regime, tp_gain, sl_loss, round_trip_cost, gap_risk_penalty)
        for regime in probs
    }
    mix = mixture_utility(probs, estimates, uncertainty_penalty)
    eligible = regime_result.get("state") != "unknown"
    take = eligible and mix["lower_confidence_utility"] > float(minimum_utility)
    return {
        **mix, "decision": "paper_candidate" if take else "abstain",
        "regime": regime_result.get("state", "unknown"),
        "expert_estimates": estimates,
    }
