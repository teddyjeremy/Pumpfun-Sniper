#!/usr/bin/env python3
"""Attribute Run 13 dynamic-exit outcomes to trigger and executable-fill transitions."""
import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def mean(values):
    return statistics.mean(values) if values else None


def median(values):
    return statistics.median(values) if values else None


def policy_summary(trades):
    resolved = [row for row in trades if row.get("status") == "resolved"]
    unresolved = [row for row in trades if row.get("status") != "resolved"]
    returns = [float(row["exit_net_pct"]) for row in resolved
               if row.get("exit_net_pct") is not None]
    return {
        "entries": len(trades),
        "resolved": len(resolved),
        "unresolved": len(unresolved),
        "unresolved_reasons": dict(Counter(row.get("reason") for row in unresolved)),
        "resolved_mean_net_pct": mean(returns),
        "resolved_median_net_pct": median(returns),
        "exit_reasons": dict(Counter(row.get("reason") for row in resolved)),
    }


def v6_trigger_fill_attribution(trades):
    resolved = [row for row in trades if row.get("status") == "resolved"]
    unresolved = [row for row in trades if row.get("status") != "resolved"]
    groups = defaultdict(list)
    for row in resolved:
        groups[row.get("reason")].append(row)

    by_reason = {}
    for reason, rows in sorted(groups.items()):
        previous = []
        trigger = []
        pretrigger_change = []
        trigger_to_fill = []
        fills = []
        for row in rows:
            event = row.get("trigger") or {}
            if event.get("previous_observed_net_pct") is not None:
                previous.append(float(event["previous_observed_net_pct"]))
            if event.get("trigger_net_pct") is not None:
                trigger.append(float(event["trigger_net_pct"]))
            if event.get("gap_from_previous_observed_net_pct_points") is not None:
                pretrigger_change.append(float(event["gap_from_previous_observed_net_pct_points"]))
            if row.get("trigger_to_fill_gap_pct_points") is not None:
                trigger_to_fill.append(float(row["trigger_to_fill_gap_pct_points"]))
            if row.get("exit_net_pct") is not None:
                fills.append(float(row["exit_net_pct"]))
        by_reason[reason] = {
            "count": len(rows),
            "mean_previous_observed_net_pct": mean(previous),
            "mean_trigger_net_pct": mean(trigger),
            "mean_previous_mark_to_trigger_change_pct_points": mean(pretrigger_change),
            "mean_trigger_to_fill_change_pct_points": mean(trigger_to_fill),
            "mean_exit_net_pct": mean(fills),
            "median_exit_net_pct": median(fills),
        }

    return {
        "entries": len(trades),
        "resolved": len(resolved),
        "unresolved": len(unresolved),
        "unresolved_reasons": dict(Counter(row.get("reason") for row in unresolved)),
        "by_exit_reason": by_reason,
    }


def analyze(document, policy_name="adaptive_combined_v6_launch_creator_aware"):
    policies = document.get("policies") or {}
    if policy_name not in policies:
        raise ValueError(f"missing policy {policy_name}")
    policy_summaries = {
        name: policy_summary(value.get("trades") or [])
        for name, value in sorted(policies.items())
    }
    return {
        "research_only": True,
        "source_slippage_bps_each_side": document.get("metadata", {}).get("slippage_bps_each_side"),
        "entry_count": document.get("coverage", {}).get("matched_entries"),
        "policy_summaries": policy_summaries,
        "selected_policy": policy_name,
        "trigger_fill_attribution": v6_trigger_fill_attribution(
            policies[policy_name].get("trades") or []),
        "interpretation": [
            "Trigger marks and next-executable fills are separate observations.",
            "Unresolved positions are not assigned a terminal return.",
            "Reason-level means are descriptive and are not strategy-selection evidence.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", required=True, help="dynamic-exit replay JSON")
    parser.add_argument("--output", required=True)
    parser.add_argument("--policy", default="adaptive_combined_v6_launch_creator_aware")
    args = parser.parse_args()
    document = json.loads(Path(args.replay).read_text(encoding="utf-8"))
    result = analyze(document, args.policy)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["trigger_fill_attribution"], indent=2))


if __name__ == "__main__":
    main()
