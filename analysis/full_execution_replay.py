#!/usr/bin/env python3
"""Full strict-pressure execution replay with event-delay and size-aware curve quotes.

Research only. Quotes are constant-product reconstructions from exact reserve
chain states, not historical official-SDK fills. Slippage is an explicit
additional adverse haircut on output, not a claim about measured slippage.
Cross-mint ordering within the same slot is unknowable from current archive;
portfolio admission uses deterministic slot/mint order and reports this limit.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

LAMPORTS = 1_000_000_000


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def haircut(amount, bps):
    if type(amount) is not int or amount < 0 or type(bps) is not int or not 0 <= bps < 10_000:
        return None
    return amount * (10_000 - bps) // 10_000


def buy_tokens(stake, sol_reserves, token_reserves, fee_bps, slippage_bps):
    """Fee-aware constant-product buy; returns actual token amount after haircut."""
    if any(type(v) is not int for v in (stake, sol_reserves, token_reserves, fee_bps, slippage_bps)):
        return None
    if min(stake, sol_reserves, token_reserves) <= 0 or not 0 <= fee_bps < 10_000:
        return None
    if not 0 <= slippage_bps < 10_000:
        return None
    net_input = stake * 10_000 // (10_000 + fee_bps)
    if net_input <= 0:
        return None
    gross_tokens = net_input * token_reserves // (sol_reserves + net_input)
    return haircut(gross_tokens, slippage_bps)


def sell_lamports(tokens, sol_reserves, token_reserves, fee_bps, slippage_bps):
    """Fee-aware constant-product sell; returns SOL lamports after haircut."""
    if any(type(v) is not int for v in (tokens, sol_reserves, token_reserves, fee_bps, slippage_bps)):
        return None
    if min(tokens, sol_reserves, token_reserves) <= 0 or not 0 <= fee_bps < 10_000:
        return None
    if not 0 <= slippage_bps < 10_000:
        return None
    gross = tokens * sol_reserves // (token_reserves + tokens)
    after_fee = gross * (10_000 - fee_bps) // 10_000
    return haircut(after_fee, slippage_bps)


def net_return_bps(proceeds, stake, network_entry, network_exit):
    if any(type(v) is not int for v in (proceeds, stake, network_entry, network_exit)):
        return None
    if stake <= 0 or min(proceeds, network_entry, network_exit) < 0:
        return None
    return (proceeds - stake - network_entry - network_exit) * 10_000 / stake


def _summarize(trades):
    resolved = [t for t in trades if t["status"] == "resolved"]
    unresolved = [t for t in trades if t["status"] != "resolved"]
    returns = [t["net_return_bps"] for t in resolved]
    wins = sum(x > 0 for x in returns)
    losses = sum(x <= 0 for x in returns)
    ordered = sorted(returns)
    tail_n = max(1, math.ceil(len(ordered) * .10)) if ordered else 0
    return {
        "candidates": len(trades), "resolved": len(resolved),
        "unresolved": len(unresolved), "wins": wins, "losses": losses,
        "win_loss_ratio": wins / losses if losses else (None if not wins else "infinite"),
        "win_rate_pct": 100 * wins / len(resolved) if resolved else None,
        "mean_net_pct": statistics.mean(returns) / 100 if returns else None,
        "median_net_pct": statistics.median(returns) / 100 if returns else None,
        "p10_net_pct": ordered[max(0, math.ceil(len(ordered) * .10) - 1)] / 100 if ordered else None,
        "worst_net_pct": ordered[0] / 100 if ordered else None,
        "cvar10_net_pct": statistics.mean(ordered[:tail_n]) / 100 if ordered else None,
        "plus_20_pct": sum(x >= 2000 for x in returns),
        "plus_30_pct": sum(x >= 3000 for x in returns),
        "plus_40_pct": sum(x >= 4000 for x in returns),
        "plus_50_pct": sum(x >= 5000 for x in returns),
        "unresolved_reasons": _counts(t.get("reason", "unknown") for t in unresolved),
    }


def _counts(values):
    result = {}
    for value in values:
        result[value] = result.get(value, 0) + 1
    return result


def load_inputs(decisions_path, states_path, threshold):
    states = defaultdict(dict)
    for row in read_jsonl(states_path):
        component = row.get("chain_component_id")
        position = as_int(row.get("chain_position"))
        if component and position is not None:
            if position in states[component]:
                raise ValueError(f"duplicate_state:{component}:{position}")
            states[component][position] = row

    decisions = defaultdict(dict)
    earliest = {}
    for row in read_jsonl(decisions_path):
        component = row.get("as_of_chain_component_id")
        position = as_int(row.get("as_of_chain_position"))
        mint = row.get("mint")
        if not component or position is None or not mint:
            continue
        if position in decisions[component]:
            raise ValueError(f"duplicate_decision:{component}:{position}")
        decisions[component][position] = row
        if position != 1:
            continue
        first = states.get(component, {}).get(0)
        if first is None or 1 not in states.get(component, {}):
            continue
        slot = as_int(first.get("slot"))
        key = (slot if slot is not None else 2**63 - 1, component)
        if mint not in earliest or key < earliest[mint][0]:
            earliest[mint] = (key, row)

    candidates = []
    for _, entry in earliest.values():
        features = entry.get("features") or {}
        net_flow = features.get("external_net_sol")
        reserves = entry.get("entry_state_post_reserves") or []
        if not isinstance(net_flow, (int, float)) or len(reserves) != 2:
            continue
        sol_reserve = as_int(reserves[0])
        if sol_reserve is None or sol_reserve <= 0:
            continue
        pressure = float(net_flow) / (sol_reserve / LAMPORTS)
        if pressure > threshold:
            candidates.append(entry)
    candidates.sort(key=lambda d: (
        as_int(d.get("as_of_slot")) if as_int(d.get("as_of_slot")) is not None else 2**63 - 1,
        d.get("mint", ""),
        d.get("as_of_chain_component_id", ""),
    ))
    return candidates, decisions, states


def replay_one(entry, decisions, states, *, entry_delay_events, exit_delay_events,
               entry_failed_attempts, exit_failed_attempts, slippage_bps,
               stake_lamports, network_fee_entry_lamports,
               network_fee_exit_lamports, max_hold_events, signal_position=1):
    component = entry["as_of_chain_component_id"]
    chain_states = states[component]
    chain_decisions = decisions[component]
    fill_position = signal_position + entry_delay_events + entry_failed_attempts
    fill_state = chain_states.get(fill_position)
    base = {
        "mint": entry["mint"], "component": component,
        "signal_slot": entry.get("as_of_slot"), "signal_position": signal_position,
        "entry_fill_position": fill_position,
        "entry_delay_events": entry_delay_events,
        "entry_failed_attempts": entry_failed_attempts,
        "exit_failed_attempts": exit_failed_attempts,
        "exit_delay_events": exit_delay_events,
        "slippage_haircut_bps_each_side": slippage_bps,
        "status": "unresolved",
    }
    if fill_state is None:
        return {**base, "reason": "entry_delay_exceeds_observed_chain"}
    entry_fee = as_int(fill_state.get("fee_bps"))
    sol_res = as_int(fill_state.get("post_virtual_sol_reserves"))
    token_res = as_int(fill_state.get("post_virtual_token_reserves"))
    if entry_fee is None:
        return {**base, "reason": "entry_fee_schedule_missing_at_fill"}
    tokens = buy_tokens(stake_lamports, sol_res, token_res, entry_fee, slippage_bps)
    if tokens is None or tokens <= 0:
        return {**base, "reason": "entry_quote_unavailable"}
    base.update({
        "entry_fill_slot": fill_state.get("slot"),
        "entry_fee_bps": entry_fee,
        "stake_lamports": stake_lamports,
        "tokens_received_raw": tokens,
        "entry_reserve_sol_lamports": sol_res,
        "entry_reserve_token_units": token_res,
        "network_fee_entry_lamports_per_attempt": network_fee_entry_lamports,
        "network_fee_entry_total_lamports": network_fee_entry_lamports * (1 + entry_failed_attempts),
    })

    exit_trigger_position = None
    exit_fill_position = None
    for pos in sorted(p for p in chain_decisions if p > fill_position):
        if max_hold_events and pos - fill_position > max_hold_events:
            break
        features = chain_decisions[pos].get("features") or {}
        count = as_int(features.get("recent_5_event_external_count"))
        net = features.get("recent_5_event_external_net_sol")
        sells = as_int(features.get("recent_5_event_external_sell_count"))
        if count == 5 and isinstance(net, (int, float)) and net <= 0 and sells is not None and sells >= 2:
            exit_trigger_position = pos
            exit_fill_position = pos + exit_delay_events + exit_failed_attempts
            break
    if exit_trigger_position is None:
        return {**base, "reason": "exit_signal_not_observed_before_capture_or_horizon"}
    exit_state = chain_states.get(exit_fill_position)
    if exit_state is None:
        return {**base, "reason": "exit_delay_exceeds_observed_chain",
                "exit_trigger_position": exit_trigger_position}
    exit_fee = as_int(exit_state.get("fee_bps"))
    exit_sol = as_int(exit_state.get("post_virtual_sol_reserves"))
    exit_token = as_int(exit_state.get("post_virtual_token_reserves"))
    if exit_fee is None:
        return {**base, "reason": "exit_fee_schedule_missing_at_fill",
                "exit_trigger_position": exit_trigger_position}
    proceeds = sell_lamports(tokens, exit_sol, exit_token, exit_fee, slippage_bps)
    if proceeds is None:
        return {**base, "reason": "exit_quote_unavailable",
                "exit_trigger_position": exit_trigger_position}
    net_entry_fees = network_fee_entry_lamports * (1 + entry_failed_attempts)
    net_exit_fees = network_fee_exit_lamports * (1 + exit_failed_attempts)
    net_bps = net_return_bps(proceeds, stake_lamports, net_entry_fees, net_exit_fees)
    if net_bps is None:
        return {**base, "reason": "net_return_unavailable"}
    return {
        **base, "status": "resolved", "reason": "flow_exhaustion_exit_filled_at_delayed_state",
        "exit_trigger_position": exit_trigger_position,
        "exit_fill_position": exit_fill_position,
        "exit_fill_slot": exit_state.get("slot"),
        "exit_fee_bps": exit_fee,
        "exit_reserve_sol_lamports": exit_sol,
        "exit_reserve_token_units": exit_token,
        "sol_proceeds_lamports": proceeds,
        "network_fee_entry_lamports_per_attempt": network_fee_entry_lamports,
        "network_fee_exit_lamports_per_attempt": network_fee_exit_lamports,
        "network_fee_entry_total_lamports": net_entry_fees,
        "network_fee_exit_total_lamports": net_exit_fees,
        "net_return_bps": net_bps,
        "net_return_pct": net_bps / 100,
        "hold_events_after_fill": exit_fill_position - fill_position,
        "trigger_to_fill_events": exit_delay_events,
    }


def apply_capacity(trades, max_positions):
    """Chronological slot-level capacity; same-slot order is explicitly ambiguous."""
    accepted = []
    blocked = []
    for trade in trades:
        if trade.get("status") != "resolved":
            # Unresolved open positions still consume capacity through archive end.
            pass
        entry_slot = as_int(trade.get("entry_fill_slot"))
        if entry_slot is None:
            blocked.append({**trade, "capacity_reason": "entry_slot_missing"})
            continue
        active = [t for t in accepted
                  if t.get("status") == "resolved"
                  and (as_int(t.get("exit_fill_slot")) or 2**63 - 1) >= entry_slot]
        active += [t for t in accepted if t.get("status") != "resolved"]
        if len(active) >= max_positions:
            blocked.append({**trade, "capacity_reason": "max_concurrent_positions"})
        else:
            accepted.append(trade)
    return accepted, blocked


def run(decisions_path, states_path, *, threshold=0.10, stake_lamports=17_241_379,
        entry_delay_events=(0, 1, 2), exit_delay_events=(0, 1, 2),
        entry_failed_attempts_grid=(0, 1), exit_failed_attempts_grid=(0, 1),
        slippage_bps_grid=(0, 50, 100, 200), network_fee_entry_lamports=65_000,
        network_fee_exit_lamports=65_000, max_positions=3, max_hold_events=0):
    candidates, decisions, states = load_inputs(decisions_path, states_path, threshold)
    scenarios = []
    for entry_delay in entry_delay_events:
        for exit_delay in exit_delay_events:
            for entry_failures in entry_failed_attempts_grid:
                for exit_failures in exit_failed_attempts_grid:
                    for slippage in slippage_bps_grid:
                        trades = [replay_one(
                            entry, decisions, states,
                            entry_delay_events=entry_delay, exit_delay_events=exit_delay,
                            entry_failed_attempts=entry_failures, exit_failed_attempts=exit_failures,
                            slippage_bps=slippage, stake_lamports=stake_lamports,
                    network_fee_entry_lamports=network_fee_entry_lamports,
                    network_fee_exit_lamports=network_fee_exit_lamports,
                            max_hold_events=max_hold_events,
                        ) for entry in candidates]
                        accepted, blocked = apply_capacity(trades, max_positions)
                        scenarios.append({
                    "scenario": {
                        "entry_delay_events": entry_delay,
                        "exit_delay_events": exit_delay,
                        "entry_failed_attempts": entry_failures,
                        "exit_failed_attempts": exit_failures,
                        "slippage_haircut_bps_each_side": slippage,
                        "stake_lamports": stake_lamports,
                        "network_fee_entry_lamports": network_fee_entry_lamports,
                        "network_fee_exit_lamports": network_fee_exit_lamports,
                        "max_positions": max_positions,
                        "max_hold_events": max_hold_events or None,
                    },
                    "signal_candidates": len(candidates),
                    "capacity_accepted": len(accepted),
                    "capacity_blocked": len(blocked),
                    "accepted_summary": _summarize(accepted),
                    "blocked_summary": _summarize(blocked),
                    "trades": accepted,
                        "blocked_trades": blocked,
                    })
    return {
        "schema_version": "pumpfun-full-execution-replay-v1",
        "strategy": {
            "entry": "earliest eligible component per mint; position 1; external_net_sol / post-event virtual SOL reserves strictly > threshold",
            "exit": "first later complete five-external-event window with net SOL <= 0 and at least two external sells",
            "one_entry_per_mint": True,
        },
        "input": {"decision_rows": sum(1 for _ in read_jsonl(decisions_path)),
                  "chain_state_rows": sum(1 for _ in read_jsonl(states_path)),
                  "signal_candidates": len(candidates)},
        "execution_model": {
            "curve_quote": "size-dependent constant-product quote from reserve state at assumed fill position",
            "protocol_creator_fees": "fee_bps on each fill state; buy and sell formulas follow existing paired-dataset reserve model",
            "slippage": "explicit adverse output haircut on both sides; sensitivity scenarios, not measured historical slippage",
            "latency": "event-count delay after signal/exit trigger; not wall-clock or transaction-inclusion latency",
            "network_fees": "explicit entry and exit lamports",
            "failed_transactions": "deterministic failure-injection scenarios: each configured failed attempt delays the fill by one observed chain event and incurs another network-fee charge; retry timing is an explicit proxy, not measured bot telemetry.",
            "priority_fees": "not separately observed; configured network fee input is a scenario assumption",
            "historical_official_sdk_quote": False,
            "actual_signed_fill": False,
            "same_slot_cross_mint_order": "unknown; deterministic mint order used for capacity and must be treated as approximate",
        },
        "scenarios": scenarios,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True, type=Path)
    parser.add_argument("--states", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--threshold", type=float, default=.10)
    parser.add_argument("--stake-lamports", type=int, default=17_241_379)
    parser.add_argument("--entry-delays", default="0,1,2")
    parser.add_argument("--exit-delays", default="0,1,2")
    parser.add_argument("--entry-failed-attempts", default="0,1")
    parser.add_argument("--exit-failed-attempts", default="0,1")
    parser.add_argument("--slippage-bps", default="0,50,100,200")
    parser.add_argument("--network-fee-entry-lamports", type=int, default=65_000)
    parser.add_argument("--network-fee-exit-lamports", type=int, default=65_000)
    parser.add_argument("--max-positions", type=int, default=3)
    parser.add_argument("--max-hold-events", type=int, default=0)
    args = parser.parse_args()
    result = run(
        args.decisions, args.states, threshold=args.threshold,
        stake_lamports=args.stake_lamports,
        entry_delay_events=tuple(int(x) for x in args.entry_delays.split(",")),
        exit_delay_events=tuple(int(x) for x in args.exit_delays.split(",")),
        entry_failed_attempts_grid=tuple(int(x) for x in args.entry_failed_attempts.split(",")),
        exit_failed_attempts_grid=tuple(int(x) for x in args.exit_failed_attempts.split(",")),
        slippage_bps_grid=tuple(int(x) for x in args.slippage_bps.split(",")),
        network_fee_entry_lamports=args.network_fee_entry_lamports,
        network_fee_exit_lamports=args.network_fee_exit_lamports,
        max_positions=args.max_positions, max_hold_events=args.max_hold_events,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "input": result["input"],
        "scenarios": [{
            "scenario": x["scenario"],
            "accepted_summary": x["accepted_summary"],
            "capacity_blocked": x["capacity_blocked"],
        } for x in result["scenarios"]],
    }, indent=2))


if __name__ == "__main__":
    main()
