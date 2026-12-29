"""Selective entry + event-driven flow-exhaustion replay.

Research-only. Evaluates the earliest linear reserve component per mint,
enters at chain position 1 when normalized cumulative external net SOL flow
clears a frozen threshold, and exits at the first later state whose recent
five-event external net SOL flow is non-positive. No maximum hold is used.
All prices are constant-product reserve-quote proxies, not executable fills.
"""
import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def _number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _sell_lamports(token_amount, sol_reserves, token_reserves, fee_bps):
    token_amount = _int(token_amount)
    sol_reserves = _int(sol_reserves)
    token_reserves = _int(token_reserves)
    fee_bps = _int(fee_bps)
    if (token_amount is None or sol_reserves is None or token_reserves is None
            or fee_bps is None or token_amount <= 0 or sol_reserves <= 0
            or token_reserves <= 0 or fee_bps < 0 or fee_bps >= 10_000):
        return None
    gross = token_amount * sol_reserves // (token_reserves + token_amount)
    return gross * (10_000 - fee_bps) // 10_000


def _net_bps(decision, state, network_fee_lamports):
    entry_fee = _int(decision.get("entry_fee_bps"))
    exit_fee = _int(state.get("fee_bps"))
    tokens = _int(decision.get("fee_adjusted_entry_token_quote"))
    stake = _int(decision.get("stake_lamports"))
    if (entry_fee is None or exit_fee is None or tokens is None or stake is None
            or stake <= 0):
        return None, None
    out = _sell_lamports(
        tokens, state.get("post_virtual_sol_reserves"),
        state.get("post_virtual_token_reserves"), exit_fee)
    if out is None:
        return None, None
    reserve_net_bps = (out - stake) * 10_000 / stake
    network_bps = (2 * network_fee_lamports) * 10_000 / stake
    return reserve_net_bps - network_bps, network_bps


def _summary(values):
    values = sorted(values)
    if not values:
        return {
            "resolved": 0, "mean_bps": None, "median_bps": None,
            "positive_rate": None, "p10_bps": None, "p25_bps": None,
            "worst_bps": None, "cvar10_bps": None,
        }
    n = len(values)
    tail_n = max(1, math.ceil(n * 0.10))
    return {
        "resolved": n,
        "mean_bps": statistics.mean(values),
        "median_bps": statistics.median(values),
        "positive_rate": sum(value > 0 for value in values) / n,
        "p10_bps": values[max(0, math.ceil(n * 0.10) - 1)],
        "p25_bps": values[max(0, math.ceil(n * 0.25) - 1)],
        "worst_bps": values[0],
        "cvar10_bps": statistics.mean(values[:tail_n]),
    }


def build_replay(decisions_path, states_path, output_path,
                 flow_threshold=0.02, network_fee_lamports=65_000,
                 minimum_recent_external_sells=0):
    if not math.isfinite(flow_threshold):
        raise ValueError("flow_threshold must be finite")
    if network_fee_lamports < 0:
        raise ValueError("network_fee_lamports must be non-negative")
    if minimum_recent_external_sells < 0:
        raise ValueError("minimum_recent_external_sells must be non-negative")

    states = defaultdict(dict)
    for state in read_jsonl(states_path):
        component = state.get("chain_component_id")
        position = _int(state.get("chain_position"))
        if component and position is not None:
            states[component][position] = state

    decisions_by_component = defaultdict(dict)
    earliest_by_mint = {}
    for decision in read_jsonl(decisions_path):
        component = decision.get("as_of_chain_component_id")
        position = _int(decision.get("as_of_chain_position"))
        mint = decision.get("mint")
        if not component or position is None or not mint:
            continue
        decisions_by_component[component][position] = decision
        if position != 1:
            continue
        first_state = states.get(component, {}).get(0)
        if not first_state or 2 not in states.get(component, {}):
            continue
        first_slot = _int(first_state.get("slot"))
        key = (first_slot if first_slot is not None else 2**63 - 1, component)
        if mint not in earliest_by_mint or key < earliest_by_mint[mint][0]:
            earliest_by_mint[mint] = (key, decision)

    baseline_values = []
    candidate_entries = []
    candidate_first_successor = []
    dynamic_values = []
    records = []

    for _, decision in sorted(earliest_by_mint.values(), key=lambda item: item[0]):
        component = decision["as_of_chain_component_id"]
        component_states = states[component]
        entry_state = component_states.get(1)
        first_future_state = component_states.get(2)
        reserve_pair = decision.get("entry_state_post_reserves") or []
        features = decision.get("features") or {}
        net_flow = _number(features.get("external_net_sol"))
        reserve_lamports = _number(reserve_pair[0]) if len(reserve_pair) == 2 else None
        flow_ratio = (net_flow / (reserve_lamports / 1_000_000_000)
                      if net_flow is not None and reserve_lamports
                      and reserve_lamports > 0 else None)

        baseline_bps = None
        if first_future_state:
            baseline_bps, _ = _net_bps(
                decision, first_future_state, network_fee_lamports)
            if baseline_bps is not None:
                baseline_values.append(baseline_bps)

        if flow_ratio is None or flow_ratio <= flow_threshold:
            continue
        candidate_entries.append(decision)
        candidate_outcome = {
            "mint": decision["mint"],
            "decision_id": decision.get("decision_id"),
            "entry_slot": decision.get("as_of_slot"),
            "normalized_external_net_flow": flow_ratio,
            "first_successor_net_bps": baseline_bps,
            "dynamic_exit_status": "unresolved_no_trigger",
            "dynamic_exit_net_bps": None,
            "exit_chain_position": None,
            "states_to_exit": None,
        }
        if baseline_bps is not None:
            candidate_first_successor.append(baseline_bps)

        for position in sorted(p for p in component_states if p > 1):
            future_decision = decisions_by_component[component].get(position)
            future_state = component_states[position]
            if not future_decision:
                continue
            future_features = future_decision.get("features") or {}
            recent_flow = _number(
                future_features.get("recent_5_event_external_net_sol"))
            recent_sells = _int(
                future_features.get("recent_5_event_external_sell_count"))
            recent_count = _int(
                future_features.get("recent_5_event_external_count"))
            if (recent_flow is None or recent_flow > 0
                    or recent_count != 5
                    or recent_sells is None
                    or recent_sells < minimum_recent_external_sells):
                continue
            dynamic_bps, network_bps = _net_bps(
                decision, future_state, network_fee_lamports)
            if dynamic_bps is None:
                candidate_outcome["dynamic_exit_status"] = "unresolved_exit_quote_or_fee"
            else:
                candidate_outcome.update({
                    "dynamic_exit_status": "resolved",
                    "dynamic_exit_net_bps": dynamic_bps,
                    "exit_chain_position": position,
                    "states_to_exit": position - 1,
                    "network_fee_round_trip_bps": network_bps,
                })
                dynamic_values.append(dynamic_bps)
            break
        records.append(candidate_outcome)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, separators=(",", ":")) + "\n")

    resolved_dynamic = [r["dynamic_exit_net_bps"] for r in records
                        if r["dynamic_exit_status"] == "resolved"]
    unresolved_dynamic = len(records) - len(resolved_dynamic)
    summary = {
        "schema_version": "pumpfun-selective-dynamic-replay-v1",
        "entry_rule": {
            "decision_chain_position": 1,
            "normalized_external_net_flow_strictly_greater_than": flow_threshold,
            "normalization": "cumulative_external_net_sol / post_virtual_sol_reserves_in_sol",
            "one_earliest_linear_component_per_mint": True,
        },
        "exit_rule": {
            "trigger": "first later observed state where recent_5_event_external_net_sol <= 0",
            "minimum_recent_external_sell_events": minimum_recent_external_sells,
            "required_recent_external_event_window": 5,
            "maximum_hold": None,
            "untriggered_positions": "remain unresolved; never force-close at archive end",
        },
        "execution_assumptions": {
            "quote_model": "constant_product_reserve_quote_proxy",
            "network_fee_lamports_per_side": network_fee_lamports,
            "network_fee_deducted_round_trip": True,
            "slippage_haircut_bps": None,
            "priority_fee_beyond_proxy": None,
            "delay_adverse_selection": None,
            "official_sdk_quote_or_signed_fill": False,
        },
        "coverage": {
            "unique_mint_earliest_components_with_next_state": len(earliest_by_mint),
            "baseline_first_successor_resolved": len(baseline_values),
            "candidate_entries": len(candidate_entries),
            "candidate_first_successor_resolved": len(candidate_first_successor),
            "dynamic_exit_resolved": len(resolved_dynamic),
            "dynamic_exit_unresolved": unresolved_dynamic,
            "dynamic_exit_resolution_rate": (
                len(resolved_dynamic) / len(records) if records else None),
        },
        "baseline_all_first_successor_net_bps": _summary(baseline_values),
        "candidate_first_successor_net_bps": _summary(candidate_first_successor),
        "candidate_dynamic_exit_net_bps": _summary(resolved_dynamic),
        "output_path": str(output_path),
    }
    summary_path = output_path.with_suffix(".summary.json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", required=True, type=Path)
    parser.add_argument("--chain-states", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--flow-threshold", type=float, default=0.02)
    parser.add_argument("--network-fee-lamports", type=int, default=65_000)
    parser.add_argument("--minimum-recent-external-sells", type=int, default=0)
    args = parser.parse_args()
    print(json.dumps(build_replay(
        args.decisions, args.chain_states, args.output,
        args.flow_threshold, args.network_fee_lamports,
        args.minimum_recent_external_sells), indent=2))


if __name__ == "__main__":
    main()
