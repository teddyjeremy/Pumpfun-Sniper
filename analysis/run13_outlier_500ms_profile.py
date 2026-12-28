#!/usr/bin/env python3
"""Causal first-500ms flow profile for Run 13's 1.7x-before-stop outlier.

Features use successful, non-Mayhem TradeEvent rows received within 500ms.
Outcome labels are read separately and never enter feature calculations.
This is descriptive research only, not a strategy or threshold selector.
"""
import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

OUTLIER = "44PsPxs3pjy6Z6VVLSXYSsb4aSQTYJZ6WQ26nAGqpump"
SNAPSHOTS = ("500", "1000", "1500", "2000")
LAMPORTS = 1_000_000_000
INITIAL_DEPTH_SOL = 30.0


def read_jsonl(path):
    with open(path, encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if line.strip():
                yield line_no, json.loads(line)


def load_launch_creators(path):
    creators = {}
    for _, row in read_jsonl(path):
        mint = row.get("mint")
        if (not mint or row.get("eligible_for_session_cohort") is not True
                or row.get("mayhem_mode") is True):
            continue
        if mint in creators:
            raise ValueError(f"duplicate eligible launch record: {mint}")
        creators[mint] = row.get("creator_arg") or row.get("creator")
    return creators


def load_500ms_features(trade_events_path, launch_creators):
    by_mint = defaultdict(list)
    for line_no, row in read_jsonl(trade_events_path):
        if row.get("status") != "successful" or row.get("mayhem_mode") is not False:
            continue
        try:
            elapsed = float(row["elapsed_ms"])
            sol = float(row["sol_amount"]) / LAMPORTS
            token = float(row["token_amount"])
            virtual_sol = float(row["virtual_sol_reserves"])
            virtual_token = float(row["virtual_token_reserves"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 <= elapsed <= 500 and sol > 0 and token > 0
                and virtual_sol > 0 and virtual_token > 0):
            continue
        mint = row.get("mint")
        if not mint:
            continue
        wallet = row.get("user") or row.get("trader") or row.get("buyer")
        trade_creator = row.get("trade_event_creator") or row.get("creator")
        launch_creator = launch_creators.get(mint)
        is_trade_creator = bool(wallet and trade_creator and wallet == trade_creator)
        is_launch_creator = bool(wallet and launch_creator and wallet == launch_creator)
        by_mint[mint].append({
            "line": line_no, "sol": sol, "wallet": wallet,
            "buy": bool(row.get("is_buy")),
            "is_trade_creator": is_trade_creator,
            "is_launch_creator": is_launch_creator,
        })

    features = {}
    for mint, rows in by_mint.items():
        external = [r for r in rows if not r["is_trade_creator"] and not r["is_launch_creator"]]
        buys = [r for r in external if r["buy"]]
        sells = [r for r in external if not r["buy"]]
        wallet_buy = defaultdict(float)
        for row in buys:
            if row["wallet"]:
                wallet_buy[row["wallet"]] += row["sol"]
        total_wallet_buy = sum(wallet_buy.values())
        shares = [amount / total_wallet_buy for amount in wallet_buy.values()] if total_wallet_buy else []

        def role_flow(role, is_buy):
            return sum(r["sol"] for r in rows if r[role] and r["buy"] is is_buy)

        buy_sol = sum(r["sol"] for r in buys)
        sell_sol = sum(r["sol"] for r in sells)
        features[mint] = {
            "events": len(rows),
            "external_buys": len(buys),
            "external_sells": len(sells),
            "unique_buyers": len(wallet_buy),
            "external_buy_sol": buy_sol,
            "external_sell_sol": sell_sol,
            "net_buy_sol": buy_sol - sell_sol,
            "net_buy_depth": (buy_sol - sell_sol) / INITIAL_DEPTH_SOL,
            "effective_buyers": 1 / sum(s * s for s in shares) if shares else 0.0,
            "top_buyer_share": max(shares, default=0.0),
            "largest_buyer_sol": max(wallet_buy.values(), default=0.0),
            "trade_event_creator_buy_sol": role_flow("is_trade_creator", True),
            "trade_event_creator_sell_sol": role_flow("is_trade_creator", False),
            "launch_creator_buy_sol": role_flow("is_launch_creator", True),
            "launch_creator_sell_sol": role_flow("is_launch_creator", False),
        }
    return features


def percentile_le(values, value):
    return 100.0 * sum(v <= value for v in values) / len(values) if values else None


def summarize(features, cohort):
    if OUTLIER not in cohort or OUTLIER not in features:
        raise ValueError("outlier is missing from matched cohort or has no valid 500ms events")
    others = sorted(cohort - {OUTLIER})
    if len(cohort) != 73 or len(others) != 72:
        raise ValueError(f"expected 73 matched mints (outlier + 72 controls), got {len(cohort)}")
    missing = sorted(set(cohort) - set(features))
    if missing:
        raise ValueError(f"matched mints missing valid 500ms feature rows: {missing[:5]}")
    result = {}
    for key, value in features[OUTLIER].items():
        values = [features[m][key] for m in others]
        ordered = sorted(values)
        result[key] = {
            "outlier": value,
            "control_n": len(values),
            "control_median": statistics.median(values),
            "control_p25_nearest_rank": ordered[math.ceil(.25 * len(ordered)) - 1],
            "control_p75_nearest_rank": ordered[math.ceil(.75 * len(ordered)) - 1],
            "outlier_percentile_le": percentile_le(values, value),
        }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--launches", required=True)
    parser.add_argument("--target-reachability", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    target = json.loads(Path(args.target_reachability).read_text(encoding="utf-8"))
    per_snapshot = target["per_snapshot"]
    matched = set(per_snapshot[SNAPSHOTS[0]]["outcomes"])
    for snapshot in SNAPSHOTS[1:]:
        matched &= set(per_snapshot[snapshot]["outcomes"])
    features = load_500ms_features(args.trade_events, load_launch_creators(args.launches))
    profile = summarize(features, matched)
    outlier_outcome = per_snapshot["500"]["outcomes"][OUTLIER]["60000"]
    labels = defaultdict(int)
    for mint in matched:
        label = per_snapshot["500"]["outcomes"].get(mint, {}).get("60000", {}).get("target_order", "missing")
        labels[label] += 1
    output = {
        "scope": "Run 13 first 500ms receipt-time flow only; 73 mints with eligible entries at all four snapshots",
        "outlier_mint": OUTLIER,
        "outlier_outcome_60s": outlier_outcome,
        "matched_mints": len(matched),
        "control_mints": len(matched) - 1,
        "target_order_counts_at_500ms_entry_cohort": dict(sorted(labels.items())),
        "feature_profile": profile,
        "limitations": [
            "Single successful outlier; descriptive comparison only, no inferential claim or threshold selection.",
            "Receipt-time elapsed_ms is local confirmed-notification receipt time, not exact chain execution time.",
            "Reserve-chain-linked price, slot-breadth and price-reclaim features are intentionally omitted.",
            "The 500ms feature snapshot is not an execution quote and does not include latency, slippage or transaction costs.",
            "Outcome labels are used only to identify the predeclared outlier and control cohort; they are not model inputs.",
        ],
    }
    Path(args.output).write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"matched_mints": len(matched), "controls": len(matched) - 1,
                      "outlier_outcome": outlier_outcome, "output": args.output}, indent=2))


if __name__ == "__main__":
    main()
