#!/usr/bin/env python3
"""Funded SOL-wallet replay for progress-aware dynamic hold/exit policies."""
import argparse
import json
from pathlib import Path

from dynamic_hold_exit_replay import as_int, load_inputs, replay_one

LAMPORTS = 1_000_000_000


def dynamic_trade_size(equity_lamports):
    target = equity_lamports * 1500 // 10_000
    rounded = target // 1_000_000 * 1_000_000
    return min(100_000_000, max(15_000_000, rounded))


def replay_portfolio(candidates, decisions, states, config, *,
                     slippage_bps, entry_delay_events, exit_delay_events,
                     network_fee_lamports):
    cash = 100_000_000
    open_positions, closed, blocked = [], [], []
    peak_equity = cash
    maximum_drawdown = 0

    def settle_before(entry_slot):
        nonlocal cash, open_positions, closed, peak_equity, maximum_drawdown
        remaining = []
        for trade in open_positions:
            exit_slot = as_int(trade.get("exit_fill_slot"))
            if trade["status"] == "resolved" and exit_slot is not None and exit_slot < entry_slot:
                exit_fee = trade["network_fee_exit_total_lamports"]
                cash += trade["sol_proceeds_lamports"] - exit_fee
                trade["portfolio_net_pnl_lamports"] = (
                    trade["sol_proceeds_lamports"] - trade["stake_lamports"]
                    - trade["network_fee_entry_total_lamports"] - exit_fee
                )
                closed.append(trade)
            else:
                remaining.append(trade)
        open_positions = remaining
        equity = cash + sum(trade["stake_lamports"] for trade in open_positions)
        peak_equity = max(peak_equity, equity)
        maximum_drawdown = max(maximum_drawdown, peak_equity - equity)

    replay_args = {
        key: value for key, value in config.items()
        if key != "name"
    }
    for candidate in candidates:
        probe = replay_one(
            candidate, decisions, states,
            entry_delay_events=entry_delay_events,
            exit_delay_events=exit_delay_events,
            slippage_bps=slippage_bps,
            stake_lamports=15_000_000,
            network_fee_lamports=network_fee_lamports,
            **replay_args,
        )
        entry_slot = as_int(states[candidate["as_of_chain_component_id"]]
                            .get(1 + entry_delay_events, {}).get("slot"))
        if entry_slot is None:
            blocked.append({"mint": candidate["mint"],
                            "reason": probe.get("reason", "entry_fill_slot_missing")})
            continue
        settle_before(entry_slot)
        equity = cash + sum(trade["stake_lamports"] for trade in open_positions)
        concurrency_limit = 1 if equity < 200_000_000 else 2 if equity < 300_000_000 else 3
        if len(open_positions) >= concurrency_limit:
            blocked.append({"mint": candidate["mint"], "reason": "progressive_concurrency_limit"})
            continue

        stake = dynamic_trade_size(equity)
        entry_fee = network_fee_lamports
        if cash - stake - entry_fee < 5_000_000:
            blocked.append({"mint": candidate["mint"], "reason": "fee_reserve"})
            continue
        trade = replay_one(
            candidate, decisions, states,
            entry_delay_events=entry_delay_events,
            exit_delay_events=exit_delay_events,
            slippage_bps=slippage_bps,
            stake_lamports=stake,
            network_fee_lamports=network_fee_lamports,
            **replay_args,
        )
        trade["entry_fill_slot"] = entry_slot
        trade["stake_lamports"] = stake
        trade["network_fee_entry_total_lamports"] = network_fee_lamports
        trade.setdefault("network_fee_exit_total_lamports", 0)
        trade["portfolio_equity_at_entry_lamports"] = equity
        trade["portfolio_concurrency_limit"] = concurrency_limit
        cash -= stake + entry_fee
        open_positions.append(trade)

    settle_before(2**63 - 1)
    unresolved = open_positions
    realized_pnl = sum(trade["portfolio_net_pnl_lamports"] for trade in closed)
    wins = sum(trade["portfolio_net_pnl_lamports"] > 0 for trade in closed)
    losses = len(closed) - wins
    unresolved_cost = sum(trade["stake_lamports"] for trade in unresolved)
    total_fees = sum(
        trade["network_fee_entry_total_lamports"]
        + trade.get("network_fee_exit_total_lamports", 0)
        for trade in closed + unresolved
    )
    return {
        "candidates": len(candidates),
        "accepted_positions": len(closed) + len(unresolved),
        "closed_trades": len(closed),
        "unresolved_positions": len(unresolved),
        "blocked_entries": len(blocked),
        "wins": wins, "losses": losses,
        "win_loss_ratio": wins / losses if losses else None,
        "starting_wallet_sol": 0.1,
        "ending_available_cash_sol": cash / LAMPORTS,
        "unresolved_position_cost_basis_sol": unresolved_cost / LAMPORTS,
        "ending_equity_at_cost_basis_sol": (cash + unresolved_cost) / LAMPORTS,
        "realized_net_pnl_sol": realized_pnl / LAMPORTS,
        "maximum_drawdown_at_cost_basis_sol": maximum_drawdown / LAMPORTS,
        "peak_equity_at_cost_basis_sol": peak_equity / LAMPORTS,
        "total_network_fees_sol": total_fees / LAMPORTS,
        "blocked_reasons": {
            reason: sum(row["reason"] == reason for row in blocked)
            for reason in sorted({row["reason"] for row in blocked})
        },
        "closed_trades": closed,
        "unresolved_positions": unresolved,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True, type=Path)
    parser.add_argument("--states", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--threshold", type=float, default=0.02)
    parser.add_argument("--slippage-bps", type=int, default=100)
    parser.add_argument("--entry-delay-events", type=int, default=1)
    parser.add_argument("--exit-delay-events", type=int, default=1)
    parser.add_argument("--network-fee-lamports", type=int, default=65_000)
    args = parser.parse_args()

    candidates, decisions, states = load_inputs(
        args.decisions, args.states, args.threshold)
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
        {"name": "fixed_max_hold10_control", "hard_stop_pct": 1000,
         "trail_activation_pct": 1000, "trail_giveback_fraction": 0.40,
         "stagnation_events": 0, "stagnation_progress_pct": 0,
         "stagnation_current_pct": 0, "flow_confirmation_windows": 1,
         "max_hold_events": 10},
    ]
    results = []
    for config in configs:
        result = replay_portfolio(
            candidates, decisions, states, config,
            slippage_bps=args.slippage_bps,
            entry_delay_events=args.entry_delay_events,
            exit_delay_events=args.exit_delay_events,
            network_fee_lamports=args.network_fee_lamports,
        )
        results.append({"config": config, "summary": {
            key: value for key, value in result.items()
            if key not in ("closed_trades", "unresolved_positions")
        }, "closed_trades": result["closed_trades"],
            "unresolved_positions": result["unresolved_positions"]})

    output = {
        "schema_version": "dynamic-hold-exit-funded-wallet-v1",
        "research_only": True, "entry_threshold": args.threshold,
        "execution": {
            "entry_delay_events": args.entry_delay_events,
            "exit_delay_events": args.exit_delay_events,
            "slippage_bps_each_side": args.slippage_bps,
            "network_fee_lamports_each_side": args.network_fee_lamports,
            "initial_wallet_sol": 0.1, "initial_trade_sol": 0.015,
            "maximum_trade_sol": 0.1, "fee_reserve_sol": 0.005,
            "sizing_rule": "max(0.015 SOL, 15% of cost-basis equity rounded down to 0.001 SOL), capped at 0.1 SOL",
            "concurrency_rule": "1 below 0.2 SOL; 2 at/above 0.2 SOL; 3 at/above 0.3 SOL",
            "unresolved_positions_not_marked_to_market": True,
        },
        "candidate_count": len(candidates), "results": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "candidate_count": len(candidates),
        "results": [{"config": row["config"]["name"], **row["summary"]}
                    for row in results],
    }, indent=2))


if __name__ == "__main__":
    main()
