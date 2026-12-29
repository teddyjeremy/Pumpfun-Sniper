#!/usr/bin/env python3
"""Matched same-mint pre/post creator-net-sell successor-quote audit.

For each first linear reserve component, locate the first observed cumulative
creator-net-sell crossing from <=0 to >0. Compare the immediate successor
fee-adjusted reserve quote for (a) the state immediately before the crossing,
(b) the crossing state, and (c) the first two subsequent external-flow changes.

The pre-crossing state's successor is the creator-crossing state itself. This
is an event-impact decomposition, not a same-duration treatment/control trial.
All outcomes are reserve-quote proxies, not executable PnL.
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def read_jsonl(path: Path):
    with path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: expected object")
            yield row


def first_creator_net_sell_crossing(decisions):
    previous = None
    for index, decision in enumerate(decisions):
        value = (decision.get("features") or {}).get("launch_creator_net_sell_sol")
        if value is None:
            continue
        if previous is not None and previous <= 0 and value > 0:
            return index
        previous = value
    return None


def fee_adjusted_successor_bps(decision, successor):
    if successor is None:
        return None
    try:
        token_amount = int(decision["fee_adjusted_entry_token_quote"])
        stake = int(decision["stake_lamports"])
        exit_fee = int(successor["fee_bps"])
        sol_reserves = int(successor["post_virtual_sol_reserves"])
        token_reserves = int(successor["post_virtual_token_reserves"])
    except (KeyError, TypeError, ValueError):
        return None
    if token_amount <= 0 or stake <= 0 or sol_reserves <= 0 or token_reserves <= 0:
        return None
    gross_sol = token_amount * sol_reserves // (token_reserves + token_amount)
    net_sol = gross_sol * (10_000 - exit_fee) // 10_000
    return (net_sol - stake) * 10_000 / stake


def external_sequence_label(first_delta, second_delta):
    first = "buy" if first_delta > 0 else "sell"
    second = "buy" if second_delta > 0 else "sell"
    return f"{first}_then_{second}"


def describe(values):
    xs = sorted(float(value) for value in values if value is not None)
    if not xs:
        return {"n": 0, "median_bps": None, "mean_bps": None,
                "p10_bps": None, "positive_pct": None}
    position = 0.1 * (len(xs) - 1)
    lower = int(position)
    upper = min(lower + 1, len(xs) - 1)
    p10 = xs[lower] + (xs[upper] - xs[lower]) * (position - lower)
    return {
        "n": len(xs),
        "median_bps": statistics.median(xs),
        "mean_bps": statistics.mean(xs),
        "p10_bps": p10,
        "positive_pct": 100 * sum(value > 0 for value in xs) / len(xs),
    }


def analyse_session(session_id, directory: Path):
    decisions_path = directory / "decision_examples.jsonl"
    states_path = directory / "chain_states.jsonl"
    states = {
        (row.get("chain_component_id"), row.get("chain_position")): row
        for row in read_jsonl(states_path)
    }
    components = defaultdict(list)
    for row in read_jsonl(decisions_path):
        component_id = row.get("as_of_chain_component_id")
        # Keep the first reconstructed linear component per mint.
        if isinstance(component_id, str) and component_id.endswith(":1"):
            components[component_id].append(row)

    rows = []
    excluded = Counter()
    for component_id, decisions in components.items():
        decisions.sort(key=lambda row: row.get("as_of_chain_position", -1))
        crossing_index = first_creator_net_sell_crossing(decisions)
        if crossing_index is None:
            excluded["no_observed_nonpositive_to_positive_creator_net_sell_crossing"] += 1
            continue
        if crossing_index == 0:
            excluded["no_pre_crossing_decision"] += 1
            continue

        before = decisions[crossing_index - 1]
        crossing = decisions[crossing_index]
        before_position = before.get("as_of_chain_position")
        crossing_position = crossing.get("as_of_chain_position")
        if before_position is None or crossing_position != before_position + 1:
            excluded["pre_crossing_decision_not_adjacent"] += 1
            continue

        pre_successor = states.get((component_id, before_position + 1))
        crossing_successor = states.get((component_id, crossing_position + 1))
        if pre_successor is None or crossing_successor is None:
            excluded["missing_pre_or_crossing_successor_state"] += 1
            continue

        pre_edge = fee_adjusted_successor_bps(before, pre_successor)
        crossing_edge = fee_adjusted_successor_bps(crossing, crossing_successor)
        if pre_edge is None or crossing_edge is None:
            excluded["pre_or_crossing_quote_unresolved"] += 1
            continue

        baseline_external = (crossing.get("features") or {}).get("external_net_sol")
        if baseline_external is None:
            excluded["external_flow_baseline_missing"] += 1
            continue

        previous_external = baseline_external
        external_changes = []
        for decision in decisions[crossing_index + 1:]:
            value = (decision.get("features") or {}).get("external_net_sol")
            if value is None:
                continue
            delta = value - previous_external
            if abs(delta) > 1e-12:
                external_changes.append((decision, delta))
                previous_external = value
                if len(external_changes) == 2:
                    break

        post_edges = []
        for decision, delta in external_changes:
            position = decision.get("as_of_chain_position")
            successor = states.get((component_id, position + 1)) if position is not None else None
            post_edges.append({
                "delta_sol": delta,
                "label": "buy" if delta > 0 else "sell",
                "edge_bps": fee_adjusted_successor_bps(decision, successor),
                "successor_available": successor is not None,
            })

        row = {
            "session_id": session_id,
            "mint": crossing.get("mint"),
            "component_id": component_id,
            "creator_net_sell_sol_at_crossing": (crossing.get("features") or {}).get("launch_creator_net_sell_sol"),
            "pre_crossing_edge_bps": pre_edge,
            "at_crossing_edge_bps": crossing_edge,
            "first_external_delta_sol": post_edges[0]["delta_sol"] if post_edges else None,
            "first_external_label": post_edges[0]["label"] if post_edges else None,
            "after_first_external_edge_bps": post_edges[0]["edge_bps"] if post_edges else None,
            "second_external_delta_sol": post_edges[1]["delta_sol"] if len(post_edges) > 1 else None,
            "second_external_label": post_edges[1]["label"] if len(post_edges) > 1 else None,
            "after_second_external_edge_bps": post_edges[1]["edge_bps"] if len(post_edges) > 1 else None,
        }
        row["delta_crossing_vs_pre_bps"] = crossing_edge - pre_edge
        row["delta_after_first_vs_pre_bps"] = (
            post_edges[0]["edge_bps"] - pre_edge
            if post_edges and post_edges[0]["edge_bps"] is not None else None
        )
        row["delta_after_second_vs_pre_bps"] = (
            post_edges[1]["edge_bps"] - pre_edge
            if len(post_edges) > 1 and post_edges[1]["edge_bps"] is not None else None
        )
        rows.append(row)

    def summarize(subset):
        return {
            "pre_crossing_edge_bps": describe([row["pre_crossing_edge_bps"] for row in subset]),
            "at_crossing_edge_bps": describe([row["at_crossing_edge_bps"] for row in subset]),
            "after_first_external_edge_bps": describe([row["after_first_external_edge_bps"] for row in subset]),
            "after_second_external_edge_bps": describe([row["after_second_external_edge_bps"] for row in subset]),
            "delta_crossing_vs_pre_bps": describe([row["delta_crossing_vs_pre_bps"] for row in subset]),
            "delta_after_first_vs_pre_bps": describe([row["delta_after_first_vs_pre_bps"] for row in subset]),
            "delta_after_second_vs_pre_bps": describe([row["delta_after_second_vs_pre_bps"] for row in subset]),
        }

    sequences = {}
    for label in ("buy_then_buy", "buy_then_sell", "sell_then_buy", "sell_then_sell"):
        subset = [
            row for row in rows
            if row["first_external_label"] and row["second_external_label"]
            and external_sequence_label(
                row["first_external_delta_sol"], row["second_external_delta_sol"]
            ) == label
        ]
        sequences[label] = {"mints": len(subset), **summarize(subset)}

    return {
        "session_id": session_id,
        "first_component_count": len(components),
        "matched_creator_crossing_count": len(rows),
        "with_one_or_more_external_changes": sum(row["first_external_label"] is not None for row in rows),
        "with_two_external_changes": sum(row["second_external_label"] is not None for row in rows),
        "exclusions": dict(excluded),
        "overall": summarize(rows),
        "external_sequences": sequences,
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session5-dir", type=Path, required=True)
    parser.add_argument("--run13-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    # Session 5 (index 5) is treated as the earlier development session;
    # Run 13 (index 13) is the later chronological replication/holdout.
    session5 = analyse_session("session5", args.session5_dir)
    run13 = analyse_session("run13", args.run13_dir)
    output = {
        "schema_version": "pumpfun-matched-creator-sell-pre-post-audit-v1",
        "research_only": True,
        "chronology": {
            "development_session": "session5",
            "later_replication_session": "run13",
            "threshold_fitting": False,
            "holdout_status": "descriptive chronological replication only; no model or threshold was fitted",
        },
        "method": {
            "creator_crossing": "first observed transition of cumulative launch_creator_net_sell_sol from <=0 to >0 within first linear reserve component",
            "pre_state": "immediately preceding decision/chain position; its immediate successor is the creator-net-sell crossing state",
            "crossing_state": "decision at the first positive cumulative creator net-sell state; outcome uses its immediate next chain successor",
            "post_states": "first and second later changes in cumulative external_net_sol; each outcome uses that decision's immediate next chain successor",
            "quote": "constant-product reserve sell quote with recorded entry and successor protocol+creator fee schedules",
            "excluded_costs": "network/priority fees, slippage, latency, failed fills and sellability uncertainty",
            "interpretation": "event-level matched decomposition, not a same-duration treatment/control trial or executable PnL",
        },
        "sessions": [session5, run13],
    }
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "chronology": output["chronology"],
        "sessions": [{
            "session_id": session["session_id"],
            "first_component_count": session["first_component_count"],
            "matched_creator_crossing_count": session["matched_creator_crossing_count"],
            "with_one_or_more_external_changes": session["with_one_or_more_external_changes"],
            "with_two_external_changes": session["with_two_external_changes"],
            "exclusions": session["exclusions"],
            "overall": session["overall"],
            "external_sequences": session["external_sequences"],
        } for session in output["sessions"]],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
