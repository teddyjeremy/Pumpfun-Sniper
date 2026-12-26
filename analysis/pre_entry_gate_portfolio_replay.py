#!/usr/bin/env python3
"""Apply a precomputed point-in-time entry gate before portfolio capacity scheduling.

The dynamic exit engine is reused unchanged. The screen-mint function is wrapped so
high-net-buy-depth and unknown launches are removed before entries are built; freed
portfolio slots can therefore admit later passing launches.
"""
import argparse
import importlib.util
import json
from collections import Counter
from pathlib import Path

ENGINE_PATH = Path(__file__).with_name("dynamic-exit-replay.py")


def load_engine():
    spec = importlib.util.spec_from_file_location("dynamic_exit_replay_engine", ENGINE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def apply_entry_gate(passed, screen_metrics, decisions):
    kept = {}
    counts = Counter()
    for mint, rows in passed.items():
        item = decisions.get(mint)
        decision = item.get("decision") if isinstance(item, dict) else None
        if decision == "passed_low_net_buy_depth":
            kept[mint] = rows
            counts["passed"] += 1
        elif decision == "flagged_high_net_buy_depth":
            counts["flagged_high_net_buy_depth"] += 1
        else:
            counts["unknown_abstained"] += 1
    return kept, screen_metrics, {
        "screen_passes_before_gate": len(passed),
        "screen_passes_after_gate": len(kept),
        "passed_low_net_buy_depth": counts["passed"],
        "flagged_high_net_buy_depth": counts["flagged_high_net_buy_depth"],
        "unknown_abstained": counts["unknown_abstained"],
        "unknown_decision_policy": "abstain",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--reserve-chains", required=True)
    parser.add_argument("--gate-json", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sizing-mode", default="session_risk_budget")
    parser.add_argument("--stake-usd", type=float, default=5.0)
    parser.add_argument("--sol-usd", type=float, default=58.0)
    parser.add_argument("--fee-bps", type=int, default=95)
    parser.add_argument("--fee-mode", default="event")
    parser.add_argument("--slippage-bps", type=int, default=100)
    parser.add_argument("--screen-mode", default="all")
    parser.add_argument("--max-exit-impact-bps", type=int, default=20)
    parser.add_argument("--account-equity-usd", type=float, default=1000.0)
    parser.add_argument("--risk-budget-pct", type=float, default=0.1)
    parser.add_argument("--stress-loss-pct", type=float, default=100.0)
    parser.add_argument("--max-open-positions", type=int, default=3)
    parser.add_argument("--network-fee-lamports", type=int, default=65000)
    parser.add_argument("--hard-loss-cap-pct", type=float, default=8.0)
    parser.add_argument("--exit-horizon-ms", type=int, default=0)
    parser.add_argument("--exit-delay-states", type=int, default=0)
    args = parser.parse_args()

    decisions = json.loads(Path(args.gate_json).read_text(encoding="utf-8"))
    if "gate_decisions" in decisions:
        raise ValueError("gate-json must contain one session's mint-to-decision mapping")

    engine = load_engine()
    original_screen = engine.BASE.screen_mints
    gate_coverage = {}

    def gated_screen(rows, screen_mode):
        passed, metrics = original_screen(rows, screen_mode)
        filtered, metrics, counts = apply_entry_gate(passed, metrics, decisions)
        gate_coverage.update(counts)
        return filtered, metrics

    engine.BASE.screen_mints = gated_screen
    try:
        result = engine.run(args)
    finally:
        engine.BASE.screen_mints = original_screen

    result["coverage"]["entry_gate"] = gate_coverage
    result["metadata"]["entry_gate"] = {
        "feature": "two-second external net_buy_depth",
        "rule": "pass only when current net_buy_depth <= expanding prior-only 67th percentile",
        "minimum_prior_launches": 30,
        "session4_history": "prior eligible launches within session 4",
        "session5_history": "all session-4 launches plus earlier session-5 launches",
        "missing_feature_or_insufficient_history": "abstain",
        "applied_before_entry_construction_and_portfolio_capacity": True,
        "portfolio_slots_reallocated_to_later_passing_entries": True,
        "thresholds_frozen_before_replay": True,
    }
    for policy in result["policies"].values():
        for trade in policy.get("trades", []):
            item = decisions.get(trade.get("mint"))
            trade["entry_gate_decision"] = item.get("decision") if isinstance(item, dict) else "unknown_abstained"
            trade["entry_gate_threshold"] = item.get("threshold") if isinstance(item, dict) else None
            trade["entry_gate_net_buy_depth"] = item.get("net_buy_depth") if isinstance(item, dict) else None

    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "coverage": result["coverage"],
        "policies": {key: value["summary"] for key, value in result["policies"].items()},
    }, indent=2))


if __name__ == "__main__":
    main()
