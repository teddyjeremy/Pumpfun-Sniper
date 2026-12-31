#!/usr/bin/env python3
"""Dynamic holding-time and exit-policy replay on reconstructed reserve chains.

Research-only. Reserve quotes are constant-product reconstructions, not historical
signed fills. Event delays and slippage are explicit stress assumptions.
"""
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
    values = (stake, sol_reserves, token_reserves, fee_bps, slippage_bps)
    if any(type(value) is not int for value in values):
        return None
    if min(stake, sol_reserves, token_reserves) <= 0 or not 0 <= fee_bps < 10_000:
        return None
    net_input = stake * 10_000 // (10_000 + fee_bps)
    if net_input <= 0:
        return None
    gross_tokens = net_input * token_reserves // (sol_reserves + net_input)
    return haircut(gross_tokens, slippage_bps)


def sell_tokens(tokens, sol_reserves, token_reserves, fee_bps, slippage_bps):
    values = (tokens, sol_reserves, token_reserves, fee_bps, slippage_bps)
    if any(type(value) is not int for value in values):
        return None
    if min(tokens, sol_reserves, token_reserves) <= 0 or not 0 <= fee_bps < 10_000:
        return None
    gross = tokens * sol_reserves // (token_reserves + tokens)
    after_fee = gross * (10_000 - fee_bps) // 10_000
    return haircut(after_fee, slippage_bps)


def summarize(trades):
    returns = [trade["net_return_pct"] for trade in trades if trade["status"] == "resolved"]
    ordered = sorted(returns)
    wins = sum(value > 0 for value in returns)
    losses = len(returns) - wins
    tail_count = max(1, math.ceil(len(ordered) * 0.10)) if ordered else 0
    return {
        "candidates": len(trades),
        "resolved": len(returns),
        "unresolved": len(trades) - len(returns),
        "wins": wins,
        "losses": losses,
        "win_loss_ratio": wins / losses if losses else None,
        "win_rate_pct": 100 * wins / len(returns) if returns else None,
        "mean_net_pct": statistics.mean(returns) if returns else None,
        "median_net_pct": statistics.median(returns) if returns else None,
        "p10_net_pct": ordered[max(0, math.ceil(len(ordered) * 0.10) - 1)] if ordered else None,
        "worst_net_pct": ordered[0] if ordered else None,
        "cvar10_net_pct": statistics.mean(ordered[:tail_count]) if ordered else None,
    }


def load_inputs(decisions_path, states_path, threshold):
    states = defaultdict(dict)
    for row in read_jsonl(states_path):
        component = row.get("chain_component_id")
        position = as_int(row.get("chain_position"))
        if component and position is not None:
            if position in states[component]:
                raise ValueError(f"duplicate_chain_state:{component}:{position}")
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
            raise ValueError(f"duplicate_chain_decision:{component}:{position}")
        decisions[component][position] = row
        if position == 1 and 0 in states[component] and 1 in states[component]:
            first_slot = as_int(states[component][0].get("slot"))
            key = (first_slot if first_slot is not None else 2**63 - 1, component)
            if mint not in earliest or key < earliest[mint][0]:
                earliest[mint] = (key, row)

    candidates = []
    for _, decision in earliest.values():
        features = decision.get("features") or {}
        reserves = decision.get("entry_state_post_reserves") or []
        try:
            pressure = float(features["external_net_sol"]) / (int(reserves[0]) / LAMPORTS)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
        if pressure > threshold:
            candidates.append(decision)
    candidates.sort(key=lambda row: (
        as_int(row.get("as_of_slot")) if as_int(row.get("as_of_slot")) is not None else 2**63 - 1,
        row.get("mint", ""),
    ))
    return candidates, decisions, states


def replay_one(entry, decisions, states, *, entry_delay_events, exit_delay_events,
               slippage_bps, stake_lamports, network_fee_lamports,
               hard_stop_pct=12.0, trail_activation_pct=12.0,
               trail_giveback_fraction=0.35, stagnation_events=10,
               stagnation_progress_pct=5.0, stagnation_current_pct=5.0,
               flow_confirmation_windows=2, max_hold_events=0):
    component = entry["as_of_chain_component_id"]
    chain_decisions = decisions[component]
    chain_states = states[component]
    entry_position = 1 + entry_delay_events
    entry_state = chain_states.get(entry_position)
    base = {
        "mint": entry["mint"], "component": component,
        "entry_fill_position": entry_position, "status": "unresolved",
        "entry_delay_events": entry_delay_events,
        "exit_delay_events": exit_delay_events,
        "slippage_haircut_bps_each_side": slippage_bps,
    }
    if entry_state is None:
        return {**base, "reason": "entry_fill_missing"}

    entry_fee = as_int(entry_state.get("fee_bps"))
    entry_sol = as_int(entry_state.get("post_virtual_sol_reserves"))
    entry_tokens = as_int(entry_state.get("post_virtual_token_reserves"))
    if entry_fee is None:
        return {**base, "reason": "entry_fee_missing"}
    tokens = buy_tokens(stake_lamports, entry_sol, entry_tokens, entry_fee, slippage_bps)
    if tokens is None or tokens <= 0:
        return {**base, "reason": "entry_quote_missing"}

    peak_net_pct = -1e9
    peak_position = entry_position
    flow_bad_streak = 0
    trigger_position = None
    trigger_reason = None
    for position in sorted(p for p in chain_decisions if p > entry_position):
        if max_hold_events and position - entry_position >= max_hold_events:
            trigger_position = position
            trigger_reason = "maximum_hold_time_exit"
            break
        state = chain_states.get(position)
        if state is None:
            continue
        exit_fee = as_int(state.get("fee_bps"))
        exit_sol = as_int(state.get("post_virtual_sol_reserves"))
        exit_tokens = as_int(state.get("post_virtual_token_reserves"))
        if exit_fee is None:
            continue
        mark_proceeds = sell_tokens(tokens, exit_sol, exit_tokens, exit_fee, slippage_bps)
        if mark_proceeds is None:
            continue
        current_net_pct = (
            mark_proceeds - stake_lamports - 2 * network_fee_lamports
        ) / stake_lamports * 100
        if current_net_pct > peak_net_pct:
            peak_net_pct = current_net_pct
            peak_position = position

        features = chain_decisions[position].get("features") or {}
        recent_net = features.get("recent_5_event_external_net_sol")
        recent_sells = as_int(features.get("recent_5_event_external_sell_count"))
        recent_count = as_int(features.get("recent_5_event_external_count"))
        flow_bad = (
            recent_count == 5 and isinstance(recent_net, (int, float))
            and recent_net <= 0 and recent_sells is not None and recent_sells >= 2
        )
        flow_bad_streak = flow_bad_streak + 1 if flow_bad else 0

        boundary = -abs(hard_stop_pct)
        if peak_net_pct >= trail_activation_pct:
            boundary = max(
                boundary,
                peak_net_pct * (1 - trail_giveback_fraction),
            )
            if flow_bad:
                boundary = max(boundary, peak_net_pct * 0.75)

        if current_net_pct <= boundary:
            trigger_position = position
            trigger_reason = "adaptive_protective_or_trailing_stop"
            break

        # Time exit is conditional: weak progress exits; a trade that proves momentum
        # is allowed to continue and is governed by its trailing/flow logic.
        if (
            stagnation_events > 0
            and position - entry_position >= stagnation_events
            and peak_net_pct < stagnation_progress_pct
            and current_net_pct <= stagnation_current_pct
        ):
            trigger_position = position
            trigger_reason = "progress_aware_stagnation_exit"
            break

        # Before trailing activation, require consecutive weak-flow windows.
        # Once activated, flow deterioration tightens the trailing boundary above.
        if flow_bad_streak >= flow_confirmation_windows and peak_net_pct < trail_activation_pct:
            trigger_position = position
            trigger_reason = "confirmed_flow_exhaustion_before_trailing_activation"
            break

    if trigger_position is None:
        return {
            **base, "reason": "no_dynamic_exit_before_archive_end",
            "peak_net_pct": peak_net_pct, "peak_position": peak_position,
            "observed_hold_events": max(0, max(chain_decisions) - entry_position),
        }

    fill_position = trigger_position + exit_delay_events
    exit_state = chain_states.get(fill_position)
    if exit_state is None:
        return {
            **base, "reason": "exit_delay_exceeds_observed_chain",
            "exit_trigger_position": trigger_position,
            "exit_reason": trigger_reason, "peak_net_pct": peak_net_pct,
            "peak_position": peak_position,
        }
    exit_fee = as_int(exit_state.get("fee_bps"))
    exit_sol = as_int(exit_state.get("post_virtual_sol_reserves"))
    exit_tokens = as_int(exit_state.get("post_virtual_token_reserves"))
    if exit_fee is None:
        return {**base, "reason": "exit_fee_missing", "exit_trigger_position": trigger_position}
    proceeds = sell_tokens(tokens, exit_sol, exit_tokens, exit_fee, slippage_bps)
    if proceeds is None:
        return {**base, "reason": "exit_quote_missing", "exit_trigger_position": trigger_position}

    net_return_pct = (
        proceeds - stake_lamports - 2 * network_fee_lamports
    ) / stake_lamports * 100
    return {
        **base, "status": "resolved", "reason": trigger_reason,
        "exit_trigger_position": trigger_position,
        "exit_fill_position": fill_position,
        "exit_fill_slot": as_int(exit_state.get("slot")),
        "entry_fill_slot": as_int(entry_state.get("slot")),
        "entry_fee_bps": entry_fee, "exit_fee_bps": exit_fee,
        "stake_lamports": stake_lamports, "tokens_received_raw": tokens,
        "sol_proceeds_lamports": proceeds,
        "network_fee_entry_total_lamports": network_fee_lamports,
        "network_fee_exit_total_lamports": network_fee_lamports,
        "net_return_pct": net_return_pct, "net_return_bps": net_return_pct * 100,
        "hold_events_after_fill": fill_position - entry_position,
        "trigger_to_fill_events": exit_delay_events,
        "peak_net_pct": peak_net_pct, "peak_position": peak_position,
        "giveback_from_peak_pct_points": peak_net_pct - net_return_pct,
    }


def capacity_filter(trades, max_positions):
    accepted, blocked = [], []
    for trade in trades:
        entry_slot = trade.get("entry_fill_slot")
        if entry_slot is None:
            blocked.append({**trade, "capacity_reason": "entry_slot_missing"})
            continue
        active = [
            item for item in accepted
            if item.get("status") != "resolved"
            or item.get("exit_fill_slot", 2**63 - 1) >= entry_slot
        ]
        if len(active) >= max_positions:
            blocked.append({**trade, "capacity_reason": "max_concurrent_positions"})
        else:
            accepted.append(trade)
    return accepted, blocked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True, type=Path)
    parser.add_argument("--states", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--threshold", type=float, default=0.02)
    parser.add_argument("--stake-lamports", type=int, default=15_000_000)
    parser.add_argument("--network-fee-lamports", type=int, default=65_000)
    parser.add_argument("--entry-delay-events", type=int, default=1)
    parser.add_argument("--exit-delay-events", type=int, default=1)
    parser.add_argument("--slippage-bps", type=int, default=100)
    args = parser.parse_args()

    candidates, decisions, states = load_inputs(args.decisions, args.states, args.threshold)
    configs = [
        {"name": "baseline_flow_only", "hard_stop_pct": 1000,
         "trail_activation_pct": 1000, "trail_giveback_fraction": 0.40,
         "stagnation_events": 0, "stagnation_progress_pct": 0,
         "stagnation_current_pct": 0, "flow_confirmation_windows": 1,
         "max_hold_events": 0},
        {"name": "dynamic_time8_flow2_no_stop_no_trail", "hard_stop_pct": 1000,
         "trail_activation_pct": 1000, "trail_giveback_fraction": 0.35,
         "stagnation_events": 8, "stagnation_progress_pct": 5,
         "stagnation_current_pct": 5, "flow_confirmation_windows": 2,
         "max_hold_events": 0},
        {"name": "dynamic_time10_flow2_no_stop_no_trail", "hard_stop_pct": 1000,
         "trail_activation_pct": 1000, "trail_giveback_fraction": 0.35,
         "stagnation_events": 10, "stagnation_progress_pct": 5,
         "stagnation_current_pct": 5, "flow_confirmation_windows": 2,
         "max_hold_events": 0},
        {"name": "dynamic_time12_flow2_no_stop_no_trail", "hard_stop_pct": 1000,
         "trail_activation_pct": 1000, "trail_giveback_fraction": 0.35,
         "stagnation_events": 12, "stagnation_progress_pct": 5,
         "stagnation_current_pct": 5, "flow_confirmation_windows": 2,
         "max_hold_events": 0},
        {"name": "dynamic_time15_flow2_no_stop_no_trail", "hard_stop_pct": 1000,
         "trail_activation_pct": 1000, "trail_giveback_fraction": 0.35,
         "stagnation_events": 15, "stagnation_progress_pct": 5,
         "stagnation_current_pct": 5, "flow_confirmation_windows": 2,
         "max_hold_events": 0},
        {"name": "dynamic_time20_flow2_no_stop_no_trail", "hard_stop_pct": 1000,
         "trail_activation_pct": 1000, "trail_giveback_fraction": 0.35,
         "stagnation_events": 20, "stagnation_progress_pct": 5,
         "stagnation_current_pct": 5, "flow_confirmation_windows": 2,
         "max_hold_events": 0},
        {"name": "dynamic_time10_flow2_hardstop12_no_trail", "hard_stop_pct": 12,
         "trail_activation_pct": 1000, "trail_giveback_fraction": 0.35,
         "stagnation_events": 10, "stagnation_progress_pct": 5,
         "stagnation_current_pct": 5, "flow_confirmation_windows": 2,
         "max_hold_events": 0},
        {"name": "dynamic_time10_flow2_trail12", "hard_stop_pct": 12,
         "trail_activation_pct": 12, "trail_giveback_fraction": 0.35,
         "stagnation_events": 10, "stagnation_progress_pct": 5,
         "stagnation_current_pct": 5, "flow_confirmation_windows": 2,
         "max_hold_events": 0},
    ]
    results = []
    for config in configs:
        trades = [
            replay_one(
                candidate, decisions, states,
                entry_delay_events=args.entry_delay_events,
                exit_delay_events=args.exit_delay_events,
                slippage_bps=args.slippage_bps,
                stake_lamports=args.stake_lamports,
                network_fee_lamports=args.network_fee_lamports,
                **{key: value for key, value in config.items() if key != "name"},
            )
            for candidate in candidates
        ]
        accepted, blocked = capacity_filter(trades, 3)
        results.append({
            "config": config, "signal_candidates": len(candidates),
            "capacity_accepted": len(accepted), "capacity_blocked": len(blocked),
            "summary": summarize(accepted), "trades": accepted,
            "blocked_trades": blocked,
        })
    output = {
        "schema_version": "dynamic-hold-exit-replay-v1",
        "research_only": True, "entry_threshold": args.threshold,
        "execution": {
            "entry_delay_events": args.entry_delay_events,
            "exit_delay_events": args.exit_delay_events,
            "slippage_bps_each_side": args.slippage_bps,
            "network_fee_lamports_each_side": args.network_fee_lamports,
            "stake_lamports": args.stake_lamports,
            "quote_model": "constant_product_reserve_reconstruction",
            "historical_signed_fills": False,
            "same_slot_cross_mint_order": "unknown",
        },
        "candidate_count": len(candidates), "results": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "candidate_count": len(candidates),
        "results": [{"config": row["config"], "summary": row["summary"],
                     "capacity_accepted": row["capacity_accepted"],
                     "capacity_blocked": row["capacity_blocked"]}
                    for row in results],
    }, indent=2))


if __name__ == "__main__":
    main()
