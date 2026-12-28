#!/usr/bin/env python3
"""Chronological multi-session walk-forward regime evaluator.

Inputs are per-session feature snapshots, collector launch records, and optional
strict replay outcomes. Sessions are processed in manifest order; launches are
ordered by notification_received_at. A launch never updates normalization or
expert outcomes until all of its own predictions have been emitted.

This is a research harness, not a profitability claim or execution system.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from analysis.dynamic_regime_adaptation import CausalRobustNormalizer
from analysis.dynamic_strategy_walkforward_adapter import evaluate_snapshot_entry
from analysis.dynamic_regime_experts import (
    RegimeOutcomeLedger, infer_regimes, policy_decision,
)

FEATURE_NAMES = (
    "net_buy_depth", "buy_depth", "sell_depth", "unique_buyer_rate",
    "effective_buyers", "top_buyer_share", "largest_buy_depth",
    "buy_acceleration", "late_net_flow", "sell_acceleration",
    "buy_flow_decay", "negative_net_flow", "creator_net_sell",
    "launch_creator_net_sell", "trade_event_creator_net_sell",
    "creator_identity_coverage", "price_impact", "price_reclaim", "same_slot_buyer_breadth",
    "wallet_recurrence",
)


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                yield line_no, json.loads(line)


def load_session(session):
    launches = {}
    for line_no, row in read_jsonl(session["launches"]):
        mint = row.get("mint")
        stamp = row.get("notification_received_at")
        if not mint or not stamp or row.get("eligible_for_session_cohort") is False:
            continue
        if row.get("mayhem_mode") is True:
            continue
        if mint in launches:
            # Duplicate create records are not allowed to silently reset order.
            raise ValueError(f"duplicate launch mint {mint} in {session['session_id']}")
        launches[mint] = {"timestamp": stamp, "slot": row.get("slot"), "line": line_no}

    snapshots = defaultdict(list)
    for _, row in read_jsonl(session["features"]):
        mint = row.get("mint")
        if mint in launches:
            snapshots[mint].append(row)
    for mint in snapshots:
        snapshots[mint].sort(key=lambda row: int(row["snapshot_ms"]))

    outcomes = {}
    outcome_path = session.get("outcomes")
    if outcome_path:
        if str(outcome_path).lower().endswith(".json"):
            payload = json.loads(Path(outcome_path).read_text(encoding="utf-8"))
            rows = payload.get("trades", []) if isinstance(payload, dict) else payload
            for row in rows:
                mint = row.get("mint")
                status = row.get("status")
                exit_kind = row.get("exit")
                if not mint:
                    continue
                if status == "resolved" and exit_kind == "TP":
                    outcomes[mint] = "tp"
                elif status == "resolved" and exit_kind == "SL":
                    outcomes[mint] = "sl"
                elif status == "unresolved":
                    outcomes[mint] = "unresolved"
        else:
            for _, row in read_jsonl(outcome_path):
                mint = row.get("mint")
                outcome = row.get("outcome")
                if mint and outcome:
                    if outcome not in {"tp", "sl", "time", "unresolved"}:
                        raise ValueError(f"invalid outcome {outcome!r} for {mint}")
                    outcomes[mint] = outcome
    return launches, snapshots, outcomes


def run_walkforward(manifest, min_local=20, window=200, shrink_n=40,
                    tp_gain=0.08, sl_loss=0.05, round_trip_cost=0.0):
    normalizer = CausalRobustNormalizer(
        priors={name: {"median": 0.0, "scale": 1.0} for name in FEATURE_NAMES},
        window=window, min_local=min_local, shrink_n=shrink_n
    )
    ledger = RegimeOutcomeLedger(min_resolved=20)
    prior_wallet_fingerprints = set()
    predictions = []
    session_summaries = []

    for session in manifest:
        launches, snapshots, outcomes = load_session(session)
        ordered = sorted(launches.items(), key=lambda item: (
            item[1]["timestamp"], item[1]["line"], item[0]
        ))
        summary = {
            "session_id": session["session_id"],
            "launches_in_collector": len(launches),
            "launches_with_features": 0,
            "launches_without_features": 0,
            "predictions": 0,
            "paper_candidates": 0,
            "abstentions": 0,
            "contract_actions": {"enter": 0, "monitor": 0, "abstain": 0, "reject": 0},
            "outcomes_available": 0,
            "outcomes": {"tp": 0, "sl": 0, "time": 0, "unresolved": 0},
        }

        for mint, meta in ordered:
            rows = snapshots.get(mint, [])
            if not rows:
                summary["launches_without_features"] += 1
                continue
            summary["launches_with_features"] += 1
            attribution_state = "unknown"
            attribution_snapshot = None
            # Compute the baseline once per launch. It remains frozen across all
            # snapshots, avoiding repeated rolling median/MAD sorts per feature.
            baseline_state = normalizer.snapshot()

            for row_index, row in enumerate(rows):
                raw = dict(row.get("features") or {})
                current_wallets = set(row.get("wallet_fingerprints") or [])
                if "wallet_fingerprints" in row:
                    raw["wallet_recurrence"] = float(len(current_wallets & prior_wallet_fingerprints))
                z = {}
                for name in FEATURE_NAMES:
                    if name not in raw or raw[name] is None:
                        continue
                    baseline = baseline_state.get(name, {"median": 0.0, "scale": 1.0})
                    value = (float(raw[name]) - baseline["median"]) / baseline["scale"]
                    z[name] = max(-4.0, min(4.0, value))
                regime = infer_regimes(z)
                decision = policy_decision(
                    regime, ledger, tp_gain, sl_loss,
                    round_trip_cost=round_trip_cost,
                )
                snapshot_ms = int(row["snapshot_ms"])
                contract_decision = evaluate_snapshot_entry(row, regime.get("state", "unknown"))
                record = {
                    "session_id": session["session_id"],
                    "mint": mint,
                    "launch_received_at": meta["timestamp"],
                    "snapshot_ms": snapshot_ms,
                    "regime": regime.get("state", "unknown"),
                    "probabilities": regime.get("probabilities", {}),
                    "entropy": regime.get("entropy"),
                    "max_feature_coverage": regime.get("max_feature_coverage", 0.0),
                    "decision": decision["decision"],
                    "contract_decision": contract_decision,
                    "mean_utility": decision["mean"],
                    "uncertainty": decision["uncertainty"],
                    "lower_confidence_utility": decision["lower_confidence_utility"],
                    "expert_estimates": decision["expert_estimates"],
                    "normalized_features": z,
                    "normalizer_state_before_launch": baseline_state if row_index == 0 else None,
                    "feature_quality": row.get("quality", {}),
                    "warning": "Receipt-time chronology; structural expert weights are untrained hypotheses. No executable P&L implied.",
                }
                predictions.append(record)
                summary["predictions"] += 1
                summary["contract_actions"][contract_decision["action"]] += 1
                if decision["decision"] == "paper_candidate":
                    summary["paper_candidates"] += 1
                else:
                    summary["abstentions"] += 1
                if snapshot_ms == 2000 or (attribution_snapshot is None and snapshot_ms >= 1500):
                    attribution_state = regime.get("state", "unknown")
                    attribution_snapshot = snapshot_ms

            # Only after every prediction for this launch is frozen may the
            # launch's terminal feature vector update the session normalizer.
            terminal_row = rows[-1]
            terminal = terminal_row.get("features") or {}
            prior_wallet_fingerprints.update(terminal_row.get("wallet_fingerprints") or [])
            for name in FEATURE_NAMES:
                if name in terminal and terminal[name] is not None:
                    normalizer.update(name, terminal[name])

            # Labels become available only after this launch's observation
            # window is complete. They cannot affect this launch's own scores.
            outcome = outcomes.get(mint)
            if outcome:
                summary["outcomes_available"] += 1
                summary["outcomes"][outcome] += 1
                if attribution_state != "unknown":
                    ledger.record(attribution_state, outcome)

        session_summaries.append(summary)

    return {
        "protocol": "chronological_launch_walk_forward_v1",
        "session_order": [s["session_id"] for s in manifest],
        "normalizer": normalizer.snapshot(),
        "expert_ledger": ledger.rows,
        "sessions": session_summaries,
        "predictions": predictions,
        "limitations": [
            "Session order is the manifest order and must be chronological.",
            "Launch order uses notification_received_at, not exact chain execution time.",
            "Features must already be causal first-10-second snapshots.",
            "Expert weights remain structural priors; they are not fitted coefficients.",
            "Legacy TP/SL expert utility is diagnostic only and is never passed as entry net utility.",
            "The canonical entry contract abstains unless a snapshot carries explicit security, sellability, execution-cost, capacity and independently computed utility context.",
            "Unresolved and time outcomes never update TP/SL probabilities.",
            "No return distribution, fees, fills, or executable P&L is inferred from outcome labels alone.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, help="JSON array of sessions in chronological order")
    parser.add_argument("--output", required=True)
    parser.add_argument("--min-local", type=int, default=20)
    parser.add_argument("--window", type=int, default=200)
    parser.add_argument("--shrink-n", type=int, default=40)
    parser.add_argument("--tp-gain", type=float, default=0.08)
    parser.add_argument("--sl-loss", type=float, default=0.05)
    parser.add_argument("--round-trip-cost", type=float, default=0.0)
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    result = run_walkforward(
        manifest, args.min_local, args.window, args.shrink_n,
        args.tp_gain, args.sl_loss, args.round_trip_cost,
    )
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "session_order": result["session_order"],
        "sessions": result["sessions"],
        "prediction_count": len(result["predictions"]),
        "output": args.output,
    }, indent=2))


if __name__ == "__main__":
    main()
