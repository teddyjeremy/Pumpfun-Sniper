#!/usr/bin/env python3
"""Causal multi-event buy-flow acceleration replay.

Signal is evaluated at chain position 1 (two observed events), using only
position-0 and position-1 cumulative features. Entry is simulated at position 2.
The existing strict-pressure exit predicate is retained. Research only.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path
import sys

# Make sibling analysis modules importable both as a script and under pytest/importlib.
ANALYSIS_DIR = str(Path(__file__).resolve().parent)
if ANALYSIS_DIR not in sys.path:
    sys.path.insert(0, ANALYSIS_DIR)

from full_execution_replay import (
    LAMPORTS, _summarize, apply_capacity, as_int, read_jsonl, replay_one,
)


def load_chains(decisions_path, states_path):
    decisions, states = defaultdict(dict), defaultdict(dict)
    for row in read_jsonl(states_path):
        component = row.get("chain_component_id")
        pos = as_int(row.get("chain_position"))
        if component and pos is not None:
            if pos in states[component]:
                raise ValueError(f"duplicate state {component}:{pos}")
            states[component][pos] = row
    for row in read_jsonl(decisions_path):
        component = row.get("as_of_chain_component_id")
        pos = as_int(row.get("as_of_chain_position"))
        if component and pos is not None:
            if pos in decisions[component]:
                raise ValueError(f"duplicate decision {component}:{pos}")
            decisions[component][pos] = row
    return decisions, states


def num(features, key):
    value = (features or {}).get(key)
    return float(value) if isinstance(value, (int, float)) else None


def build_candidates(decisions, states, pressure_threshold, acceleration_min,
                     second_event_sell_fraction_max):
    earliest = {}
    for component, rows in decisions.items():
        d0, d1 = rows.get(0), rows.get(1)
        if d0 is None or d1 is None or 2 not in states.get(component, {}):
            continue
        mint = d1.get("mint")
        if not mint:
            continue
        slot = as_int(d0.get("as_of_slot"))
        order = (slot if slot is not None else 2**63 - 1, component)
        if mint not in earliest or order < earliest[mint][0]:
            earliest[mint] = (order, d0, d1)

    candidates = []
    diagnostics = []
    for _, d0, d1 in earliest.values():
        f0, f1 = d0.get("features") or {}, d1.get("features") or {}
        b0, b1 = num(f0, "external_buy_sol"), num(f1, "external_buy_sol")
        s0, s1 = num(f0, "external_sell_sol"), num(f1, "external_sell_sol")
        net1 = num(f1, "external_net_sol")
        reserves = d1.get("entry_state_post_reserves") or []
        sol_res = as_int(reserves[0]) if reserves else None
        if None in (b0, b1, s0, s1, net1) or sol_res is None or sol_res <= 0:
            continue
        first_buy = b0
        second_buy = b1 - b0
        second_sell = max(0.0, s1 - s0)
        pressure = net1 / (sol_res / LAMPORTS)

        # Acceleration is only defined when both event-level buy increments
        # are strictly positive. Never turn a zero first-event buy into an
        # artificial enormous ratio through an epsilon denominator.
        valid_acceleration = first_buy > 0.0 and second_buy > 0.0
        acceleration = second_buy / first_buy if valid_acceleration else None
        sell_fraction = second_sell / second_buy if second_buy > 0.0 else None
        passed = (
            pressure > pressure_threshold
            and valid_acceleration
            and acceleration is not None
            and acceleration >= acceleration_min
            and sell_fraction is not None
            and sell_fraction <= second_event_sell_fraction_max
        )
        diagnostics.append({
            "mint": d1["mint"], "component": d1["as_of_chain_component_id"],
            "pressure_ratio": pressure, "first_event_buy_sol": first_buy,
            "second_event_buy_sol": second_buy,
            "second_event_sell_sol": second_sell,
            "buy_acceleration_ratio": acceleration,
            "second_event_sell_to_buy_ratio": sell_fraction,
            "valid_positive_buy_in_both_events": valid_acceleration,
            "selected": passed,
        })
        if passed:
            candidates.append(d1)
    candidates.sort(key=lambda d: (
        as_int(d.get("as_of_slot")) if as_int(d.get("as_of_slot")) is not None else 2**63 - 1,
        d.get("mint", ""), d.get("as_of_chain_component_id", "")))
    return candidates, diagnostics


def run(decisions_path, states_path, *, pressure_threshold=0.02,
        acceleration_grid=(1.25, 1.5, 2.0),
        sell_fraction_grid=(0.5, 1.0), slippage_bps=100,
        stake_lamports=17_241_379, network_fee_lamports=65_000,
        max_positions=3):
    decisions, states = load_chains(decisions_path, states_path)
    results = []
    for accel in acceleration_grid:
        for sell_cap in sell_fraction_grid:
            candidates, diagnostics = build_candidates(
                decisions, states, pressure_threshold, accel, sell_cap)
            trades = [replay_one(
                d, decisions, states,
                entry_delay_events=1, exit_delay_events=0,
                entry_failed_attempts=0, exit_failed_attempts=0,
                slippage_bps=slippage_bps, stake_lamports=stake_lamports,
                network_fee_entry_lamports=network_fee_lamports,
                network_fee_exit_lamports=network_fee_lamports,
                max_hold_events=0, signal_position=1,
            ) for d in candidates]
            accepted, blocked = apply_capacity(trades, max_positions)
            results.append({
                "rules": {
                    "position_zero_to_one_buy_acceleration_min": accel,
                    "position_one_pressure_ratio_strictly_greater_than": pressure_threshold,
                    "position_one_second_event_sell_to_buy_max": sell_cap,
                    "signal_position": 1, "entry_fill_position": 2,
                },
                "diagnostic_mints": len(diagnostics),
                "signal_candidates": len(candidates),
                "capacity_accepted": len(accepted),
                "capacity_blocked": len(blocked),
                "accepted_summary": _summarize(accepted),
                "blocked_summary": _summarize(blocked),
                "trades": accepted,
                "blocked_trades": blocked,
                "signal_diagnostics": diagnostics,
            })
    return {
        "schema_version": "multi-event-buy-flow-acceleration-v1",
        "definition": (
            "At position 1, derive per-event buy/sell SOL increments by differencing "
            "causal cumulative features at positions 0 and 1. Both event-level buy "
            "increments must be strictly positive before acceleration is calculated; "
            "zero-buy first events are rejected, never epsilon-divided. Require "
            "cumulative net pressure above threshold and bounded second-event "
            "sell/buy ratio. Fill at position 2. No future event is used."
        ),
        "input": {
            "decision_rows": sum(1 for _ in read_jsonl(decisions_path)),
            "chain_state_rows": sum(1 for _ in read_jsonl(states_path)),
        },
        "execution_assumptions": {
            "slippage_haircut_bps_each_side": slippage_bps,
            "network_fee_lamports_per_side": network_fee_lamports,
            "max_positions": max_positions,
            "entry_delay_events": 1,
            "quote": "size-dependent constant-product reserve reconstruction",
            "exit": "unchanged strict-pressure five-event flow-exhaustion rule",
            "limitations": [
                "event-count delay is not measured wall-clock or transaction inclusion latency",
                "slippage is a synthetic haircut, not measured fill slippage",
                "not official SDK quotes or signed fills",
                "same-slot cross-mint ordering is approximate",
                "these historical cohorts are development data, not untouched validation"
            ]
        },
        "sweep": results,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--decisions", required=True, type=Path)
    p.add_argument("--states", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--pressure-threshold", type=float, default=0.02)
    p.add_argument("--acceleration-grid", default="1.25,1.5,2.0")
    p.add_argument("--sell-fraction-grid", default="0.5,1.0")
    p.add_argument("--slippage-bps", type=int, default=100)
    p.add_argument("--stake-lamports", type=int, default=17_241_379)
    p.add_argument("--network-fee-lamports", type=int, default=65_000)
    p.add_argument("--max-positions", type=int, default=3)
    a = p.parse_args()
    result = run(
        a.decisions, a.states, pressure_threshold=a.pressure_threshold,
        acceleration_grid=tuple(float(x) for x in a.acceleration_grid.split(",")),
        sell_fraction_grid=tuple(float(x) for x in a.sell_fraction_grid.split(",")),
        slippage_bps=a.slippage_bps, stake_lamports=a.stake_lamports,
        network_fee_lamports=a.network_fee_lamports,
        max_positions=a.max_positions)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps([{
        "rules": x["rules"], "candidates": x["signal_candidates"],
        "accepted": x["capacity_accepted"], "blocked": x["capacity_blocked"],
        "summary": x["accepted_summary"],
    } for x in result["sweep"]], indent=2))


if __name__ == "__main__":
    main()
