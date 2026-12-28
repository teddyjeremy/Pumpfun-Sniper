"""Prior-session empirical gross-edge forecast calibration.

Research only. Deterministic and auditable; not an AI policy or online learner.
Consumes one independently constructed point-in-time example per decision.
Never treats unresolved outcomes as zero or trains on current/future sessions.
"""
import math
import statistics
from collections import defaultdict

SCHEMA_VERSION = "pumpfun-gross-edge-example-v1"


def _finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def validate_example(row):
    errors = []
    if not isinstance(row, dict):
        return ["row_not_object"]
    required = ("schema_version", "session_id", "session_index", "mint",
                "decision_id", "as_of_ms", "chain_component_id",
                "chain_position", "feature_schema_version", "stratum",
                "label_status", "label_available_session_index")
    for key in required:
        if key not in row:
            errors.append(key + "_missing")
    if row.get("schema_version") != SCHEMA_VERSION:
        errors.append("schema_version_invalid")
    for key in ("session_index", "as_of_ms", "chain_position",
                "feature_schema_version", "label_available_session_index"):
        value = row.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            errors.append(key + "_invalid")
    for key in ("session_id", "mint", "decision_id", "chain_component_id", "stratum"):
        if not isinstance(row.get(key), str) or not row.get(key):
            errors.append(key + "_invalid")
    if row.get("feature_schema_version") != 2:
        errors.append("unsupported_feature_schema")
    status = row.get("label_status")
    if status not in {"resolved", "unresolved"}:
        errors.append("label_status_invalid")
    if status == "resolved":
        if not _finite(row.get("gross_edge_bps")):
            errors.append("resolved_gross_edge_missing_or_nonfinite")
        if row.get("label_available_session_index", -1) <= row.get("session_index", -1):
            errors.append("label_not_available_after_decision_session")
    elif status == "unresolved" and row.get("gross_edge_bps") is not None:
        errors.append("unresolved_label_must_not_have_value")
    return errors


def _quantile(values, probability):
    ordered = sorted(values)
    if not ordered:
        return None
    index = max(0, min(len(ordered) - 1,
                       math.ceil(probability * len(ordered)) - 1))
    return ordered[index]


def fit_prior_strata(examples, decision_session_index, min_samples=30):
    """Fit empirical distributions using resolved labels from strictly prior sessions."""
    if not isinstance(decision_session_index, int) or decision_session_index < 0:
        raise ValueError("decision_session_index must be a non-negative integer")
    if min_samples < 2:
        raise ValueError("min_samples must be at least 2")
    groups = defaultdict(list)
    unresolved_by_stratum = defaultdict(int)
    rejected = 0
    for row in examples:
        if validate_example(row):
            rejected += 1
            continue
        if row["session_index"] >= decision_session_index:
            continue
        if row["label_available_session_index"] >= decision_session_index:
            continue
        if row["label_status"] == "unresolved":
            unresolved_by_stratum[row["stratum"]] += 1
        else:
            groups[row["stratum"]].append(float(row["gross_edge_bps"]))
    fitted = {}
    for stratum, values in groups.items():
        if len(values) < min_samples:
            continue
        fitted[stratum] = {
            "sample_count": len(values),
            "mean_gross_edge_bps": statistics.mean(values),
            "median_gross_edge_bps": statistics.median(values),
            "p10_gross_edge_bps": _quantile(values, 0.10),
            "p90_gross_edge_bps": _quantile(values, 0.90),
            "predictive_sd_bps": statistics.pstdev(values),
            "unresolved_prior_count": unresolved_by_stratum[stratum],
        }
    return {
        "status": "pass" if fitted else "abstain",
        "decision_session_index": decision_session_index,
        "strata": fitted,
        "coverage": {
            "prior_resolved_labels": sum(len(v) for v in groups.values()),
            "prior_unresolved_labels": sum(unresolved_by_stratum.values()),
            "eligible_strata": len(fitted),
            "insufficient_strata": sum(
                1 for values in groups.values() if len(values) < min_samples),
            "invalid_examples": rejected,
        },
        "limitations": [
            "Strata must come from a separately versioned deterministic feature mapper.",
            "Predictive dispersion is not a calibrated confidence interval.",
            "No global fallback is used when a stratum is sparse.",
            "The upstream label builder must use executable connected reserve-chain marks and separate gross return from all costs.",
        ],
    }


def forecast_one(row, fitted):
    errors = validate_example(row)
    if errors:
        return {"status": "abstain", "reason": "invalid_example", "errors": errors}
    if row["label_status"] != "unresolved":
        return {"status": "abstain", "reason": "prediction_row_contains_outcome_label"}
    if row["session_index"] != fitted.get("decision_session_index"):
        return {"status": "abstain", "reason": "forecast_session_mismatch"}
    stats = fitted.get("strata", {}).get(row["stratum"])
    if not stats:
        return {"status": "abstain", "reason": "prior_stratum_insufficient"}
    return {
        "status": "diagnostic_only",
        "stratum": row["stratum"],
        "prior_sample_count": stats["sample_count"],
        "expected_gross_edge_bps": stats["mean_gross_edge_bps"],
        "median_gross_edge_bps": stats["median_gross_edge_bps"],
        "gross_edge_p10_bps": stats["p10_gross_edge_bps"],
        "gross_edge_p90_bps": stats["p90_gross_edge_bps"],
        "predictive_sd_bps": stats["predictive_sd_bps"],
        "uncertainty_calibrated": False,
        "reason": "empirical_prior_distribution_not_yet_holdout_calibrated",
    }


def walk_forward_evaluate(examples, min_samples=30):
    """Evaluate each session only against labels available from earlier sessions."""
    by_session = defaultdict(list)
    for row in examples:
        if not validate_example(row):
            by_session[row["session_index"]].append(row)
    reports = []
    for session_index in sorted(by_session):
        fitted = fit_prior_strata(examples, session_index, min_samples=min_samples)
        resolved_predictions = []
        unresolved_predictions = 0
        abstentions = 0
        for row in by_session[session_index]:
            if row["label_status"] == "unresolved":
                unresolved_predictions += 1
                prediction = forecast_one(row, fitted)
            else:
                prediction_row = dict(row)
                prediction_row["label_status"] = "unresolved"
                prediction_row["gross_edge_bps"] = None
                prediction = forecast_one(prediction_row, fitted)
                if prediction.get("status") == "diagnostic_only":
                    resolved_predictions.append((prediction, float(row["gross_edge_bps"])))
            if prediction.get("status") == "abstain":
                abstentions += 1
        errors = [abs(p["expected_gross_edge_bps"] - actual)
                  for p, actual in resolved_predictions]
        covered = [p["gross_edge_p10_bps"] <= actual <= p["gross_edge_p90_bps"]
                   for p, actual in resolved_predictions]
        reports.append({
            "session_index": session_index,
            "prior_fit_coverage": fitted["coverage"],
            "resolved_evaluated": len(resolved_predictions),
            "unresolved_kept_separate": unresolved_predictions,
            "abstentions": abstentions,
            "mae_bps": statistics.mean(errors) if errors else None,
            "empirical_p10_p90_coverage": sum(covered) / len(covered) if covered else None,
            "forecast_status": "diagnostic_only",
        })
    return {
        "protocol": "strict_prior_session_empirical_strata_v1",
        "sessions": reports,
        "limitations": [
            "Session-level prior-only fitting is deliberately conservative.",
            "Current-session labels are never used to fit current-session forecasts.",
            "Unresolved examples are counted separately and never assigned zero.",
            "A positive forecast is not an entry instruction and is not net of execution costs.",
        ],
    }
