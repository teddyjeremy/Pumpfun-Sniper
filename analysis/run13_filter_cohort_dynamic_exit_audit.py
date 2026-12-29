#!/usr/bin/env python3
"""Compare a recorded collection filter with matched dynamic-exit outcomes.

This is an offline diagnostic. It does not calculate quotes or rerun a strategy;
it joins the existing Run13 dynamic-exit artifact to launch-filter decisions.
"""
import argparse
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON in {path}:{line_no}: {exc}") from exc


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def mean_or_none(values):
    return round(statistics.mean(values), 6) if values else None


def median_or_none(values):
    return round(statistics.median(values), 6) if values else None


def summarize_group(label, launches, entries):
    returns = [float(x["exit_net_pct"]) for x in entries
               if x.get("status") == "resolved" and x.get("exit_net_pct") is not None]
    unresolved = [x for x in entries if x.get("status") != "resolved"]
    resolved = [x for x in entries if x.get("status") == "resolved"]
    holds = [
        int(x["exit_ms"]) - int(x["entry_ms"])
        for x in resolved
        if x.get("exit_ms") is not None and x.get("entry_ms") is not None
        and int(x["exit_ms"]) >= int(x["entry_ms"])
    ]
    reasons = Counter(x.get("reason") or "missing_reason" for x in entries)
    top = sorted(
        (x for x in resolved if x.get("exit_net_pct") is not None),
        key=lambda x: float(x["exit_net_pct"]), reverse=True
    )[:3]
    without_largest = sorted(returns)[:-1] if len(returns) > 1 else []
    return {
        "filter_group": label,
        "launches": len(launches),
        "entry_attempts": len(entries),
        "no_entry_abstentions": len(launches) - len(entries),
        "resolved": len(resolved),
        "unresolved": len(unresolved),
        "resolved_coverage_pct": round(100 * len(resolved) / len(entries), 2) if entries else None,
        "positive_resolved": sum(value > 0 for value in returns),
        "nonpositive_resolved": sum(value <= 0 for value in returns),
        "positive_rate_among_resolved_pct": round(
            100 * sum(value > 0 for value in returns) / len(returns), 2
        ) if returns else None,
        "mean_resolved_net_pct": mean_or_none(returns),
        "median_resolved_net_pct": median_or_none(returns),
        "mean_resolved_net_pct_excluding_largest_winner": mean_or_none(without_largest),
        "largest_resolved_net_pct": round(max(returns), 6) if returns else None,
        "median_observed_holding_ms": median_or_none(holds),
        "mean_observed_holding_ms": mean_or_none(holds),
        "exit_reasons": dict(sorted(reasons.items())),
        "top_resolved_trades": [
            {
                "mint": x.get("mint"),
                "net_pct": round(float(x["exit_net_pct"]), 6),
                "reason": x.get("reason"),
                "entry_ms": x.get("entry_ms"),
                "exit_ms": x.get("exit_ms"),
                "holding_ms": (
                    int(x["exit_ms"]) - int(x["entry_ms"])
                    if x.get("exit_ms") is not None and x.get("entry_ms") is not None
                    else None
                ),
            } for x in top
        ],
    }


def audit(launches_path, events_path, collector_status_path, policy_path,
          policy_name="adaptive_combined_v6_launch_creator_aware"):
    launches = list(read_jsonl(launches_path))
    events = list(read_jsonl(events_path))
    status = json.loads(Path(collector_status_path).read_text(encoding="utf-8"))
    policy_data = json.loads(Path(policy_path).read_text(encoding="utf-8"))

    deadline = parse_time(status.get("collection_deadline_at"))
    if deadline is None:
        raise ValueError("collector_status.json must include collection_deadline_at")

    complete_launches = {}
    for launch in launches:
        mint = launch.get("mint")
        launched_at = parse_time(launch.get("notification_received_at"))
        if (mint and launch.get("mayhem_mode") is False and launched_at
                and launched_at + timedelta(minutes=10) <= deadline):
            if mint in complete_launches:
                raise ValueError(f"Duplicate launch record for mint {mint}")
            complete_launches[mint] = launch

    decisions = {}
    for event in events:
        if event.get("type") != "launch_filter_decision":
            continue
        mint = event.get("mint")
        if mint in complete_launches:
            if mint in decisions:
                raise ValueError(f"Duplicate filter decision for mint {mint}")
            decisions[mint] = event

    groups = {"pass": [], "fail": [], "undecided": []}
    for mint, launch in complete_launches.items():
        decision = decisions.get(mint)
        if decision is None:
            groups["undecided"].append(launch)
        elif decision.get("passed") is True:
            groups["pass"].append(launch)
        elif decision.get("passed") is False:
            groups["fail"].append(launch)
        else:
            groups["undecided"].append(launch)

    policies = policy_data.get("policies") or {}
    if policy_name not in policies:
        raise ValueError(f"Policy {policy_name!r} missing from {policy_path}")
    trades = policies[policy_name].get("trades") or []
    entries_by_mint = {}
    for trade in trades:
        mint = trade.get("mint")
        if not mint:
            raise ValueError("Policy trade missing mint")
        if mint in entries_by_mint:
            raise ValueError(f"Multiple policy entries for mint {mint}; this audit expects one per mint")
        if mint not in complete_launches:
            raise ValueError(f"Policy entry mint {mint} is outside the complete launch cohort")
        entries_by_mint[mint] = trade

    summaries = []
    for label, cohort in groups.items():
        cohort_mints = {x["mint"] for x in cohort}
        cohort_entries = [entries_by_mint[mint] for mint in cohort_mints if mint in entries_by_mint]
        summaries.append(summarize_group(label, cohort, cohort_entries))

    return {
        "research_only": True,
        "source_policy": policy_name,
        "policy_metadata": policy_data.get("metadata", {}),
        "collection_deadline_at": status.get("collection_deadline_at"),
        "cohort_rule": "non-Mayhem launch with notification_received_at + 10 minutes <= collection_deadline_at",
        "complete_launch_cohort": len(complete_launches),
        "filter_decision_coverage": len(decisions),
        "policy_entry_attempts": len(entries_by_mint),
        "policy_entries_missing_filter_decision": sum(
            mint not in decisions for mint in entries_by_mint
        ),
        "groups": summaries,
        "interpretation_limits": [
            "This joins an existing all-screen dynamic-exit replay to the v0.2 collection filter; it does not rerun or alter entries/exits.",
            "The v0.2 filter was a collection-retention screen, not a security certification.",
            "The comparison is one Run13 development sample and is not independent confirmation.",
            "Resolved-only returns are selected outcomes; unresolved positions remain unresolved.",
            "The replay uses a constant-product quote approximation, fixed network-fee proxy and assumed adverse slippage; it is not actual execution.",
            "No fixed holding-time exit was used; holding time is measured entry-to-exit on resolved trades only.",
            "This collection cannot establish 30-minute post-launch outcomes for the complete-window launch cohort.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launches", required=True)
    parser.add_argument("--events", required=True)
    parser.add_argument("--collector-status", required=True)
    parser.add_argument("--policy-json", required=True)
    parser.add_argument("--policy", default="adaptive_combined_v6_launch_creator_aware")
    parser.add_argument("--output")
    args = parser.parse_args()
    result = audit(args.launches, args.events, args.collector_status,
                   args.policy_json, args.policy)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
