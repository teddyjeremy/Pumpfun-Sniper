#!/usr/bin/env python3
"""Measure reserve-price paths after a launch's first-2s filter decision."""
import argparse
import csv
import json
from collections import defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def chain_components(rows):
    premap = defaultdict(list)
    for i, row in enumerate(rows):
        premap[row["pre"]].append(i)
    outgoing, incoming = defaultdict(list), defaultdict(list)
    for i, row in enumerate(rows):
        for j in premap.get(row["post"], []):
            if i != j:
                outgoing[i].append(j)
                incoming[j].append(i)
    adjacency = defaultdict(set)
    for i, successors in outgoing.items():
        for j in successors:
            adjacency[i].add(j)
            adjacency[j].add(i)
    visited, components = set(), []
    for seed in range(len(rows)):
        if seed in visited:
            continue
        queue, component = [seed], []
        visited.add(seed)
        while queue:
            current = queue.pop()
            component.append(current)
            for neighbor in adjacency[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        indegree = {x: len(incoming[x]) for x in component}
        roots = [x for x in component if indegree[x] == 0]
        branch = any(len(outgoing[x]) > 1 or len(incoming[x]) > 1 for x in component)
        topo, visited_count = deque(roots), 0
        while topo:
            current = topo.popleft()
            visited_count += 1
            for successor in outgoing[current]:
                indegree[successor] -= 1
                if indegree[successor] == 0:
                    topo.append(successor)
        cycle, order = visited_count < len(component), []
        if not branch and not cycle and len(roots) == 1:
            current, path_seen = roots[0], set()
            while current not in path_seen:
                path_seen.add(current)
                order.append(current)
                if len(outgoing[current]) != 1:
                    break
                current = outgoing[current][0]
        status = "linear" if not branch and not cycle and len(order) == len(component) else "ambiguous"
        components.append((status, order, component))
    return components


def audit(launches_path, trades_path, events_path, window_minutes=10, decision_ms=2000):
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

    by_mint = defaultdict(list)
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
        if min(*pre, *post) < 0:
            continue
        if sol <= 0 or token <= 0 or min(*pre, *post) <= 0:
            continue
        row = dict(row)
        row["pre"], row["post"] = pre, post
        by_mint[mint].append(row)

    per_mint, exclusions = [], defaultdict(int)
    for mint, _launched in sorted(launch_times.items()):
        rows = by_mint.get(mint, [])
        if not rows:
            exclusions["no_valid_price_transitions"] += 1
            continue
        components = chain_components(rows)
        if len(components) != 1 or components[0][0] != "linear":
            exclusions["fragmented_or_ambiguous_chain"] += 1
            continue
        chain = [rows[i] for i in components[0][1]]
        # Reconstruct the full chain first; then retain each signature's final
        # same-mint TradeEvent, matching the repository's execution-state rule.
        last_index = {}
        for index, event in enumerate(chain):
            signature = event.get("signature")
            key = ("signature", str(signature)) if signature else ("row", index)
            last_index[key] = index
        executable = [chain[i] for i in sorted(last_index.values())]
        elapsed = [event.get("elapsed_ms") for event in executable]
        if any(value is None for value in elapsed):
            exclusions["missing_elapsed_ms"] += 1
            continue
        elapsed = [int(value) for value in elapsed]
        if any(later < earlier for earlier, later in zip(elapsed, elapsed[1:])):
            exclusions["receipt_time_inversion_in_chain"] += 1
            continue
        decision_indices = [i for i, value in enumerate(elapsed) if value <= decision_ms]
        if not decision_indices:
            exclusions["no_observation_at_decision"] += 1
            continue
        decision_index = decision_indices[-1]
        initial_price = chain[0]["pre"][0] / chain[0]["pre"][1]
        multiples = [event["post"][0] / event["post"][1] / initial_price for event in executable]
        decision_multiple = multiples[decision_index]
        future = multiples[decision_index + 1:]
        max_after = max([decision_multiple] + future)
        final_multiple = multiples[-1]
        max_vs_decision = max_after / decision_multiple
        final_vs_decision = final_multiple / decision_multiple
        first_1_5 = next((elapsed[i] for i in range(decision_index + 1, len(multiples))
                          if multiples[i] >= decision_multiple * 1.5), None)
        first_2 = next((elapsed[i] for i in range(decision_index + 1, len(multiples))
                        if multiples[i] >= decision_multiple * 2), None)
        per_mint.append({
            "mint": mint,
            "filter_pass": decisions.get(mint, {}).get("passed"),
            "filter_decision_recorded": mint in decisions,
            "final_transaction_states": len(executable),
            "first_event_is_create_transaction": bool(chain[0].get("is_create_transaction")),
            "decision_multiple_vs_first_observed_pre_price": decision_multiple,
            "max_additional_multiple_after_decision": max_vs_decision,
            "final_multiple_vs_decision_price": final_vs_decision,
            "max_multiple_vs_initial_after_decision": max_after,
            "hit_1_5x_after_decision_ms": first_1_5,
            "hit_2x_after_decision_ms": first_2,
            "last_observed_elapsed_ms": elapsed[-1],
        })

    def group_stats(group):
        def median(field):
            values = sorted(x[field] for x in group)
            if not values:
                return None
            middle = len(values) // 2
            return values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2
        return {
            "mints": len(group),
            "first_event_create_mints": sum(x["first_event_is_create_transaction"] for x in group),
            "median_decision_multiple_vs_initial": median("decision_multiple_vs_first_observed_pre_price"),
            "median_max_additional_multiple_after_decision": median("max_additional_multiple_after_decision"),
            "median_final_multiple_vs_decision_price": median("final_multiple_vs_decision_price"),
            "mints_with_50pct_additional_upside": sum(x["max_additional_multiple_after_decision"] >= 1.5 for x in group),
            "mints_with_100pct_additional_upside": sum(x["max_additional_multiple_after_decision"] >= 2 for x in group),
            "mints_ending_at_or_above_decision_price": sum(x["final_multiple_vs_decision_price"] >= 1 for x in group),
        }

    groups = {}
    for flag in (True, False, None):
        group = [x for x in per_mint if x["filter_pass"] is flag]
        groups[str(flag)] = group_stats(group)
        groups[str(flag)]["first_event_create_subset"] = group_stats(
            [x for x in group if x["first_event_is_create_transaction"]]
        )
    return {
        "window_minutes": window_minutes,
        "decision_ms": decision_ms,
        "eligible_non_mayhem_launches": len(launch_times),
        "single_linear_final_transaction_paths": len(per_mint),
        "excluded_mints": dict(exclusions),
        "filter_group_summary": groups,
        "per_mint": per_mint,
        "limitations": [
            "Price is virtual SOL reserves divided by virtual token reserves: a reserve mark, not an SDK quote or executable fill.",
            "Baseline is the first observed connected reserve state's inferred pre-price, not an independently verified market price at launch.",
            "Only a single exact linear reserve component is included; fragmented and ambiguous mints are excluded, not stitched.",
            "Full reserve chains are reconstructed before selecting each signature's final same-mint event, matching the repository's transaction-final-state rule.",
            "Decision timing uses local confirmed-notification receipt elapsed_ms, not exact chain execution time.",
            "Network/protocol/creator fees, slippage, latency and execution failures are not deducted; this is not profitability.",
            "This 30-minute collection has no complete 30-minute post-launch outcome windows; results cover only the first ten minutes.",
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
        rows = result["per_mint"]
        with Path(args.csv_output).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else [])
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({k: v for k, v in result.items() if k != "per_mint"}, indent=2))


if __name__ == "__main__":
    main()
