#!/usr/bin/env python3
"""Audit exact reserve-state connectivity inside each launch's first N minutes."""
import argparse
import csv
import json
from collections import Counter, defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def reconstruct(events):
    by_mint = defaultdict(list)
    for index, event in enumerate(events):
        if event["eligible"]:
            by_mint[event["mint"]].append(index)
    components, edges = [], []
    for mint, indices in by_mint.items():
        premap = defaultdict(list)
        for index in indices:
            premap[events[index]["pre"]].append(index)
        outgoing, incoming = defaultdict(list), defaultdict(list)
        for index in indices:
            for successor in premap.get(events[index]["post"], []):
                if successor != index:
                    outgoing[index].append(successor)
                    incoming[successor].append(index)
                    edges.append((index, successor))
        adjacency = defaultdict(set)
        for source, targets in outgoing.items():
            for target in targets:
                adjacency[source].add(target)
                adjacency[target].add(source)
        visited = set()
        for seed in indices:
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
            branch = any(len(outgoing[x]) > 1 or len(incoming[x]) > 1 for x in component)
            indegree = {x: len(incoming[x]) for x in component}
            roots = [x for x in component if indegree[x] == 0]
            topo, visited_count = deque(roots), 0
            while topo:
                current = topo.popleft()
                visited_count += 1
                for successor in outgoing[current]:
                    indegree[successor] -= 1
                    if indegree[successor] == 0:
                        topo.append(successor)
            cycle = visited_count < len(component)
            ordered = []
            if not branch and not cycle and len(roots) == 1:
                current, path_seen = roots[0], set()
                while current not in path_seen:
                    path_seen.add(current)
                    ordered.append(current)
                    if len(outgoing[current]) != 1:
                        break
                    current = outgoing[current][0]
            status = "linear" if not branch and not cycle and len(ordered) == len(component) else "ambiguous"
            components.append({
                "mint": mint, "event_count": len(component),
                "status": status, "branch": branch, "cycle": cycle,
            })
    return by_mint, edges, components


def audit(launches_path, trades_path, events_path, window_minutes=10):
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

    selected, seen, conflicts = [], {}, []
    reasons = Counter()
    for row in trades:
        mint = row.get("mint")
        if mint not in launch_times or row.get("status") != "successful" or row.get("mayhem_mode") is True:
            continue
        received = parse_time(row.get("received_at"))
        launched = launch_times[mint]
        if not received or not (launched <= received < launched + timedelta(minutes=window_minutes)):
            continue
        reasons["trade_rows_considered"] += 1
        try:
            x, y, sol, token = map(int, (
                row.get("virtual_sol_reserves"), row.get("virtual_token_reserves"),
                row.get("sol_amount"), row.get("token_amount"),
            ))
        except (TypeError, ValueError):
            reasons["missing_or_non_integer"] += 1
            continue
        pre = (x - sol, y + token) if row.get("is_buy") else (x + sol, y - token)
        post = (x, y)
        if min(*pre, *post) < 0:
            reasons["negative_reserve"] += 1
            continue
        eligible = sol > 0 and token > 0 and min(*pre, *post) > 0
        reasons["eligible_price_transitions"] += int(eligible)
        reasons["zero_amount_or_nonpositive_reserve"] += int(not eligible)
        key = (mint, row.get("signature"), row.get("instruction_index"), row.get("inner_instruction_index"))
        record = {
            "mint": mint, "signature": row.get("signature"), "eligible": eligible,
            "pre": pre, "post": post, "is_buy": row.get("is_buy"),
            "sol_amount": row.get("sol_amount"), "token_amount": row.get("token_amount"),
        }
        previous = seen.get(key)
        if previous is None:
            seen[key] = record
            selected.append(record)
        elif (previous["pre"], previous["post"], previous["is_buy"], previous["sol_amount"], previous["token_amount"]) != (
            record["pre"], record["post"], record["is_buy"], record["sol_amount"], record["token_amount"]
        ):
            conflicts.append(key)
        else:
            reasons["duplicate_rows_removed"] += 1

    by_mint, edges, components = reconstruct(selected)
    comp_by_mint, linked_by_mint = defaultdict(list), defaultdict(set)
    for component in components:
        comp_by_mint[component["mint"]].append(component)
    for source, target in edges:
        linked_by_mint[selected[source]["mint"]].update((source, target))

    per_mint = []
    for mint in sorted(launch_times):
        comps, indices = comp_by_mint.get(mint, []), by_mint.get(mint, [])
        decision = decisions.get(mint)
        per_mint.append({
            "mint": mint,
            "filter_pass": decision.get("passed") if decision else None,
            "filter_decision_recorded": decision is not None,
            "eligible_reserve_events": len(indices),
            "components": len(comps),
            "linear_components": sum(x["status"] == "linear" for x in comps),
            "ambiguous_components": sum(x["status"] == "ambiguous" for x in comps),
            "largest_component_events": max((x["event_count"] for x in comps), default=0),
            "linked_events": len(linked_by_mint.get(mint, set())),
            "isolated_events": len(indices) - len(linked_by_mint.get(mint, set())),
        })
    linked = {x for edge in edges for x in edge}
    return {
        "window_minutes": window_minutes,
        "eligible_non_mayhem_launches": len(launch_times),
        "trade_rows_considered": reasons["trade_rows_considered"],
        "deduplicated_trade_events": len(selected),
        "eligible_price_transition_events": sum(x["eligible"] for x in selected),
        "zero_amount_or_nonpositive_reserve_events": sum(not x["eligible"] for x in selected),
        "missing_or_non_integer_events": reasons["missing_or_non_integer"],
        "negative_reserve_events": reasons["negative_reserve"],
        "duplicate_rows_removed": reasons["duplicate_rows_removed"],
        "conflicting_duplicate_keys": len(conflicts),
        "mints_with_eligible_transitions": len(by_mint),
        "mints_without_eligible_transitions": len(launch_times) - len(by_mint),
        "exact_reserve_edges": len(edges),
        "events_in_edges": len(linked),
        "isolated_eligible_events": sum(len(v) for v in by_mint.values()) - len(linked),
        "components": len(components),
        "linear_components": sum(x["status"] == "linear" for x in components),
        "ambiguous_components": sum(x["status"] == "ambiguous" for x in components),
        "branch_components": sum(x["branch"] for x in components),
        "cycle_components": sum(x["cycle"] for x in components),
        "mints_with_one_component": sum(len(comp_by_mint.get(m, [])) == 1 for m in by_mint),
        "mints_with_multiple_components": sum(len(comp_by_mint.get(m, [])) > 1 for m in by_mint),
        "filter_groups": {
            str(flag): {
                "mints": sum(x["filter_pass"] is flag for x in per_mint),
                "with_reserve_transitions": sum(x["filter_pass"] is flag and x["eligible_reserve_events"] > 0 for x in per_mint),
                "eligible_reserve_events": sum(x["eligible_reserve_events"] for x in per_mint if x["filter_pass"] is flag),
            } for flag in (True, False, None)
        },
        "per_mint": per_mint,
        "limitations": [
            "Exact reserve continuity orders events only within observed connected components; disconnected components remain unordered.",
            "A linear component is not necessarily a complete on-chain history; missing stream events can split a true chain.",
            "Multiple TradeEvents in one Solana transaction are not separate executable states; apply the transaction-final-state rule before hypothetical fills.",
            "This reconstructs observed reserve continuity, not SDK-exact fills, transaction inclusion, or profitability.",
            "Receipt time assigns events to the observation window but never determines reserve-chain edges.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launches", required=True)
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--events", required=True)
    parser.add_argument("--window-minutes", type=int, default=10)
    parser.add_argument("--output", required=True)
    parser.add_argument("--csv-output")
    args = parser.parse_args()
    result = audit(args.launches, args.trade_events, args.events, args.window_minutes)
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
