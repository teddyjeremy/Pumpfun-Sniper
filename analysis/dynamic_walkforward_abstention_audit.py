#!/usr/bin/env python3
"""Explain abstentions in a dynamic walk-forward artifact.

This is a diagnostic only: it does not alter policy thresholds, labels, or
candidate decisions. It separates regime-gate abstentions from negative
conservative utility among otherwise known regimes.
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def classify(row, min_utility=0.0, unknown_below=0.45, entropy_limit=1.45,
             min_feature_coverage=0.55):
    if row.get("decision") == "paper_candidate":
        return "paper_candidate"
    if row.get("regime") == "unknown":
        probs = row.get("probabilities") or {}
        confidence = max((float(v) for v in probs.values()), default=0.0)
        entropy = float(row.get("entropy") or 0.0)
        coverage = float(row.get("max_feature_coverage") or 0.0)
        if confidence < unknown_below:
            return "unknown_low_confidence"
        if entropy > entropy_limit:
            return "unknown_high_entropy"
        if coverage < min_feature_coverage:
            return "unknown_feature_coverage"
        return "unknown_other"
    utility = row.get("lower_confidence_utility")
    if utility is None:
        return "missing_utility"
    if float(utility) <= float(min_utility):
        return "known_regime_nonpositive_utility"
    return "other_abstention"


def quantiles(values):
    if not values:
        return None
    xs = sorted(float(v) for v in values)
    def at(q):
        pos = (len(xs) - 1) * q
        lo = int(pos)
        hi = min(lo + 1, len(xs) - 1)
        frac = pos - lo
        return xs[lo] * (1 - frac) + xs[hi] * frac
    return {"min": xs[0], "p10": at(0.10), "median": at(0.50),
            "p90": at(0.90), "max": xs[-1]}


def audit(payload, min_utility=0.0):
    predictions = payload.get("predictions")
    if not isinstance(predictions, list):
        raise ValueError("input must contain a predictions array")

    overall = Counter()
    by_session = defaultdict(Counter)
    by_regime = defaultdict(Counter)
    utility_by_regime = defaultdict(list)
    coverage_values = []
    for row in predictions:
        reason = classify(row, min_utility=min_utility)
        session = str(row.get("session_id", "unknown"))
        regime = str(row.get("regime", "unknown"))
        overall[reason] += 1
        by_session[session][reason] += 1
        by_regime[regime][reason] += 1
        value = row.get("lower_confidence_utility")
        if value is not None and regime != "unknown":
            utility_by_regime[regime].append(value)
        coverage = row.get("max_feature_coverage")
        if coverage is not None:
            coverage_values.append(coverage)

    total = len(predictions)
    abstentions = total - overall["paper_candidate"]
    return {
        "diagnostic_only": True,
        "protocol": payload.get("protocol"),
        "prediction_count": total,
        "abstention_count": abstentions,
        "paper_candidate_count": overall["paper_candidate"],
        "abstention_reasons": dict(sorted(overall.items())),
        "abstention_reason_pct": {
            key: (value / abstentions * 100 if abstentions else 0.0)
            for key, value in sorted(overall.items()) if key != "paper_candidate"
        },
        "known_regime_lower_confidence_utility": {
            regime: quantiles(values)
            for regime, values in sorted(utility_by_regime.items())
        },
        "feature_coverage": quantiles(coverage_values),
        "by_session": {
            key: dict(sorted(value.items()))
            for key, value in sorted(by_session.items())
        },
        "by_regime": {
            key: dict(sorted(value.items()))
            for key, value in sorted(by_regime.items())
        },
        "source_expert_ledger": payload.get("expert_ledger", {}),
        "interpretation": [
            "Unknown-regime rows are blocked by the regime gate, not by utility.",
            "Known-regime rows with non-positive lower-confidence utility are blocked by the utility gate.",
            "This report describes the existing policy and does not recommend relaxing either gate.",
            "Repeated snapshots from one launch are not independent trades or samples.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="dynamic-walkforward JSON artifact")
    parser.add_argument("--output", required=True)
    parser.add_argument("--min-utility", type=float, default=0.0)
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    result = audit(payload, min_utility=args.min_utility)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "prediction_count", "abstention_count", "paper_candidate_count",
        "abstention_reasons", "feature_coverage"
    )}, indent=2))


if __name__ == "__main__":
    main()
