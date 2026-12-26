#!/usr/bin/env python3
"""Join receipt-time dynamic features to admitted replay entries without look-ahead."""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path

FEATURES = (
    "net_buy_depth", "buy_depth", "sell_depth", "unique_buyer_rate",
    "effective_buyers", "top_buyer_share", "largest_buy_depth",
    "buy_acceleration", "late_net_flow", "sell_acceleration",
    "buy_flow_decay", "negative_net_flow", "creator_net_sell",
    "price_impact", "price_reclaim", "same_slot_buyer_breadth",
    "wallet_recurrence",
)


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def average_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[order[k]] = rank
        i = j
    return ranks


def pearson(x, y):
    if len(x) != len(y) or len(x) < 3:
        return None
    mx, my = sum(x) / len(x), sum(y) / len(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    sx = math.sqrt(sum(v * v for v in dx))
    sy = math.sqrt(sum(v * v for v in dy))
    if sx == 0 or sy == 0:
        return None
    return sum(a * b for a, b in zip(dx, dy)) / (sx * sy)


def spearman(x, y):
    if len(x) < 3:
        return None
    return pearson(average_ranks(x), average_ranks(y))


def join_session(session, entry_rows, feature_rows):
    by_mint = {}
    for row in feature_rows:
        if row.get("feature_basis") != "receipt_time_causal":
            continue
        by_mint.setdefault(row.get("mint"), []).append(row)
    output, missing = [], []
    for entry in entry_rows:
        entry_ms = entry.get("entry_ms")
        if entry_ms is None:
            missing.append(entry.get("mint"))
            continue
        # Strictly earlier snapshots only; never let an entry-time event enter its own features.
        eligible = [r for r in by_mint.get(entry.get("mint"), [])
                    if r.get("snapshot_ms") is not None and r["snapshot_ms"] < entry_ms]
        if not eligible:
            missing.append(entry.get("mint"))
            continue
        snap = max(eligible, key=lambda r: r["snapshot_ms"])
        features = snap.get("features") or {}
        output.append({
            "session": session,
            "mint": entry.get("mint"),
            "status": entry.get("status"),
            "exit_net_pct": entry.get("exit_net_pct"),
            "entry_ms": entry_ms,
            "snapshot_ms": snap["snapshot_ms"],
            "snapshot_lag_ms": entry_ms - snap["snapshot_ms"],
            "creator_prior_seller": (entry.get("creator_prior_sold_launches") or 0) > 0,
            **{key: features.get(key) for key in FEATURES},
        })
    return output, missing


def summarize(rows):
    resolved = [r for r in rows if r["status"] == "resolved" and r["exit_net_pct"] is not None]
    metrics = {}
    for key in FEATURES:
        pairs = [(r[key], r["exit_net_pct"]) for r in resolved
                 if isinstance(r.get(key), (int, float)) and math.isfinite(r[key])]
        metrics[key] = {
            "n": len(pairs),
            "spearman_rho": spearman([p[0] for p in pairs], [p[1] for p in pairs]),
        }
    return {
        "entries_with_prior_snapshot": len(rows),
        "resolved": len(resolved),
        "unresolved": sum(r["status"] == "unresolved" for r in rows),
        "capacity_abstained": sum(r["status"] == "abstained" for r in rows),
        "resolved_wins": sum(r["exit_net_pct"] > 0 for r in resolved),
        "resolved_losses": sum(r["exit_net_pct"] <= 0 for r in resolved),
        "mean_resolved_net_pct": (sum(r["exit_net_pct"] for r in resolved) / len(resolved)) if resolved else None,
        "feature_associations": metrics,
    }


def analyze(creator_history_path, session_feature_paths):
    history = json.loads(Path(creator_history_path).read_text(encoding="utf-8"))
    sessions, all_rows, missing = {}, [], {}
    for session, feature_path in session_feature_paths:
        feature_rows = list(read_jsonl(feature_path))
        entry_rows = history["sessions"][session]["gated_entry_creator_history"]
        joined, missing_mints = join_session(session, entry_rows, feature_rows)
        sessions[session] = {"summary": summarize(joined), "missing_feature_mints": missing_mints}
        all_rows.extend(joined)
        missing[session] = len(missing_mints)
    pooled = {}
    resolved = [r for r in all_rows if r["status"] == "resolved" and r["exit_net_pct"] is not None]
    for key in FEATURES:
        xs, ys = [], []
        # Rank within session before pooling, avoiding a session-level location/scale effect.
        for session, _ in session_feature_paths:
            group = [r for r in resolved if r["session"] == session and
                     isinstance(r.get(key), (int, float)) and math.isfinite(r[key])]
            if len(group) < 3:
                continue
            xs.extend(average_ranks([r[key] for r in group]))
            ys.extend(average_ranks([r["exit_net_pct"] for r in group]))
        pooled[key] = {"n": len(xs), "session_stratified_spearman_rho": spearman(xs, ys)}
    return {
        "method": {
            "features": "17 receipt-time causal dynamic features at the latest 500-ms snapshot strictly before each actual entry_ms",
            "outcome": "existing adaptive-v3 exit_net_pct; descriptive association only, not an independent trade label",
            "selection": "only already-admitted entries; capacity-abstained entries remain abstentions and unresolved entries are counted separately",
            "pooling": "rank features and outcomes within each session before pooling; session-specific associations also reported",
            "limitations": [
                "small selected entry cohort",
                "features and entry times are receipt-time, not exact chain execution time",
                "17 exploratory feature tests; no multiple-testing-adjusted claim",
                "outcomes remain negative overall",
                "no causal or executable incremental-edge claim",
            ],
        },
        "sessions": sessions,
        "session_stratified_pooled_associations": pooled,
        "total_entries_with_prior_snapshot": len(all_rows),
        "total_missing_feature_rows": sum(missing.values()),
        "total_resolved": sum(s["summary"]["resolved"] for s in sessions.values()),
        "total_unresolved": sum(s["summary"]["unresolved"] for s in sessions.values()),
        "total_capacity_abstained": sum(s["summary"]["capacity_abstained"] for s in sessions.values()),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--creator-history", required=True)
    p.add_argument("--session", action="append", nargs=2, metavar=("SESSION", "FEATURES_JSONL"), required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    result = analyze(a.creator_history, a.session)
    Path(a.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
