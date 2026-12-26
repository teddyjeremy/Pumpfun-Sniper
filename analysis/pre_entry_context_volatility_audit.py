#!/usr/bin/env python3
"""Audit point-in-time first-2s context against matched adaptive-exit outcomes.

Features are receipt-time causal snapshots. This is an exploratory, resolved-only
association audit; unresolved and capacity-abstained records remain separately counted.
"""
import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

FEATURE_COLUMNS = (
    "net_buy_depth", "buy_depth", "sell_depth", "unique_buyer_rate",
    "effective_buyers", "top_buyer_share", "buy_acceleration",
    "late_net_flow", "negative_net_flow", "creator_net_sell",
    "price_impact", "price_reclaim",
    "early_volatility_500ms_sd", "early_max_abs_interval_move",
    "early_range",
)
SNAPSHOTS = (500, 1000, 1500, 2000)


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def average_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and values[order[end]] == values[order[start]]:
            end += 1
        rank = ((start + 1) + end) / 2.0
        for j in range(start, end):
            ranks[order[j]] = rank
        start = end
    return ranks


def pearson(x, y):
    if len(x) != len(y) or len(x) < 3:
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    sx = math.sqrt(sum(v * v for v in dx))
    sy = math.sqrt(sum(v * v for v in dy))
    if sx == 0 or sy == 0:
        return None
    return sum(a * b for a, b in zip(dx, dy)) / (sx * sy)


def spearman(x, y):
    if len(x) != len(y) or len(x) < 3:
        return None
    return pearson(average_ranks(x), average_ranks(y))


def bh_adjust(p_values):
    indexed = sorted(enumerate(p_values), key=lambda item: item[1])
    adjusted = [1.0] * len(p_values)
    running = 1.0
    n = len(p_values)
    for rank_from_one in range(n, 0, -1):
        original_index, p_value = indexed[rank_from_one - 1]
        running = min(running, p_value * n / rank_from_one)
        adjusted[original_index] = min(1.0, running)
    return adjusted


def load_snapshots(path):
    by_mint = defaultdict(dict)
    for row in read_jsonl(path):
        if row.get("snapshot_ms") in SNAPSHOTS:
            by_mint[row["mint"]][row["snapshot_ms"]] = row
    return by_mint


def feature_row(snapshots):
    if any(ms not in snapshots for ms in SNAPSHOTS):
        return None
    impacts = [snapshots[ms].get("features", {}).get("price_impact") for ms in SNAPSHOTS]
    if any(value is None for value in impacts):
        return None
    interval_returns = [
        (1.0 + impacts[i]) / (1.0 + impacts[i - 1]) - 1.0
        for i in range(1, len(impacts))
        if 1.0 + impacts[i - 1] != 0
    ]
    if len(interval_returns) != 3:
        return None
    final = snapshots[2000]
    features = dict(final.get("features") or {})
    features["early_volatility_500ms_sd"] = statistics.pstdev(interval_returns)
    features["early_max_abs_interval_move"] = max(abs(value) for value in interval_returns)
    features["early_range"] = max(impacts) - min(impacts)
    return features


def percentile(values, p):
    values = sorted(values)
    if not values:
        return None
    return values[max(0, min(len(values) - 1, math.ceil(p * len(values)) - 1))]


def load_session_from_snapshots(session, snapshots, replay_path):
    with open(replay_path, encoding="utf-8") as handle:
        replay = json.load(handle)
    trades = replay["policies"]["adaptive_combined_v3"]["trades"]
    rows = []
    for trade in trades:
        feats = feature_row(snapshots.get(trade.get("mint"), {}))
        rows.append({
            "session": session,
            "mint": trade.get("mint"),
            "status": trade.get("status"),
            "reason": trade.get("reason"),
            "exit_net_pct": trade.get("exit_net_pct"),
            "features": feats,
            "launch_order": (
                snapshots.get(trade.get("mint"), {}).get(2000, {}).get("launch_order")
            ),
        })
    return rows


def group_tertiles(rows, feature):
    eligible = [row for row in rows if row["status"] == "resolved" and row["features"] is not None
                and row["features"].get(feature) is not None]
    eligible.sort(key=lambda row: row["features"][feature])
    groups = {"low": [], "middle": [], "high": []}
    n = len(eligible)
    for i, row in enumerate(eligible):
        group = "low" if i < n / 3 else ("high" if i >= 2 * n / 3 else "middle")
        groups[group].append(row["exit_net_pct"])
    return {
        name: {
            "n": len(values),
            "median_net_pct": statistics.median(values) if values else None,
            "mean_net_pct": statistics.mean(values) if values else None,
        }
        for name, values in groups.items()
    }


def linear_quantile(values, q):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * q
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def prior_only_threshold_sensitivity(rows, session4_distribution):
    session5 = [row for row in rows if row["session"] == "s5"]
    output = []
    for q in (0.67, 0.80, 0.90):
        threshold = linear_quantile(session4_distribution, q)
        flagged = [
            row for row in session5
            if row["features"] is not None
            and row["features"].get("net_buy_depth") is not None
            and row["features"]["net_buy_depth"] > threshold
        ]
        unflagged = [
            row for row in session5
            if row["features"] is not None
            and row["features"].get("net_buy_depth") is not None
            and row["features"]["net_buy_depth"] <= threshold
        ]
        def outcome_stats(group):
            values = [
                row["exit_net_pct"] for row in group
                if row["status"] == "resolved" and row["exit_net_pct"] is not None
            ]
            return {
                "resolved": len(values),
                "median_net_pct": statistics.median(values) if values else None,
                "mean_net_pct": statistics.mean(values) if values else None,
                "wins": sum(value > 0 for value in values),
                "losses": sum(value < 0 for value in values),
            }
        output.append({
            "session4_prior_quantile": q,
            "session4_threshold": threshold,
            "session5_flagged_entries": len(flagged),
            "session5_unflagged_entries": len(unflagged),
            "flagged_entered_unresolved": sum(row["status"] == "unresolved" for row in flagged),
            "unflagged_entered_unresolved": sum(row["status"] == "unresolved" for row in unflagged),
            "flagged_outcomes": outcome_stats(flagged),
            "unflagged_outcomes": outcome_stats(unflagged),
        })
    return output


def expanding_prior_threshold_sensitivity(rows, session4_snapshots, session5_snapshots,
                                           quantile=0.67, minimum_prior_launches=30):
    def ordered_values(snapshot_map):
        items = []
        for mint, snaps in snapshot_map.items():
            if 2000 not in snaps:
                continue
            feats = snaps[2000].get("features") or {}
            order = snaps[2000].get("launch_order")
            if feats.get("net_buy_depth") is None or order is None:
                continue
            items.append((int(order), mint, float(feats["net_buy_depth"])))
        return sorted(items)

    s4_ordered = ordered_values(session4_snapshots)
    s5_ordered = ordered_values(session5_snapshots)
    s4_index = {mint: i for i, (_, mint, _) in enumerate(s4_ordered)}
    s5_index = {mint: i for i, (_, mint, _) in enumerate(s5_ordered)}
    s4_values = [value for _, _, value in s4_ordered]

    gate_decisions = {"s4": {}, "s5": {}}

    def classify_session(session, base_prior, ordered, index_map):
        for index, (launch_order, mint, value) in enumerate(ordered):
            prior = base_prior + [previous for _, _, previous in ordered[:index]]
            if len(prior) < minimum_prior_launches:
                category, threshold = "unknown_insufficient_history", None
            else:
                threshold = linear_quantile(prior, quantile)
                category = (
                    "flagged_high_net_buy_depth"
                    if value > threshold
                    else "passed_low_net_buy_depth"
                )
            gate_decisions[session][mint] = {
                "decision": category,
                "net_buy_depth": value,
                "threshold": threshold,
                "launch_order": launch_order,
            }

        output = []
        for row in [item for item in rows if item["session"] == session]:
            mint = row["mint"]
            decision = gate_decisions[session].get(mint)
            if decision is None:
                category, threshold = "unknown_missing_feature", None
                gate_decisions[session][mint] = {
                    "decision": category,
                    "net_buy_depth": (
                        row["features"].get("net_buy_depth")
                        if row["features"] is not None else None
                    ),
                    "threshold": None,
                    "launch_order": row.get("launch_order"),
                }
            else:
                category, threshold = decision["decision"], decision["threshold"]
            output.append({
                "status": row["status"],
                "reason": row["reason"],
                "exit_net_pct": row["exit_net_pct"],
                "category": category,
                "threshold": threshold,
            })
        return output

    def stats(group):
        resolved = [row["exit_net_pct"] for row in group
                    if row["status"] == "resolved" and row["exit_net_pct"] is not None]
        return {
            "entries": len(group),
            "resolved": len(resolved),
            "unresolved": sum(row["status"] == "unresolved" for row in group),
            "capacity_abstained": sum(
                row["status"] == "abstained"
                and row["reason"] == "portfolio_concurrent_position_cap"
                for row in group
            ),
            "wins": sum(value > 0 for value in resolved),
            "losses": sum(value < 0 for value in resolved),
            "mean_net_pct": statistics.mean(resolved) if resolved else None,
            "median_net_pct": statistics.median(resolved) if resolved else None,
        }

    s4_rows = classify_session("s4", [], s4_ordered, s4_index)
    s5_rows = classify_session("s5", s4_values, s5_ordered, s5_index)
    result = {}
    for session, classified in (("s4", s4_rows), ("s5", s5_rows)):
        result[session] = {
            category: stats([row for row in classified if row["category"] == category])
            for category in (
                "flagged_high_net_buy_depth",
                "passed_low_net_buy_depth",
                "unknown_insufficient_history",
                "unknown_missing_feature",
                "unknown_missing_launch_order",
            )
        }
        thresholds = [row["threshold"] for row in classified if row["threshold"] is not None]
        result[session]["thresholds"] = {
            "count": len(thresholds),
            "min": min(thresholds) if thresholds else None,
            "median": statistics.median(thresholds) if thresholds else None,
            "max": max(thresholds) if thresholds else None,
        }
    result["gate_decisions"] = gate_decisions
    result["rule"] = {
        "quantile": quantile,
        "minimum_prior_launches": minimum_prior_launches,
        "session5_prior_history_includes_all_session4_launches": True,
        "current_launch_excluded_from_its_own_threshold": True,
        "missing_feature_or_insufficient_history": "abstain",
    }
    return result


def summarize(rows, session4_distribution, session4_snapshots, session5_snapshots):
    coverage = {}
    for session in sorted({row["session"] for row in rows}):
        group = [row for row in rows if row["session"] == session]
        coverage[session] = {
            "entries": len(group),
            "with_2s_features": sum(row["features"] is not None for row in group),
            "resolved": sum(row["status"] == "resolved" for row in group),
            "unresolved": sum(row["status"] == "unresolved" for row in group),
            "capacity_abstained": sum(
                row["status"] == "abstained" and row["reason"] == "portfolio_concurrent_position_cap"
                for row in group
            ),
            "resolved_with_features": sum(
                row["status"] == "resolved" and row["features"] is not None for row in group
            ),
        }

    resolved = [
        row for row in rows
        if row["status"] == "resolved" and row["features"] is not None
        and row["exit_net_pct"] is not None
    ]
    correlations = []
    for column in FEATURE_COLUMNS:
        paired = [
            (row["features"].get(column), row["exit_net_pct"])
            for row in resolved if row["features"].get(column) is not None
        ]
        if len(paired) < 3:
            continue
        rho = spearman([x for x, _ in paired], [y for _, y in paired])
        if rho is not None:
            correlations.append({
                "feature": column,
                "n": len(paired),
                "spearman_rho": rho,
            })

    # Rank by absolute pooled association, but do not report p-values: this script
    # intentionally avoids normal-approximation significance claims for tiny cohorts.
    correlations.sort(key=lambda item: abs(item["spearman_rho"]), reverse=True)
    session_correlations = {}
    for session in sorted(coverage):
        subset = [row for row in resolved if row["session"] == session]
        session_correlations[session] = {}
        for column in ("early_volatility_500ms_sd", "net_buy_depth", "buy_depth"):
            paired = [
                (row["features"].get(column), row["exit_net_pct"])
                for row in subset if row["features"].get(column) is not None
            ]
            rho = spearman([x for x, _ in paired], [y for _, y in paired]) if len(paired) >= 3 else None
            session_correlations[session][column] = {"n": len(paired), "rho": rho}

    volatility = [
        row["features"]["early_volatility_500ms_sd"]
        for row in resolved if row["features"].get("early_volatility_500ms_sd") is not None
    ]
    return {
        "coverage": coverage,
        "resolved_with_features_total": len(resolved),
        "pooled_resolved_feature_correlations": correlations,
        "per_session_correlations": session_correlations,
        "early_volatility_distribution": {
            "n": len(volatility),
            "median": statistics.median(volatility) if volatility else None,
            "p90": percentile(volatility, 0.90),
            "zero_count": sum(value == 0 for value in volatility),
        },
        "net_buy_depth_tertiles_by_session": {
            session: group_tertiles(
                [row for row in resolved if row["session"] == session], "net_buy_depth"
            )
            for session in sorted(coverage)
        },
        "session4_prior_only_net_buy_depth_thresholds_tested_on_session5": (
            prior_only_threshold_sensitivity(rows, session4_distribution)
        ),
        "expanding_prior_only_net_buy_depth_rule": (
            expanding_prior_threshold_sensitivity(
                rows, session4_snapshots, session5_snapshots,
                quantile=0.67, minimum_prior_launches=30
            )
        ),
        "limitations": [
            "Only sessions 4 and 5; no independent holdout.",
            "Feature snapshots use local receipt time, not exact transaction time.",
            "Early volatility is computed from four cumulative reserve-derived price-impact snapshots; it is not tick volatility or an order-book measure.",
            "Resolved-only correlations are selection-biased; unresolved and capacity-abstained records are counted separately.",
            "No threshold is optimized and no feature is promoted to a hard veto or buy signal.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session4-features", required=True)
    parser.add_argument("--session4-replay", required=True)
    parser.add_argument("--session5-features", required=True)
    parser.add_argument("--session5-replay", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    session4_snapshots = load_snapshots(args.session4_features)
    session5_snapshots = load_snapshots(args.session5_features)
    rows = []
    rows.extend(load_session_from_snapshots("s4", session4_snapshots, args.session4_replay))
    rows.extend(load_session_from_snapshots("s5", session5_snapshots, args.session5_replay))
    session4_distribution = [
        float(snaps[2000]["features"]["net_buy_depth"])
        for snaps in session4_snapshots.values()
        if 2000 in snaps
        and (snaps[2000].get("features") or {}).get("net_buy_depth") is not None
    ]
    result = summarize(rows, session4_distribution, session4_snapshots, session5_snapshots)
    result["method"] = {
        "entry_context_cutoff_ms": 2000,
        "price_snapshots_ms": list(SNAPSHOTS),
        "outcome_policy": "adaptive_combined_v3",
        "exit_execution": "next eligible exact-reserve successor",
    }
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
