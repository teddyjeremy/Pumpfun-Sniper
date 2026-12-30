#!/usr/bin/env python3
"""Causal pre-trigger pressure entry replay.

Predictive signal is evaluated at chain position 0 using only that event and
its post-event reserve state. The simulated buy fills at position 1 (one
observed event later). Baseline strict pressure is evaluated at position 1
and fills at position 2 under the same one-event execution delay.
This is an exploratory threshold sweep, not an untouched validation.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from full_execution_replay import (
    LAMPORTS, _summarize, apply_capacity, as_int, load_inputs, read_jsonl, replay_one
)


def load_position_zero(decisions_path, states_path):
    states = defaultdict(dict)
    for row in read_jsonl(states_path):
        component = row.get("chain_component_id")
        position = as_int(row.get("chain_position"))
        if component and position is not None:
            states[component][position] = row
    decisions = defaultdict(dict)
    earliest = {}
    for row in read_jsonl(decisions_path):
        component = row.get("as_of_chain_component_id")
        position = as_int(row.get("as_of_chain_position"))
        mint = row.get("mint")
        if not component or position is None or not mint:
            continue
        decisions[component][position] = row
        if position != 0:
            continue
        first_state = states.get(component, {}).get(0)
        next_state = states.get(component, {}).get(1)
        if first_state is None or next_state is None:
            continue
        slot = as_int(first_state.get("slot"))
        key = (slot if slot is not None else 2**63 - 1, component)
        if mint not in earliest or key < earliest[mint][0]:
            earliest[mint] = (key, row)
    return [v[1] for v in earliest.values()], decisions, states


def pressure_ratio(decision):
    features = decision.get("features") or {}
    flow = features.get("external_net_sol")
    reserves = decision.get("entry_state_post_reserves") or []
    if not isinstance(flow, (int, float)) or not reserves:
        return None
    sol_reserve = as_int(reserves[0])
    if sol_reserve is None or sol_reserve <= 0:
        return None
    return float(flow) / (sol_reserve / LAMPORTS)


def replay_candidates(candidates, decisions, states, *, threshold, slippage_bps,
                     stake_lamports, network_fee_lamports, max_positions):
    selected = [d for d in candidates
                if (pressure_ratio(d) is not None and pressure_ratio(d) > threshold)]
    selected.sort(key=lambda d: (
        as_int(d.get("as_of_slot")) if as_int(d.get("as_of_slot")) is not None else 2**63 - 1,
        d.get("mint", ""), d.get("as_of_chain_component_id", "")))
    trades = [replay_one(
        d, decisions, states,
        entry_delay_events=1, exit_delay_events=0,
        entry_failed_attempts=0, exit_failed_attempts=0,
        slippage_bps=slippage_bps, stake_lamports=stake_lamports,
        network_fee_entry_lamports=network_fee_lamports,
        network_fee_exit_lamports=network_fee_lamports,
        max_hold_events=0, signal_position=0,
    ) for d in selected]
    accepted, blocked = apply_capacity(trades, max_positions)
    return {
        "threshold_ratio_strictly_greater_than": threshold,
        "signal_candidates": len(selected),
        "capacity_accepted": len(accepted),
        "capacity_blocked": len(blocked),
        "accepted_summary": _summarize(accepted),
        "blocked_summary": _summarize(blocked),
        "trades": accepted,
        "blocked_trades": blocked,
    }


def run(decisions_path, states_path, *, thresholds=(0.005, 0.01, 0.02, 0.05, 0.10),
        slippage_bps=100, stake_lamports=17_241_379,
        network_fee_lamports=65_000, max_positions=3):
    early, early_decisions, early_states = load_position_zero(decisions_path, states_path)
    predictive = [
        replay_candidates(early, early_decisions, early_states,
                          threshold=t, slippage_bps=slippage_bps,
                          stake_lamports=stake_lamports,
                          network_fee_lamports=network_fee_lamports,
                          max_positions=max_positions)
        for t in thresholds
    ]

    # Frozen strict-pressure baseline, shifted one event later for execution.
    strict, strict_decisions, strict_states = load_inputs(decisions_path, states_path, 0.10)
    baseline_trades = [replay_one(
        d, strict_decisions, strict_states,
        entry_delay_events=1, exit_delay_events=0,
        entry_failed_attempts=0, exit_failed_attempts=0,
        slippage_bps=slippage_bps, stake_lamports=stake_lamports,
        network_fee_entry_lamports=network_fee_lamports,
        network_fee_exit_lamports=network_fee_lamports,
        max_hold_events=0, signal_position=1,
    ) for d in strict]
    baseline_accepted, baseline_blocked = apply_capacity(baseline_trades, max_positions)
    baseline = {
        "definition": "frozen strict pressure signal at position 1; fill at position 2",
        "signal_candidates": len(strict),
        "capacity_accepted": len(baseline_accepted),
        "capacity_blocked": len(baseline_blocked),
        "accepted_summary": _summarize(baseline_accepted),
        "blocked_summary": _summarize(baseline_blocked),
        "trades": baseline_accepted,
        "blocked_trades": baseline_blocked,
    }
    return {
        "schema_version": "predictive-pressure-entry-replay-v1",
        "data": {
            "decision_rows": sum(1 for _ in read_jsonl(decisions_path)),
            "chain_state_rows": sum(1 for _ in read_jsonl(states_path)),
            "position_zero_components_with_next_state": len(early),
        },
        "predictive_definition": (
            "At position 0, calculate cumulative external_net_sol divided by "
            "position-0 post-event virtual SOL reserves. If strictly above the "
            "threshold, signal immediately; simulate entry at position 1. "
            "No position-1 feature is used to decide the signal."
        ),
        "execution_model": {
            "entry_delay_events_after_signal": 1,
            "exit_delay_events_after_trigger": 0,
            "slippage_haircut_bps_each_side": slippage_bps,
            "network_fee_lamports_per_side": network_fee_lamports,
            "quote": "size-dependent constant-product reserve reconstruction",
            "limitations": [
                "event-count delay is not wall-clock or transaction inclusion latency",
                "slippage is a synthetic haircut, not measured historical slippage",
                "not historical SDK quotes or signed fills",
                "position-0 signal is only one observed event of evidence",
                "same-slot cross-mint ordering is approximate",
                "threshold sweep is exploratory and not untouched validation"
            ]
        },
        "frozen_baseline_one_event_entry_delay": baseline,
        "predictive_threshold_sweep": predictive,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--decisions", required=True, type=Path)
    p.add_argument("--states", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--thresholds", default="0.005,0.01,0.02,0.05,0.10")
    p.add_argument("--slippage-bps", type=int, default=100)
    p.add_argument("--stake-lamports", type=int, default=17_241_379)
    p.add_argument("--network-fee-lamports", type=int, default=65_000)
    p.add_argument("--max-positions", type=int, default=3)
    a = p.parse_args()
    result = run(a.decisions, a.states,
                 thresholds=tuple(float(x) for x in a.thresholds.split(",")),
                 slippage_bps=a.slippage_bps,
                 stake_lamports=a.stake_lamports,
                 network_fee_lamports=a.network_fee_lamports,
                 max_positions=a.max_positions)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "data": result["data"],
        "baseline": result["frozen_baseline_one_event_entry_delay"]["accepted_summary"],
        "predictive": [{
            "threshold": x["threshold_ratio_strictly_greater_than"],
            "candidates": x["signal_candidates"],
            "summary": x["accepted_summary"],
        } for x in result["predictive_threshold_sweep"]],
    }, indent=2))


if __name__ == "__main__":
    main()
