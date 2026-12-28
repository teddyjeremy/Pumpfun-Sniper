"""Prior-only continuation-value replay for selective Pump.fun research.

At each observed post-entry chain state, estimate the distribution of the next
observed event's incremental net reserve-quote value using only older training
mints. Continue only when the empirical lower quartile is positive. No maximum
hold is used. This is an exploratory reserve-proxy policy, not an execution model.
"""
import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

LAMPORTS = 1_000_000_000
NETWORK_FEE_LAMPORTS_PER_SIDE = 65_000
FLOW_THRESHOLD = 0.02
MARKET_FEATURES = (
    "normalized_external_net_flow",
    "normalized_recent_5_net_flow",
    "recent_5_sell_count",
    "recent_5_buy_count",
    "unique_external_buyers",
    "top_buyer_share",
    "normalized_creator_net_sell",
    "reserve_spot_price_change",
)
WALLET_FEATURES = (
    "wallet_prior_other_mint_history_coverage",
    "mean_prior_other_mint_trade_events_per_indexed_external_wallet",
    "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets",
    "launch_creator_prior_launch_count",
)


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def integer(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def sell_lamports(token_amount, sol_reserves, token_reserves, fee_bps):
    values = tuple(integer(v) for v in
                   (token_amount, sol_reserves, token_reserves, fee_bps))
    tokens, sol, token, fee = values
    if (None in values or tokens <= 0 or sol <= 0 or token <= 0
            or fee < 0 or fee >= 10_000):
        return None
    gross = tokens * sol // (token + tokens)
    return gross * (10_000 - fee) // 10_000


def exit_value_bps(entry, state):
    stake = integer(entry.get("stake_lamports"))
    tokens = integer(entry.get("fee_adjusted_entry_token_quote"))
    proceeds = sell_lamports(
        tokens, state.get("post_virtual_sol_reserves"),
        state.get("post_virtual_token_reserves"), state.get("fee_bps"))
    if stake is None or stake <= 0 or proceeds is None:
        return None
    return (proceeds - stake) * 10_000 / stake


def load_inputs(decisions_path, states_path, wallets_path=None):
    decisions = {}
    by_component = defaultdict(dict)
    earliest = {}
    for row in read_jsonl(decisions_path):
        component = row.get("as_of_chain_component_id")
        position = integer(row.get("as_of_chain_position"))
        mint = row.get("mint")
        if not component or position is None or not mint:
            continue
        by_component[component][position] = row
        decisions[(component, position)] = row
        if position == 1:
            first_slot = integer(row.get("as_of_slot"))
            key = (first_slot if first_slot is not None else 2**63 - 1, component)
            if mint not in earliest or key < earliest[mint][0]:
                earliest[mint] = (key, row)
    states = defaultdict(dict)
    for row in read_jsonl(states_path):
        component = row.get("chain_component_id")
        position = integer(row.get("chain_position"))
        if component and position is not None:
            states[component][position] = row
    wallets = {}
    if wallets_path:
        for row in read_jsonl(wallets_path):
            if row.get("decision_id"):
                wallets[row["decision_id"]] = row
    return decisions, by_component, states, earliest, wallets


def entry_is_candidate(decision):
    features = decision.get("features") or {}
    flow = number(features.get("external_net_sol"))
    reserves = decision.get("entry_state_post_reserves") or []
    reserve_sol = number(reserves[0]) / LAMPORTS if len(reserves) == 2 else None
    if flow is None or reserve_sol is None or reserve_sol <= 0:
        return False
    return flow / reserve_sol > FLOW_THRESHOLD


def feature_vector(decision, state, wallet=None):
    features = decision.get("features") or {}
    reserve_sol = number(state.get("post_virtual_sol_reserves"))
    reserve_sol = reserve_sol / LAMPORTS if reserve_sol and reserve_sol > 0 else None
    def ratio(value):
        parsed = number(value)
        return parsed / reserve_sol if parsed is not None and reserve_sol else None
    result = {
        "normalized_external_net_flow": ratio(features.get("external_net_sol")),
        "normalized_recent_5_net_flow": ratio(
            features.get("recent_5_event_external_net_sol")),
        "recent_5_sell_count": number(
            features.get("recent_5_event_external_sell_count")),
        "recent_5_buy_count": number(
            features.get("recent_5_event_external_buy_count")),
        "unique_external_buyers": number(features.get("unique_external_buyers")),
        "top_buyer_share": number(features.get("top_buyer_share")),
        "normalized_creator_net_sell": ratio(
            features.get("launch_creator_net_sell_sol")),
        "reserve_spot_price_change": number(
            features.get("reserve_spot_price_change")),
    }
    if wallet is not None:
        for name in WALLET_FEATURES:
            result[name] = number(wallet.get(name))
    return result


def build_training_rows(decisions_path, states_path, wallets_path=None):
    decisions, by_component, states, earliest, wallets = load_inputs(
        decisions_path, states_path, wallets_path)
    rows = []
    for mint, (_, entry) in earliest.items():
        if not entry_is_candidate(entry):
            continue
        component = entry["as_of_chain_component_id"]
        entry_pos = integer(entry.get("as_of_chain_position"))
        entry_state = states.get(component, {}).get(entry_pos)
        if not entry_state:
            continue
        token_amount = integer(entry.get("fee_adjusted_entry_token_quote"))
        stake = integer(entry.get("stake_lamports"))
        if token_amount is None or stake is None or stake <= 0:
            continue
        for position in sorted(p for p in states[component] if p >= entry_pos):
            current = states[component][position]
            successor = states[component].get(position + 1)
            decision = by_component[component].get(position)
            if not decision or not successor:
                continue
            current_value = exit_value_bps(entry, current)
            next_value = exit_value_bps(entry, successor)
            if current_value is None or next_value is None:
                continue
            wallet = wallets.get(decision.get("decision_id"))
            market = feature_vector(decision, current)
            enriched = feature_vector(decision, current, wallet)
            rows.append({
                "mint": mint,
                "slot": integer(decision.get("as_of_slot")),
                "decision_id": decision.get("decision_id"),
                "market_features": market,
                "wallet_features": {k: enriched.get(k) for k in WALLET_FEATURES},
                "target_increment_bps": next_value - current_value,
            })
    return rows


class EmpiricalNeighborModel:
    """Robustly scaled k-nearest-neighbour empirical continuation distribution."""
    def __init__(self, feature_names, k=40, min_neighbors=30):
        self.feature_names = tuple(feature_names)
        self.k = k
        self.min_neighbors = min_neighbors
        self.center = {}
        self.scale = {}
        self.rows = []

    def fit(self, rows):
        usable = []
        for row in rows:
            vector = row.get("features")
            if vector is None:
                vector = dict(row.get("market_features") or {})
                vector.update(row.get("wallet_features") or {})
            values = [number(vector.get(name)) for name in self.feature_names]
            target = number(row.get("target_increment_bps"))
            if target is not None and all(v is not None for v in values):
                mint = row.get("mint")
                if not mint:
                    continue
                usable.append((mint, values, target))
        if not usable:
            self.rows = []
            return self
        per_mint = defaultdict(list)
        for mint, values, _ in usable:
            per_mint[mint].append(values)
        for index, name in enumerate(self.feature_names):
            # Scaling also gives each launch equal weight, regardless of chain length.
            values = sorted(statistics.median(
                sample[index] for sample in per_mint[mint])
                for mint in per_mint)
            median = statistics.median(values)
            q1 = values[int((len(values) - 1) * 0.25)]
            q3 = values[int((len(values) - 1) * 0.75)]
            scale = q3 - q1
            if not math.isfinite(scale) or scale <= 1e-12:
                scale = statistics.pstdev(values) if len(values) > 1 else 1.0
            self.center[name] = median
            self.scale[name] = scale if scale > 1e-12 else 1.0
        self.rows = usable
        return self

    def predict(self, features):
        values = [number(features.get(name)) for name in self.feature_names]
        if not self.rows or any(v is None for v in values):
            return {"status": "insufficient_support", "neighbors": 0}
        distances = []
        nearest_by_mint = {}
        for mint, train_values, target in self.rows:
            distance = math.sqrt(sum(
                ((values[i] - train_values[i]) / self.scale[name]) ** 2
                for i, name in enumerate(self.feature_names)))
            prior = nearest_by_mint.get(mint)
            if prior is None or distance < prior[0]:
                nearest_by_mint[mint] = (distance, target)
        distances = sorted(nearest_by_mint.values(), key=lambda item: item[0])
        nearest = [target for _, target in distances[:self.k]]
        if len(nearest) < self.min_neighbors:
            return {"status": "insufficient_support", "neighbors": len(nearest)}
        ordered = sorted(nearest)
        q25 = ordered[int((len(ordered) - 1) * 0.25)]
        return {
            "status": "supported",
            "neighbors": len(nearest),
            "continuation_mean_bps": statistics.mean(nearest),
            "continuation_median_bps": statistics.median(nearest),
            "continuation_lower_quartile_bps": q25,
            "nearest_distance": distances[min(self.k, len(distances)) - 1][0],
            "independent_training_mints": len(nearest_by_mint),
        }


def score_model(model, rows, feature_set):
    errors = []
    sign_hits = []
    exit_rows = []
    continue_rows = []
    seen_mints = set()
    evaluation_rows = []
    for row in rows:
        # Primary predictive diagnostic uses one initial post-entry transition
        # per mint; long chains must not dominate the evaluation denominator.
        if row["mint"] in seen_mints:
            continue
        seen_mints.add(row["mint"])
        evaluation_rows.append(row)
        features = row["market_features"]
        if feature_set == "market_plus_wallet":
            features = {**features, **row["wallet_features"]}
        prediction = model.predict(features)
        if prediction["status"] != "supported":
            continue
        actual = row["target_increment_bps"]
        mean_prediction = prediction["continuation_mean_bps"]
        errors.append(abs(mean_prediction - actual))
        sign_hits.append((mean_prediction > 0) == (actual > 0))
        if prediction["continuation_lower_quartile_bps"] <= 0:
            exit_rows.append(actual)
        else:
            continue_rows.append(actual)
    return {
        "supported_test_transitions": len(errors),
        "test_transitions": len(evaluation_rows),
        "distinct_test_mints": len({row["mint"] for row in evaluation_rows}),
        "evaluation_scope": "first_post_entry_transition_per_mint",
        "mean_absolute_error_bps": statistics.mean(errors) if errors else None,
        "mean_prediction_sign_accuracy": (
            sum(sign_hits) / len(sign_hits) if sign_hits else None),
        "exit_decision_count": len(exit_rows),
        "mean_next_event_increment_when_model_exits_bps": (
            statistics.mean(exit_rows) if exit_rows else None),
        "continue_decision_count": len(continue_rows),
        "mean_next_event_increment_when_model_continues_bps": (
            statistics.mean(continue_rows) if continue_rows else None),
        "wallet_feature_coverage": (
            sum(all(number(row["wallet_features"].get(k)) is not None
                    for k in WALLET_FEATURES) for row in evaluation_rows)
            / len(evaluation_rows) if evaluation_rows else None),
    }


def replay(test_decisions_path, test_states_path, train_rows, output_path,
           test_wallets_path=None, baseline_replay_path=None, k=40,
           min_neighbors=30):
    decisions, by_component, states, earliest, wallets = load_inputs(
        test_decisions_path, test_states_path, test_wallets_path)
    output = []
    summary = {"candidate_mints": 0, "exit_now": 0, "unresolved": 0,
               "insufficient_support_exits": 0, "supported_model_exits": 0}
    models = {
        "market_only": EmpiricalNeighborModel(MARKET_FEATURES, k, min_neighbors),
        "market_plus_wallet": EmpiricalNeighborModel(
            MARKET_FEATURES + WALLET_FEATURES, k, min_neighbors),
    }
    for model in models.values():
        model.fit(train_rows)
    test_rows = build_training_rows(
        test_decisions_path, test_states_path, test_wallets_path)
    for mint, (_, entry) in earliest.items():
        if not entry_is_candidate(entry):
            continue
        summary["candidate_mints"] += 1
        component = entry["as_of_chain_component_id"]
        entry_pos = integer(entry.get("as_of_chain_position"))
        chosen = None
        for position in sorted(p for p in states[component] if p >= entry_pos):
            current = states[component][position]
            decision = by_component[component].get(position)
            if not decision:
                continue
            current_value = exit_value_bps(entry, current)
            if current_value is None:
                continue
            wallet = wallets.get(decision.get("decision_id"))
            predictions = {}
            for name, model in models.items():
                market = feature_vector(decision, current)
                enriched = feature_vector(decision, current, wallet)
                features = market if name == "market_only" else enriched
                predictions[name] = model.predict(features)
            # The wallet model is evaluated independently; market-only is primary.
            primary = predictions["market_only"]
            if primary["status"] == "insufficient_support":
                reason = "insufficient_prior_neighbor_support"
            elif primary["continuation_lower_quartile_bps"] <= 0:
                reason = "non_positive_conservative_next_event_value"
            else:
                continue
            chosen = {
                "mint": mint, "entry_decision_id": entry.get("decision_id"),
                "exit_decision_id": decision.get("decision_id"),
                "exit_chain_position": position,
                "exit_now_fee_adjusted_reserve_proxy_bps": current_value,
                "network_fee_round_trip_bps": (
                    2 * NETWORK_FEE_LAMPORTS_PER_SIDE
                    / integer(entry.get("stake_lamports")) * 10_000),
                "exit_now_net_reserve_proxy_bps": (
                    current_value - 2 * NETWORK_FEE_LAMPORTS_PER_SIDE
                    / integer(entry.get("stake_lamports")) * 10_000),
                "exit_reason": reason, "predictions": predictions,
            }
            if reason == "insufficient_prior_neighbor_support":
                summary["insufficient_support_exits"] += 1
            else:
                summary["supported_model_exits"] += 1
            break
        if chosen is None:
            chosen = {"mint": mint, "entry_decision_id": entry.get("decision_id"),
                      "exit_status": "unresolved_no_observed_exit_decision"}
            summary["unresolved"] += 1
        else:
            chosen["exit_status"] = "exit_now"
            summary["exit_now"] += 1
        output.append(chosen)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n"
                            for row in output), encoding="utf-8")
    resolved_exit_net = [
        row["exit_now_net_reserve_proxy_bps"] for row in output
        if row.get("exit_status") == "exit_now"
        and row.get("exit_now_net_reserve_proxy_bps") is not None
    ]
    paired_comparison = None
    if baseline_replay_path:
        baseline = {row["mint"]: row for row in read_jsonl(baseline_replay_path)}
        paired = []
        for row in output:
            base = baseline.get(row["mint"])
            if (row.get("exit_status") == "exit_now" and base
                    and base.get("dynamic_exit_status") == "resolved"
                    and number(base.get("dynamic_exit_net_bps")) is not None):
                paired.append((
                    row["exit_now_net_reserve_proxy_bps"],
                    number(base["dynamic_exit_net_bps"])))
        diffs = [a - b for a, b in paired]
        paired_comparison = {
            "matched_resolved_mints": len(paired),
            "continuation_exit_mean_net_bps": (
                statistics.mean(a for a, _ in paired) if paired else None),
            "baseline_flow_exit_mean_net_bps": (
                statistics.mean(b for _, b in paired) if paired else None),
            "mean_paired_difference_bps": (
                statistics.mean(diffs) if diffs else None),
            "median_paired_difference_bps": (
                statistics.median(diffs) if diffs else None),
            "continuation_exit_better_count": sum(d > 0 for d in diffs),
            "continuation_exit_worse_count": sum(d < 0 for d in diffs),
            "continuation_exit_equal_count": sum(d == 0 for d in diffs),
            "warning": (
                "Descriptive paired comparison on previously inspected Run13; "
                "not an independent holdout or execution-profit estimate."),
        }
    summary.update({
        "continuation_exit_net_proxy_summary": {
            "resolved": len(resolved_exit_net),
            "mean_bps": statistics.mean(resolved_exit_net) if resolved_exit_net else None,
            "median_bps": statistics.median(resolved_exit_net) if resolved_exit_net else None,
            "positive_rate": (
                sum(value > 0 for value in resolved_exit_net) / len(resolved_exit_net)
                if resolved_exit_net else None),
            "p10_bps": (
                sorted(resolved_exit_net)[int((len(resolved_exit_net) - 1) * 0.10)]
                if resolved_exit_net else None),
            "worst_bps": min(resolved_exit_net) if resolved_exit_net else None,
            "network_fee_lamports_per_side": NETWORK_FEE_LAMPORTS_PER_SIDE,
            "network_fee_is_proxy": True,
            "slippage_and_priority_fee_haircuts": None,
        },
        "paired_baseline_comparison": paired_comparison,
        "training_rows": len(train_rows),
        "training_mints": len({row["mint"] for row in train_rows}),
        "model_fit_support": {
            name: {
                "usable_transition_rows": len(model.rows),
                "distinct_training_mints": len({row[0] for row in model.rows}),
            } for name, model in models.items()
        },
        "model": "prior-only robust-scaled empirical k-nearest-neighbour",
        "k": k, "minimum_neighbors": min_neighbors,
        "primary_exit_policy": (
            "exit now when market-only empirical next-event incremental-return "
            "lower quartile <= 0; insufficient support exits conservatively"),
        "maximum_hold": None,
        "wallet_model_role": "parallel incremental-value diagnostic only",
        "test_predictive_diagnostics": {
            "market_only": score_model(
                models["market_only"], test_rows, "market_only"),
            "market_plus_wallet": score_model(
                models["market_plus_wallet"], test_rows, "market_plus_wallet"),
            "interpretation": (
                "Descriptive next-observed-event markout prediction only; "
                "not a calibrated probability or profitability estimate."),
        },
        "output_path": str(path),
    })
    summary_path = path.with_suffix(".summary.json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-decisions", required=True, type=Path)
    parser.add_argument("--train-chain-states", required=True, type=Path)
    parser.add_argument("--train-wallets", type=Path)
    parser.add_argument("--test-decisions", required=True, type=Path)
    parser.add_argument("--test-chain-states", required=True, type=Path)
    parser.add_argument("--test-wallets", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--baseline-replay", type=Path)
    parser.add_argument("--k", type=int, default=40)
    parser.add_argument("--min-neighbors", type=int, default=30)
    args = parser.parse_args()
    train_rows = build_training_rows(
        args.train_decisions, args.train_chain_states, args.train_wallets)
    print(json.dumps(replay(
        args.test_decisions, args.test_chain_states, train_rows, args.output,
        args.test_wallets, args.baseline_replay, args.k, args.min_neighbors), indent=2))


if __name__ == "__main__":
    main()
