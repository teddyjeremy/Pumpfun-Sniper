"""Exploratory prior-only gross-edge forecast research.

Labels are gross constant-product reserve-mark returns at the frozen selective
flow-exhaustion exit. The model uses only causal entry-state market features.
It is intentionally uncalibrated and cannot authorize entries. No RPC or live
execution is performed.
"""
import argparse
import json
import math
import statistics
from pathlib import Path

FEATURES = (
    "external_net_reserve_ratio",
    "external_buy_reserve_ratio",
    "external_sell_reserve_ratio",
    "unique_external_buyers",
    "top_buyer_share",
    "recent_5_net_reserve_ratio",
    "recent_5_buy_count",
    "recent_5_sell_count",
    "creator_net_sell_reserve_ratio",
    "reserve_spot_price_change",
    "chain_events_seen",
)
MIN_TRAINING_MINTS = 20
MAX_NEIGHBORS = 20


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def quantile(values, probability):
    values = sorted(values)
    if not values:
        return None
    index = (len(values) - 1) * probability
    low = math.floor(index)
    high = math.ceil(index)
    if low == high:
        return float(values[low])
    return float(values[low] + (values[high] - values[low]) * (index - low))


def rank(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        average = (start + end - 1) / 2.0
        for index in order[start:end]:
            ranks[index] = average
        start = end
    return ranks


def spearman(left, right):
    if len(left) < 2 or len(left) != len(right):
        return None
    a, b = rank(left), rank(right)
    mean_a, mean_b = statistics.mean(a), statistics.mean(b)
    numerator = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
    denom_a = math.sqrt(sum((x - mean_a) ** 2 for x in a))
    denom_b = math.sqrt(sum((y - mean_b) ** 2 for y in b))
    return numerator / (denom_a * denom_b) if denom_a and denom_b else None


def _feature_vector(decision):
    raw = decision.get("features") or {}
    reserves = decision.get("entry_state_post_reserves") or []
    if len(reserves) != 2:
        return None
    reserve_sol = reserves[0] / 1_000_000_000
    if not finite(reserve_sol) or reserve_sol <= 0:
        return None
    external_net = raw.get("external_net_sol")
    external_buy = raw.get("external_buy_sol")
    external_sell = raw.get("external_sell_sol")
    recent_net = raw.get("recent_5_event_external_net_sol")
    creator_net_sell = raw.get("launch_creator_net_sell_sol")
    values = {
        "external_net_reserve_ratio": external_net / reserve_sol if finite(external_net) else None,
        "external_buy_reserve_ratio": external_buy / reserve_sol if finite(external_buy) else None,
        "external_sell_reserve_ratio": external_sell / reserve_sol if finite(external_sell) else None,
        "unique_external_buyers": raw.get("unique_external_buyers"),
        "top_buyer_share": raw.get("top_buyer_share"),
        "recent_5_net_reserve_ratio": recent_net / reserve_sol if finite(recent_net) else None,
        "recent_5_buy_count": raw.get("recent_5_event_external_buy_count"),
        "recent_5_sell_count": raw.get("recent_5_event_external_sell_count"),
        "creator_net_sell_reserve_ratio": creator_net_sell / reserve_sol if finite(creator_net_sell) else None,
        "reserve_spot_price_change": raw.get("reserve_spot_price_change"),
        "chain_events_seen": raw.get("chain_events_seen"),
    }
    if any(not finite(values.get(name)) for name in FEATURES):
        return None
    return {name: float(values[name]) for name in FEATURES}


def _gross_return_bps(decision, state):
    tokens = decision.get("gross_entry_token_quote")
    stake = decision.get("stake_lamports")
    x = state.get("post_virtual_sol_reserves")
    y = state.get("post_virtual_token_reserves")
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in (tokens, stake, x, y)):
        return None
    if min(tokens, stake, x, y) <= 0:
        return None
    gross_out = tokens * x // (y + tokens)
    return (gross_out - stake) * 10_000.0 / stake


def build_label_rows(decisions_path, states_path, replay_path):
    decisions = {}
    for row in read_jsonl(decisions_path):
        if row.get("as_of_chain_position") == 1:
            decisions[row.get("decision_id")] = row
    states = {}
    for row in read_jsonl(states_path):
        states[(row.get("chain_component_id"), row.get("chain_position"))] = row

    rows = []
    coverage = {
        "replay_candidates": 0, "resolved_exit_labels": 0,
        "unresolved_or_censored_candidates": 0,
        "missing_entry_decision": 0, "missing_exit_state": 0,
        "missing_causal_features": 0,
    }
    seen_mints = set()
    for outcome in read_jsonl(replay_path):
        coverage["replay_candidates"] += 1
        mint = outcome.get("mint")
        if not mint or mint in seen_mints:
            raise ValueError("duplicate or missing mint in one-candidate-per-mint replay")
        seen_mints.add(mint)
        if outcome.get("dynamic_exit_status") != "resolved":
            coverage["unresolved_or_censored_candidates"] += 1
            continue
        decision = decisions.get(outcome.get("decision_id"))
        if not decision:
            coverage["missing_entry_decision"] += 1
            continue
        component = decision.get("as_of_chain_component_id")
        exit_position = outcome.get("exit_chain_position")
        state = states.get((component, exit_position))
        if not state:
            coverage["missing_exit_state"] += 1
            continue
        features = _feature_vector(decision)
        if features is None:
            coverage["missing_causal_features"] += 1
            continue
        target = _gross_return_bps(decision, state)
        if not finite(target):
            coverage["missing_exit_state"] += 1
            continue
        rows.append({
            "mint": mint,
            "decision_id": decision["decision_id"],
            "features": features,
            "target_gross_edge_bps": float(target),
            "exit_chain_position": exit_position,
            "states_to_exit": outcome.get("states_to_exit"),
        })
        coverage["resolved_exit_labels"] += 1
    return rows, coverage


class PriorOnlyGrossEdgeModel:
    """Robust-scaled kNN; each independent mint contributes one label."""

    def __init__(self, max_neighbors=MAX_NEIGHBORS, min_training_mints=MIN_TRAINING_MINTS):
        self.max_neighbors = max_neighbors
        self.min_training_mints = min_training_mints
        self.rows = []
        self.center = {}
        self.scale = {}

    def fit(self, rows):
        by_mint = {}
        for row in rows:
            mint = row.get("mint")
            features = row.get("features")
            target = row.get("target_gross_edge_bps")
            if (not isinstance(mint, str) or not mint or mint in by_mint
                    or not isinstance(features, dict) or not finite(target)
                    or any(not finite(features.get(name)) for name in FEATURES)):
                continue
            by_mint[mint] = {
                "mint": mint,
                "features": {name: float(features[name]) for name in FEATURES},
                "target": float(target),
            }
        self.rows = list(by_mint.values())
        for name in FEATURES:
            values = [row["features"][name] for row in self.rows]
            if not values:
                self.center[name], self.scale[name] = 0.0, 1.0
                continue
            center = statistics.median(values)
            spread = quantile(values, 0.75) - quantile(values, 0.25)
            self.center[name] = center
            self.scale[name] = spread if spread and spread > 0 else 1.0
        return self

    def predict(self, features):
        if (not isinstance(features, dict)
                or any(not finite(features.get(name)) for name in FEATURES)):
            return {"status": "abstain", "reason": "causal_features_incomplete"}
        if len(self.rows) < self.min_training_mints:
            return {"status": "abstain", "reason": "insufficient_distinct_training_mints",
                    "training_mints": len(self.rows)}
        distances = []
        for row in self.rows:
            distance = math.sqrt(sum(
                ((float(features[name]) - row["features"][name]) / self.scale[name]) ** 2
                for name in FEATURES
            ) / len(FEATURES))
            distances.append((distance, row["mint"], row["target"]))
        neighbors = sorted(distances)[:min(self.max_neighbors, len(distances))]
        targets = [item[2] for item in neighbors]
        return {
            "status": "exploratory_uncalibrated",
            "prediction_median_gross_bps": statistics.median(targets),
            "neighbor_q10_gross_bps": quantile(targets, 0.10),
            "neighbor_q25_gross_bps": quantile(targets, 0.25),
            "neighbor_q75_gross_bps": quantile(targets, 0.75),
            "neighbor_q90_gross_bps": quantile(targets, 0.90),
            "neighbor_mints": len(neighbors),
            "nearest_distance": neighbors[0][0],
            "neighbor_mint_ids": [item[1] for item in neighbors],
            "calibration_status": "not_calibrated",
        }


def score_forecast(model, test_rows):
    training_mints = {row["mint"] for row in model.rows}
    evaluation_mints = {
        row.get("mint") for row in test_rows
        if isinstance(row, dict) and isinstance(row.get("mint"), str)
    }
    overlap = training_mints & evaluation_mints
    if overlap:
        raise ValueError(
            "training/evaluation mint overlap; refusing contaminated holdout: "
            + ", ".join(sorted(overlap))
        )
    predictions = []
    for row in test_rows:
        prediction = model.predict(row.get("features"))
        if prediction.get("status") == "exploratory_uncalibrated":
            predictions.append((row, prediction))
    actual = [row["target_gross_edge_bps"] for row, _ in predictions]
    predicted = [pred["prediction_median_gross_bps"] for _, pred in predictions]
    if not predictions:
        return {"supported_predictions": 0}
    train_targets = [r["target"] for r in model.rows]
    train_median = statistics.median(train_targets)
    abs_errors = [abs(p - y) for p, y in zip(predicted, actual)]
    base_errors = [abs(train_median - y) for y in actual]
    q10_covered = sum(y <= p["neighbor_q10_gross_bps"] for (row, p), y in zip(predictions, actual))
    q90_covered = sum(y <= p["neighbor_q90_gross_bps"] for (row, p), y in zip(predictions, actual))
    predicted_positive = [p > 0 for p in predicted]
    actual_positive = [y > 0 for y in actual]
    tp = sum(p and y for p, y in zip(predicted_positive, actual_positive))
    fp = sum(p and not y for p, y in zip(predicted_positive, actual_positive))
    tn = sum(not p and not y for p, y in zip(predicted_positive, actual_positive))
    fn = sum(not p and y for p, y in zip(predicted_positive, actual_positive))
    sensitivity = tp / (tp + fn) if tp + fn else None
    specificity = tn / (tn + fp) if tn + fp else None
    balanced_accuracy = ((sensitivity + specificity) / 2
                         if sensitivity is not None and specificity is not None else None)
    majority_positive = statistics.mean(value > 0 for value in train_targets) >= 0.5
    majority_accuracy = statistics.mean(majority_positive == value for value in actual_positive)
    actual_sorted = sorted(actual)
    tail_n = max(1, math.ceil(len(actual) * 0.10))
    feature_associations = []
    for name in FEATURES:
        train_x = [row["features"][name] for row in model.rows]
        train_y = [row["target"] for row in model.rows]
        test_x = [row["features"][name] for row, _ in predictions]
        feature_associations.append({
            "feature": name,
            "training_spearman_with_gross_outcome": spearman(train_x, train_y),
            "evaluation_spearman_with_gross_outcome": spearman(test_x, actual),
        })
    return {
        "supported_predictions": len(predictions),
        "distinct_test_mints": len({row["mint"] for row, _ in predictions}),
        "mae_gross_bps": statistics.mean(abs_errors),
        "baseline_training_median_mae_gross_bps": statistics.mean(base_errors),
        "mae_improvement_vs_training_median_bps": statistics.mean(base_errors) - statistics.mean(abs_errors),
        "spearman_prediction_vs_actual": spearman(predicted, actual),
        "sign_accuracy": statistics.mean(p == y for p, y in zip(predicted_positive, actual_positive)),
        "predicted_positive_rate": statistics.mean(predicted_positive),
        "actual_positive_rate": statistics.mean(actual_positive),
        "majority_training_sign_accuracy": majority_accuracy,
        "directional_skill_vs_majority_baseline": (
            statistics.mean(p == y for p, y in zip(predicted_positive, actual_positive))
            - majority_accuracy),
        "balanced_sign_accuracy": balanced_accuracy,
        "sign_confusion": {"true_positive": tp, "false_positive": fp,
                           "true_negative": tn, "false_negative": fn},
        "actual_gross_outcome_distribution_bps": {
            "mean": statistics.mean(actual), "median": statistics.median(actual),
            "p10": quantile(actual, 0.10), "p25": quantile(actual, 0.25),
            "worst": min(actual), "cvar10": statistics.mean(actual_sorted[:tail_n]),
        },
        "predicted_gross_distribution_bps": {
            "mean": statistics.mean(predicted), "median": statistics.median(predicted),
            "minimum": min(predicted), "maximum": max(predicted),
        },
        "descriptive_feature_associations": feature_associations,
        "neighbor_q10_empirical_coverage": q10_covered / len(actual),
        "neighbor_q90_empirical_coverage": q90_covered / len(actual),
        "note": "Neighbor quantiles are descriptive local samples, not calibrated prediction intervals or confidence bounds.",
    }


def run_research(train_rows, test_rows, train_coverage=None, test_coverage=None):
    model = PriorOnlyGrossEdgeModel().fit(train_rows)
    score = score_forecast(model, test_rows)
    return {
        "schema_version": "pumpfun-gross-edge-research-v1",
        "target": "gross constant-product reserve return at frozen recent-five-flow exhaustion exit",
        "features": list(FEATURES),
        "model": {
            "method": "prior-only robust-scaled nearest neighbors",
            "max_neighbors": model.max_neighbors,
            "minimum_training_mints": model.min_training_mints,
            "training_distinct_mints": len(model.rows),
            "calibration_status": "not_calibrated",
            "entry_authorization": False,
        },
        "training_coverage": train_coverage or {},
        "evaluation_coverage": test_coverage or {},
        "evaluation": score,
        "limitations": [
            "Session5 and Run13 have already been inspected; this is exploratory, not untouched confirmation.",
            "The entry screen was selected after inspecting Run13, so Run13 is not an independent test of the full strategy.",
            "Gross labels are constant-product reserve quote marks, not official SDK quotes, signed fills, or executable exits.",
            "Unresolved candidates are censored and excluded from supervised loss metrics; their count is reported separately.",
            "Training sample is small and contains one selected launch per mint; no calibrated uncertainty bound is produced.",
            "No security, sellability, five-minute launch-age, complete execution-cost, or portfolio-capacity gate is represented in this model.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-decisions", required=True, type=Path)
    parser.add_argument("--train-states", required=True, type=Path)
    parser.add_argument("--train-replay", required=True, type=Path)
    parser.add_argument("--test-decisions", required=True, type=Path)
    parser.add_argument("--test-states", required=True, type=Path)
    parser.add_argument("--test-replay", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    train, train_coverage = build_label_rows(
        args.train_decisions, args.train_states, args.train_replay)
    test, test_coverage = build_label_rows(
        args.test_decisions, args.test_states, args.test_replay)
    result = run_research(train, test, train_coverage, test_coverage)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
