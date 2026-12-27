#!/usr/bin/env python3
"""Explore causal pullback/reclaim triggers on exact first-ten-minute reserve paths."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

from launch_window_price_path_audit import chain_components, parse_time, read_jsonl


def build_paths(launches_path, trades_path, events_path, window_minutes=10, decision_ms=2000):
    launches, trades, log = list(read_jsonl(launches_path)), list(read_jsonl(trades_path)), list(read_jsonl(events_path))
    started = next((x for x in log if x.get("type") == "collector_started"), None)
    if not started:
        raise ValueError("events.jsonl has no collector_started event")
    deadline = parse_time(started.get("collection_deadline_at"))
    if deadline is None:
        deadline = parse_time(started["started_at"]) + timedelta(minutes=int(started["duration_minutes"]))
    launch_times = {}
    for launch in launches:
        if launch.get("mayhem_mode") is False:
            launched = parse_time(launch.get("notification_received_at"))
            if launched and launched + timedelta(minutes=window_minutes) <= deadline:
                launch_times[launch["mint"]] = launched
    decisions = {x["mint"]: x for x in log if x.get("type") == "launch_filter_decision" and x.get("mint")}
    grouped = defaultdict(list)
    for row in trades:
        mint = row.get("mint")
        if mint not in launch_times or row.get("status") != "successful" or row.get("mayhem_mode") is True:
            continue
        received = parse_time(row.get("received_at"))
        launched = launch_times[mint]
        if not received or not (launched <= received < launched + timedelta(minutes=window_minutes)):
            continue
        try:
            x, y, sol, token = map(int, (
                row.get("virtual_sol_reserves"), row.get("virtual_token_reserves"),
                row.get("sol_amount"), row.get("token_amount"),
            ))
        except (TypeError, ValueError):
            continue
        pre = (x - sol, y + token) if row.get("is_buy") else (x + sol, y - token)
        post = (x, y)
        if min(*pre, *post) <= 0 or sol <= 0 or token <= 0:
            continue
        record = dict(row)
        record["pre"], record["post"] = pre, post
        grouped[mint].append(record)

    paths, excluded = {}, defaultdict(int)
    for mint, rows in grouped.items():
        components = chain_components(rows)
        if len(components) != 1 or components[0][0] != "linear":
            excluded["fragmented_or_ambiguous"] += 1
            continue
        chain = [rows[i] for i in components[0][1]]
        final_indices = {}
        for index, event in enumerate(chain):
            signature = event.get("signature")
            key = ("signature", str(signature)) if signature else ("row", index)
            final_indices[key] = index
        executable = [chain[i] for i in sorted(final_indices.values())]
        if any(event.get("elapsed_ms") is None for event in executable):
            excluded["missing_elapsed_ms"] += 1
            continue
        elapsed = [int(event["elapsed_ms"]) for event in executable]
        if any(b < a for a, b in zip(elapsed, elapsed[1:])):
            excluded["receipt_time_inversion"] += 1
            continue
        decision_indices = [i for i, value in enumerate(elapsed) if value <= decision_ms]
        if not decision_indices:
            excluded["no_decision_observation"] += 1
            continue
        prices = [event["post"][0] / event["post"][1] for event in executable]
        paths[mint] = {
            "mint": mint,
            "filter_pass": decisions.get(mint, {}).get("passed"),
            "first_event_is_create_transaction": bool(chain[0].get("is_create_transaction")),
            "elapsed_ms": elapsed,
            "prices": prices,
            "decision_index": decision_indices[-1],
        }
    return paths, {"eligible_launches": len(launch_times), "single_linear_paths": len(paths), "excluded": dict(excluded)}


def first_pullback_reclaim(prices, start_index, drawdown_fraction, reclaim_fraction):
    """Return first reclaim index after a peak-to-trough pullback; otherwise None."""
    if start_index >= len(prices) - 1:
        return None
    peak, trough, in_pullback = prices[start_index], None, False
    for index in range(start_index + 1, len(prices)):
        price = prices[index]
        if not in_pullback:
            if price > peak:
                peak = price
            elif price <= peak * (1 - drawdown_fraction):
                in_pullback, trough = True, price
        elif price < trough:
            trough = price
        elif price >= trough * (1 + reclaim_fraction):
            return index
    return None


def summarize(paths, drawdown_fraction, reclaim_fraction):
    entries = []
    for path in paths.values():
        prices = path["prices"]
        entry_index = first_pullback_reclaim(prices, path["decision_index"], drawdown_fraction, reclaim_fraction)
        if entry_index is None or entry_index >= len(prices) - 1:
            continue
        entry_price, future = prices[entry_index], prices[entry_index + 1:]
        entries.append({
            "mint": path["mint"],
            "filter_pass": path["filter_pass"],
            "first_event_is_create_transaction": path["first_event_is_create_transaction"],
            "entry_elapsed_ms": path["elapsed_ms"][entry_index],
            "entry_multiple_vs_decision_price": entry_price / prices[path["decision_index"]],
            "max_multiple_after_entry": max(future + [entry_price]) / entry_price,
            "min_multiple_after_entry": min(future + [entry_price]) / entry_price,
            "final_multiple_after_entry": prices[-1] / entry_price,
        })

    def stats(group):
        def median(field):
            values = sorted(x[field] for x in group)
            if not values:
                return None
            middle = len(values) // 2
            return values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2
        return {
            "entries": len(group),
            "median_entry_multiple_vs_decision": median("entry_multiple_vs_decision_price"),
            "median_max_multiple_after_entry": median("max_multiple_after_entry"),
            "median_min_multiple_after_entry": median("min_multiple_after_entry"),
            "median_final_multiple_after_entry": median("final_multiple_after_entry"),
            "hit_20pct_upside": sum(x["max_multiple_after_entry"] >= 1.2 for x in group),
            "hit_50pct_upside": sum(x["max_multiple_after_entry"] >= 1.5 for x in group),
            "ended_at_or_above_entry": sum(x["final_multiple_after_entry"] >= 1 for x in group),
        }

    groups = {}
    for flag in (True, False, None):
        group = [x for x in entries if x["filter_pass"] is flag]
        groups[str(flag)] = stats(group)
        groups[str(flag)]["create_baseline_subset"] = stats(
            [x for x in group if x["first_event_is_create_transaction"]]
        )
    return {"drawdown_fraction": drawdown_fraction, "reclaim_fraction": reclaim_fraction,
            "total_entries": len(entries), "filter_groups": groups, "entries": entries}


def audit(launches_path, trades_path, events_path, window_minutes=10, decision_ms=2000):
    paths, coverage = build_paths(launches_path, trades_path, events_path, window_minutes, decision_ms)
    configurations = [
        (0.10, 0.05), (0.10, 0.10), (0.10, 0.15),
        (0.20, 0.05), (0.20, 0.10), (0.20, 0.15),
        (0.30, 0.05), (0.30, 0.10), (0.30, 0.15),
    ]
    return {
        "coverage": coverage,
        "window_minutes": window_minutes,
        "decision_ms": decision_ms,
        "configurations": [summarize(paths, drawdown, reclaim) for drawdown, reclaim in configurations],
        "limitations": [
            "Pullback and reclaim are causal event-sequence triggers on reserve marks, not SDK-exact fills.",
            "No fees, slippage, priority fees, latency, failed execution or portfolio capacity are modeled.",
            "Only single linear reserve paths are included; fragmented mints are excluded.",
            "The trigger grid is exploratory and must not be tuned to this one collection as if it were a holdout.",
            "The collection has no complete 30-minute post-launch outcomes; results are limited to ten minutes.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launches", required=True)
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--events", required=True)
    parser.add_argument("--window-minutes", type=int, default=10)
    parser.add_argument("--decision-ms", type=int, default=2000)
    parser.add_argument("--output", required=True)
    parser.add_argument("--csv-output")
    args = parser.parse_args()
    result = audit(args.launches, args.trade_events, args.events, args.window_minutes, args.decision_ms)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.csv_output:
        rows = [entry for config in result["configurations"] for entry in config["entries"]]
        fields = list(rows[0]) + ["drawdown_fraction", "reclaim_fraction"] if rows else []
        with Path(args.csv_output).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for config in result["configurations"]:
                for entry in config["entries"]:
                    writer.writerow({**entry, "drawdown_fraction": config["drawdown_fraction"],
                                     "reclaim_fraction": config["reclaim_fraction"]})
    print(json.dumps({"coverage": result["coverage"], "configurations": [
        {k: v for k, v in config.items() if k != "entries"} for config in result["configurations"]
    ]}, indent=2))


if __name__ == "__main__":
    main()
