#!/usr/bin/env python3
"""Per-coin adaptive holding and protective exit replay (research only)."""
from collections import defaultdict
import argparse
import json
import math
import statistics
from pathlib import Path

LAMPORTS = 1_000_000_000


def as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def haircut(amount, bps):
    return amount * (10_000 - bps) // 10_000


def buy_tokens(stake, sol, token, fee, bps):
    net = stake * 10_000 // (10_000 + fee)
    return haircut(net * token // (sol + net), bps)


def sell_tokens(tokens, sol, token, fee, bps):
    gross = tokens * sol // (token + tokens)
    return haircut(gross * (10_000 - fee) // 10_000, bps)


def load_inputs(decisions_path, states_path, threshold, *, max_entry_pressure=None, min_entry_fee_bps=None):
    states = defaultdict(dict)
    for row in read_jsonl(states_path):
        states[row["chain_component_id"]][as_int(row["chain_position"])] = row
    decisions = defaultdict(dict)
    earliest = {}
    for row in read_jsonl(decisions_path):
        component = row.get("as_of_chain_component_id")
        position = as_int(row.get("as_of_chain_position"))
        mint = row.get("mint")
        if not component or position is None or not mint:
            continue
        decisions[component][position] = row
        if position == 1 and 0 in states[component] and 1 in states[component]:
            slot = as_int(states[component][0].get("slot"))
            key = (slot if slot is not None else 2**63 - 1, component)
            if mint not in earliest or key < earliest[mint][0]:
                earliest[mint] = (key, row)
    candidates = []
    for _, row in earliest.values():
        features = row.get("features") or {}
        reserves = row.get("entry_state_post_reserves") or []
        try:
            pressure = float(features["external_net_sol"]) / (int(reserves[0]) / LAMPORTS)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
        if pressure <= threshold:
            continue
        if max_entry_pressure is not None and pressure > max_entry_pressure:
            continue
        fee_bps = as_int(row.get("entry_fee_bps"))
        if min_entry_fee_bps is not None and (
            fee_bps is None or fee_bps < min_entry_fee_bps
        ):
            continue
        candidates.append(row)
    candidates.sort(key=lambda row: (
        as_int(row.get("as_of_slot")) or 2**63 - 1, row.get("mint", "")
    ))
    return candidates, decisions, states


def summarize(trades):
    returns = [trade["net_return_pct"] for trade in trades if trade.get("status") == "resolved"]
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


def spot(state):
    sol = as_int(state.get("post_virtual_sol_reserves"))
    token = as_int(state.get("post_virtual_token_reserves"))
    return sol / token if sol and token else None


def adaptive_class(position, current_net_pct, decisions, states):
    """Classify continuation from data available at this exact chain position."""
    decision = decisions.get(position) or {}
    features = decision.get("features") or {}
    state = states.get(position) or {}
    reserve = as_int(state.get("post_virtual_sol_reserves"))
    flow = features.get("recent_5_event_external_net_sol")
    buys = as_int(features.get("recent_5_event_external_buy_count")) or 0
    sells = as_int(features.get("recent_5_event_external_sell_count")) or 0
    count = as_int(features.get("recent_5_event_external_count")) or 0
    flow_ratio = (
        float(flow) / (reserve / LAMPORTS)
        if isinstance(flow, (int, float)) and reserve and reserve > 0 else None
    )
    current_spot = spot(state)
    prior3 = spot(states.get(position - 3, {})) if position - 3 in states else None
    prior5 = spot(states.get(position - 5, {})) if position - 5 in states else None
    momentum3 = current_spot / prior3 - 1 if current_spot and prior3 else None
    momentum5 = current_spot / prior5 - 1 if current_spot and prior5 else None
    good_flow = count == 5 and flow_ratio is not None and flow_ratio >= 0.01 and buys > sells
    strong = good_flow and momentum3 is not None and momentum3 >= 0.015
    moderate = (
        flow_ratio is not None and flow_ratio > 0
        and momentum3 is not None and momentum3 > -0.01
    ) or (
        current_net_pct >= 8 and momentum5 is not None and momentum5 > -0.03
    )
    if strong:
        tier, allowance, giveback = "strong", 24, 0.35
    elif moderate:
        tier, allowance, giveback = "moderate", 12, 0.25
    else:
        tier, allowance, giveback = "weak", 6, 0.15
    flow_bad = count == 5 and isinstance(flow, (int, float)) and flow <= 0 and sells >= 2
    return {
        "tier": tier, "allowance": allowance, "giveback": giveback,
        "flow_bad": flow_bad, "flow_ratio": flow_ratio,
        "momentum_3": momentum3, "momentum_5": momentum5,
        "buyers": buys, "sellers": sells,
    }


def replay_adaptive(entry, decisions, states, *, entry_delay_events=1,
                    exit_delay_events=1, slippage_bps=100,
                    entry_slippage_bps=None, decision_slippage_bps=None,
                    exit_slippage_bps=None,
                    stake_lamports=15_000_000, network_fee_lamports=65_000,
                    hard_stop_pct=8.0, trail_activation_pct=10.0,
                    max_total_hold_events=40):
    entry_slippage_bps = slippage_bps if entry_slippage_bps is None else entry_slippage_bps
    decision_slippage_bps = slippage_bps if decision_slippage_bps is None else decision_slippage_bps
    exit_slippage_bps = slippage_bps if exit_slippage_bps is None else exit_slippage_bps
    component = entry["as_of_chain_component_id"]
    chain_decisions = decisions[component]
    chain_states = states[component]
    entry_position = 1 + entry_delay_events
    entry_state = chain_states.get(entry_position)
    base = {
        "mint": entry["mint"], "component": component,
        "entry_fill_position": entry_position, "status": "unresolved",
    }
    if entry_state is None:
        return {**base, "reason": "entry_fill_missing"}
    entry_fee = as_int(entry_state.get("fee_bps"))
    entry_sol = as_int(entry_state.get("post_virtual_sol_reserves"))
    entry_token = as_int(entry_state.get("post_virtual_token_reserves"))
    if entry_fee is None:
        return {**base, "reason": "entry_fee_missing"}
    tokens = buy_tokens(stake_lamports, entry_sol, entry_token, entry_fee, entry_slippage_bps)
    if not tokens:
        return {**base, "reason": "entry_quote_missing"}
    base["entry_fill_slot"] = as_int(entry_state.get("slot"))

    peak_net_pct = -1e9
    peak_position = entry_position
    bad_flow_streak = 0
    trigger_position = None
    trigger_reason = None
    tier_counts = {"weak": 0, "moderate": 0, "strong": 0}
    last_tier = None
    last_metrics = {}
    tier_history = []
    trigger_mark_net_pct = None
    trigger_boundary_pct = None

    for position in sorted(pos for pos in chain_decisions if pos > entry_position):
        age = position - entry_position
        state = chain_states.get(position)
        if state is None:
            continue
        fee = as_int(state.get("fee_bps"))
        sol = as_int(state.get("post_virtual_sol_reserves"))
        token = as_int(state.get("post_virtual_token_reserves"))
        if fee is None:
            continue
        mark_proceeds = sell_tokens(tokens, sol, token, fee, decision_slippage_bps)
        if mark_proceeds is None:
            continue
        current_net_pct = (
            mark_proceeds - stake_lamports - 2 * network_fee_lamports
        ) / stake_lamports * 100
        if current_net_pct > peak_net_pct:
            peak_net_pct, peak_position = current_net_pct, position

        metrics = adaptive_class(position, current_net_pct, chain_decisions, chain_states)
        last_metrics = metrics
        tier = metrics["tier"]
        tier_counts[tier] += 1
        last_tier = tier
        tier_history.append({"position": position, "tier": tier})
        bad_flow_streak = bad_flow_streak + 1 if metrics["flow_bad"] else 0

        protective_boundary = -abs(hard_stop_pct)
        if peak_net_pct >= trail_activation_pct:
            protective_boundary = max(
                protective_boundary, peak_net_pct * (1 - metrics["giveback"])
            )
            if metrics["flow_bad"] and tier == "weak":
                protective_boundary = max(protective_boundary, peak_net_pct * 0.70)

        if current_net_pct <= protective_boundary:
            trigger_position, trigger_reason = position, "adaptive_protective_or_trailing_exit"
            trigger_mark_net_pct, trigger_boundary_pct = current_net_pct, protective_boundary
            break
        if (
            age >= metrics["allowance"] and tier == "weak"
            and peak_net_pct < 8 and current_net_pct <= 5
        ):
            trigger_position, trigger_reason = position, "coin_specific_weakness_time_exit"
            trigger_mark_net_pct, trigger_boundary_pct = current_net_pct, protective_boundary
            break
        if (
            bad_flow_streak >= 2 and tier == "weak"
            and peak_net_pct < trail_activation_pct
        ):
            trigger_position, trigger_reason = position, "confirmed_flow_exhaustion_weak_coin"
            trigger_mark_net_pct, trigger_boundary_pct = current_net_pct, protective_boundary
            break
        if age >= max_total_hold_events:
            trigger_position, trigger_reason = position, "absolute_safety_horizon"
            trigger_mark_net_pct, trigger_boundary_pct = current_net_pct, protective_boundary
            break

    if trigger_position is None:
        return {
            **base, "reason": "no_exit_before_archive_end",
            "peak_net_pct": peak_net_pct, "peak_position": peak_position,
            "last_tier": last_tier, "tier_counts": tier_counts,
        }
    fill_position = trigger_position + exit_delay_events
    exit_state = chain_states.get(fill_position)
    if exit_state is None:
        return {
            **base, "reason": "exit_delay_exceeds_observed_chain",
            "exit_trigger_position": trigger_position,
            "exit_reason": trigger_reason, "peak_net_pct": peak_net_pct,
        }
    exit_fee = as_int(exit_state.get("fee_bps"))
    exit_sol = as_int(exit_state.get("post_virtual_sol_reserves"))
    exit_token = as_int(exit_state.get("post_virtual_token_reserves"))
    if exit_fee is None:
        return {**base, "reason": "exit_fee_missing", "exit_trigger_position": trigger_position}
    proceeds = sell_tokens(tokens, exit_sol, exit_token, exit_fee, exit_slippage_bps)
    if proceeds is None:
        return {**base, "reason": "exit_quote_missing", "exit_trigger_position": trigger_position}
    net_return_pct = (
        proceeds - stake_lamports - 2 * network_fee_lamports
    ) / stake_lamports * 100
    return {
        **base, "status": "resolved", "reason": trigger_reason,
        "exit_trigger_position": trigger_position, "exit_fill_position": fill_position,
        "entry_fill_slot": as_int(entry_state.get("slot")),
        "exit_fill_slot": as_int(exit_state.get("slot")),
        "stake_lamports": stake_lamports, "tokens_received_raw": tokens,
        "sol_proceeds_lamports": proceeds, "net_return_pct": net_return_pct,
        "net_return_bps": net_return_pct * 100, "peak_net_pct": peak_net_pct,
        "peak_position": peak_position,
        "giveback_from_peak_pct_points": peak_net_pct - net_return_pct,
        "hold_events_after_fill": fill_position - entry_position,
        "exit_tier": last_tier, "tier_counts": tier_counts,
        "exit_features": last_metrics, "tier_history": tier_history,
        "trigger_mark_net_pct": trigger_mark_net_pct,
        "trigger_protective_boundary_pct": trigger_boundary_pct,
        "gap_loss_from_trigger_pct_points": trigger_mark_net_pct - net_return_pct if trigger_mark_net_pct is not None else None,
        "entry_slippage_bps": entry_slippage_bps,
        "decision_slippage_bps": decision_slippage_bps,
        "exit_slippage_bps": exit_slippage_bps,
        "entry_fee_bps": entry_fee,
        "exit_fee_bps": exit_fee,
        "network_fee_entry_total_lamports": network_fee_lamports,
        "network_fee_exit_total_lamports": network_fee_lamports,
    }


def replay_baseline(entry, decisions, states, *, entry_delay_events=1,
                    exit_delay_events=1, slippage_bps=100,
                    entry_slippage_bps=None, decision_slippage_bps=None,
                    exit_slippage_bps=None,
                    stake_lamports=15_000_000, network_fee_lamports=65_000):
    entry_slippage_bps = slippage_bps if entry_slippage_bps is None else entry_slippage_bps
    exit_slippage_bps = slippage_bps if exit_slippage_bps is None else exit_slippage_bps
    component = entry["as_of_chain_component_id"]
    chain_decisions, chain_states = decisions[component], states[component]
    entry_position = 1 + entry_delay_events
    entry_state = chain_states.get(entry_position)
    base = {
        "mint": entry["mint"], "component": component,
        "entry_fill_position": entry_position, "status": "unresolved",
    }
    if entry_state is None:
        return {**base, "reason": "entry_fill_missing"}
    entry_fee = as_int(entry_state.get("fee_bps"))
    entry_sol = as_int(entry_state.get("post_virtual_sol_reserves"))
    entry_token = as_int(entry_state.get("post_virtual_token_reserves"))
    if entry_fee is None:
        return {**base, "reason": "entry_fee_missing"}
    tokens = buy_tokens(stake_lamports, entry_sol, entry_token, entry_fee, entry_slippage_bps)
    if not tokens:
        return {**base, "reason": "entry_quote_missing"}
    base["entry_fill_slot"] = as_int(entry_state.get("slot"))
    trigger_position = None
    for position in sorted(pos for pos in chain_decisions if pos > entry_position):
        features = chain_decisions[position].get("features") or {}
        count = as_int(features.get("recent_5_event_external_count"))
        net = features.get("recent_5_event_external_net_sol")
        sells = as_int(features.get("recent_5_event_external_sell_count"))
        if count == 5 and isinstance(net, (int, float)) and net <= 0 and sells is not None and sells >= 2:
            trigger_position = position
            break
    if trigger_position is None:
        return {**base, "reason": "no_flow_exit"}
    fill_position = trigger_position + exit_delay_events
    exit_state = chain_states.get(fill_position)
    if exit_state is None:
        return {**base, "reason": "exit_delay_missing", "exit_trigger_position": trigger_position}
    exit_fee = as_int(exit_state.get("fee_bps"))
    exit_sol = as_int(exit_state.get("post_virtual_sol_reserves"))
    exit_token = as_int(exit_state.get("post_virtual_token_reserves"))
    if exit_fee is None:
        return {**base, "reason": "exit_fee_missing"}
    proceeds = sell_tokens(tokens, exit_sol, exit_token, exit_fee, exit_slippage_bps)
    if proceeds is None:
        return {**base, "reason": "exit_quote_missing"}
    net_return_pct = (
        proceeds - stake_lamports - 2 * network_fee_lamports
    ) / stake_lamports * 100
    return {
        **base, "status": "resolved", "exit_trigger_position": trigger_position,
        "exit_fill_position": fill_position,
        "entry_fill_slot": as_int(entry_state.get("slot")),
        "exit_fill_slot": as_int(exit_state.get("slot")),
        "net_return_pct": net_return_pct, "peak_net_pct": None,
        "hold_events_after_fill": fill_position - entry_position,
        "reason": "first_flow_exhaustion_window",
        "entry_slippage_bps": entry_slippage_bps,
        "exit_slippage_bps": exit_slippage_bps,
    }


def compare_run(decisions_path, states_path, threshold, slippage, *,
                entry_slippage_bps=None, decision_slippage_bps=None,
                exit_slippage_bps=None, max_entry_pressure=None,
                min_entry_fee_bps=None):
    candidates, decisions, states = load_inputs(
        decisions_path, states_path, threshold,
        max_entry_pressure=max_entry_pressure,
        min_entry_fee_bps=min_entry_fee_bps,
    )
    comparison = {}
    for name, replay in (
        ("baseline_first_flow_exit", replay_baseline),
        ("per_coin_adaptive", replay_adaptive),
    ):
        trades = [
            replay(candidate, decisions, states, entry_delay_events=1,
                   exit_delay_events=1, slippage_bps=slippage,
                   entry_slippage_bps=entry_slippage_bps,
                   decision_slippage_bps=decision_slippage_bps,
                   exit_slippage_bps=exit_slippage_bps)
            for candidate in candidates
        ]
        accepted, blocked = capacity_filter(trades, 3)
        comparison[name] = {
            "accepted": len(accepted), "blocked": len(blocked),
            "summary": summarize(accepted),
        }
    return comparison


def run(decisions_path, states_path, *, threshold=0.02,
        entry_delay_events=1, exit_delay_events=1, slippage_bps=100,
        entry_slippage_bps=None, decision_slippage_bps=None,
        exit_slippage_bps=None, max_entry_pressure=None,
        min_entry_fee_bps=None):
    candidates, decisions, states = load_inputs(
        decisions_path, states_path, threshold,
        max_entry_pressure=max_entry_pressure,
        min_entry_fee_bps=min_entry_fee_bps,
    )
    trades = [
        replay_adaptive(
            candidate, decisions, states,
            entry_delay_events=entry_delay_events,
            exit_delay_events=exit_delay_events,
            slippage_bps=slippage_bps,
            entry_slippage_bps=entry_slippage_bps,
            decision_slippage_bps=decision_slippage_bps,
            exit_slippage_bps=exit_slippage_bps,
        )
        for candidate in candidates
    ]
    accepted, blocked = capacity_filter(trades, 3)
    return {
        "schema_version": "per-coin-adaptive-hold-replay-v1",
        "research_only": True, "entry_threshold": threshold,
        "entry_gate": {"max_external_pressure_ratio": max_entry_pressure,
                       "min_entry_fee_bps": min_entry_fee_bps},
        "execution": {
            "entry_delay_events": entry_delay_events,
            "exit_delay_events": exit_delay_events,
            "slippage_bps_each_side": slippage_bps,
            "entry_slippage_bps_each_side": entry_slippage_bps if entry_slippage_bps is not None else slippage_bps,
            "decision_slippage_bps_each_side": decision_slippage_bps if decision_slippage_bps is not None else slippage_bps,
            "exit_slippage_bps_each_side": exit_slippage_bps if exit_slippage_bps is not None else slippage_bps,
            "network_fee_lamports_each_side": 65_000,
            "stake_lamports": 15_000_000,
            "quote_model": "constant_product_reserve_reconstruction",
        },
        "policy": {
            "tiers": "weak 6-event allowance; moderate 12; strong 24; recalculated at every observed event",
            "weak_time_exit": "age >= current tier allowance, peak < +8%, current <= +5%",
            "hard_stop_pct": -8, "trail_activation_pct": 10,
            "giveback": "weak 15%; moderate 25%; strong 35% of peak net gain",
            "flow_exit": "two consecutive bad 5-event windows only while weak and before trail activation",
            "absolute_safety_horizon": 40,
        },
        "candidate_count": len(candidates),
        "capacity_accepted": len(accepted), "capacity_blocked": len(blocked),
        "summary": summarize(accepted), "trades": accepted,
        "blocked_trades": blocked,
        "same_assumption_baseline_comparison": compare_run(
            decisions_path, states_path, threshold, slippage_bps,
            entry_slippage_bps=entry_slippage_bps,
            decision_slippage_bps=decision_slippage_bps,
            exit_slippage_bps=exit_slippage_bps,
            max_entry_pressure=max_entry_pressure,
            min_entry_fee_bps=min_entry_fee_bps,
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--states", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--threshold", type=float, default=0.02)
    parser.add_argument("--entry-delay-events", type=int, default=1)
    parser.add_argument("--exit-delay-events", type=int, default=1)
    parser.add_argument("--slippage-bps", type=int, default=100)
    parser.add_argument("--entry-slippage-bps", type=int)
    parser.add_argument("--decision-slippage-bps", type=int)
    parser.add_argument("--exit-slippage-bps", type=int)
    parser.add_argument("--max-entry-pressure", type=float)
    parser.add_argument("--min-entry-fee-bps", type=int)
    args = parser.parse_args()
    result = run(
        args.decisions, args.states, threshold=args.threshold,
        entry_delay_events=args.entry_delay_events,
        exit_delay_events=args.exit_delay_events,
        slippage_bps=args.slippage_bps,
        entry_slippage_bps=args.entry_slippage_bps,
        decision_slippage_bps=args.decision_slippage_bps,
        exit_slippage_bps=args.exit_slippage_bps,
        max_entry_pressure=args.max_entry_pressure,
        min_entry_fee_bps=args.min_entry_fee_bps,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "candidate_count": result["candidate_count"],
        "capacity_accepted": result["capacity_accepted"],
        "capacity_blocked": result["capacity_blocked"],
        "summary": result["summary"],
        "baseline": result["same_assumption_baseline_comparison"],
    }, indent=2))


if __name__ == "__main__":
    main()
