#!/usr/bin/env python3
"""Funded-wallet comparison for baseline and per-coin adaptive exits."""
import argparse
import json
import math
from pathlib import Path

from per_coin_adaptive_hold_replay import (
    load_inputs, replay_adaptive, replay_baseline,
)

LAMPORTS = 1_000_000_000


def dynamic_trade_size(equity_lamports):
    target = equity_lamports * 1500 // 10_000
    rounded = target // 1_000_000 * 1_000_000
    return min(100_000_000, max(15_000_000, rounded))


def wallet_replay(candidates, decisions, states, replay_fn, *,
                  slippage_bps, entry_slippage_bps=None,
                  decision_slippage_bps=None, exit_slippage_bps=None,
                  entry_delay_events=1, exit_delay_events=1,
                  network_fee_lamports=65_000):
    entry_slippage_bps = slippage_bps if entry_slippage_bps is None else entry_slippage_bps
    decision_slippage_bps = slippage_bps if decision_slippage_bps is None else decision_slippage_bps
    exit_slippage_bps = slippage_bps if exit_slippage_bps is None else exit_slippage_bps
    cash = 100_000_000
    open_positions, closed, blocked = [], [], []
    peak_equity, maximum_drawdown = cash, 0

    def settle_before(entry_slot):
        nonlocal cash, open_positions, closed, peak_equity, maximum_drawdown
        remaining = []
        for trade in open_positions:
            exit_slot = trade.get("exit_fill_slot")
            if trade["status"] == "resolved" and exit_slot is not None and exit_slot < entry_slot:
                proceeds = trade["sol_proceeds_lamports"]
                cash += proceeds - network_fee_lamports
                trade["portfolio_net_pnl_lamports"] = (
                    proceeds - trade["stake_lamports"] - 2 * network_fee_lamports
                )
                closed.append(trade)
            else:
                remaining.append(trade)
        open_positions = remaining
        equity = cash + sum(trade["stake_lamports"] for trade in open_positions)
        peak_equity = max(peak_equity, equity)
        maximum_drawdown = max(maximum_drawdown, peak_equity - equity)

    for candidate in candidates:
        probe = replay_fn(
            candidate, decisions, states,
            entry_delay_events=entry_delay_events,
            exit_delay_events=exit_delay_events,
            slippage_bps=slippage_bps,
            entry_slippage_bps=entry_slippage_bps,
            decision_slippage_bps=decision_slippage_bps,
            exit_slippage_bps=exit_slippage_bps,
            stake_lamports=15_000_000,
            network_fee_lamports=network_fee_lamports,
        )
        entry_slot = probe.get("entry_fill_slot")
        if entry_slot is None:
            blocked.append({"mint": candidate["mint"],
                            "reason": probe.get("reason", "entry_fill_slot_missing")})
            continue
        settle_before(entry_slot)
        equity = cash + sum(trade["stake_lamports"] for trade in open_positions)
        concurrency_limit = 1 if equity < 200_000_000 else 2 if equity < 300_000_000 else 3
        if len(open_positions) >= concurrency_limit:
            blocked.append({"mint": candidate["mint"],
                            "reason": "progressive_concurrency_limit"})
            continue
        stake = dynamic_trade_size(equity)
        if cash - stake - network_fee_lamports < 5_000_000:
            blocked.append({"mint": candidate["mint"], "reason": "fee_reserve"})
            continue

        trade = replay_fn(
            candidate, decisions, states,
            entry_delay_events=entry_delay_events,
            exit_delay_events=exit_delay_events,
            slippage_bps=slippage_bps,
            entry_slippage_bps=entry_slippage_bps,
            decision_slippage_bps=decision_slippage_bps,
            exit_slippage_bps=exit_slippage_bps,
            stake_lamports=stake,
            network_fee_lamports=network_fee_lamports,
        )
        trade["entry_fill_slot"] = entry_slot
        trade["stake_lamports"] = stake
        trade["network_fee_entry_total_lamports"] = network_fee_lamports
        trade["network_fee_exit_total_lamports"] = (
            network_fee_lamports if trade.get("status") == "resolved" else 0
        )
        if trade.get("status") == "resolved":
            if "sol_proceeds_lamports" not in trade:
                trade["sol_proceeds_lamports"] = round(
                    stake + 2 * network_fee_lamports
                    + trade["net_return_pct"] / 100 * stake
                )
        trade["portfolio_equity_at_entry_lamports"] = equity
        trade["portfolio_concurrency_limit"] = concurrency_limit
        cash -= stake + network_fee_lamports
        open_positions.append(trade)

    settle_before(2**63 - 1)
    unresolved = open_positions
    realized_pnl = sum(trade["portfolio_net_pnl_lamports"] for trade in closed)
    wins = sum(trade["portfolio_net_pnl_lamports"] > 0 for trade in closed)
    losses = len(closed) - wins
    unresolved_cost = sum(trade["stake_lamports"] for trade in unresolved)
    trade_returns = [
        trade["portfolio_net_pnl_lamports"] / trade["stake_lamports"] * 100
        for trade in closed
    ]
    ordered = sorted(trade_returns)
    tail = ordered[:max(1, math.ceil(len(ordered) * 0.10))] if ordered else []
    total_fees = sum(
        trade["network_fee_entry_total_lamports"]
        + trade.get("network_fee_exit_total_lamports", 0)
        for trade in closed + unresolved
    )
    return {
        "accepted_positions": len(closed) + len(unresolved),
        "closed_trades": len(closed), "unresolved_positions": len(unresolved),
        "blocked_entries": len(blocked), "wins": wins, "losses": losses,
        "win_loss_ratio": wins / losses if losses else None,
        "starting_wallet_sol": 0.1,
        "ending_available_cash_sol": cash / LAMPORTS,
        "unresolved_cost_basis_sol": unresolved_cost / LAMPORTS,
        "ending_equity_at_cost_basis_sol": (cash + unresolved_cost) / LAMPORTS,
        "realized_net_pnl_sol": realized_pnl / LAMPORTS,
        "maximum_drawdown_at_cost_basis_sol": maximum_drawdown / LAMPORTS,
        "peak_equity_at_cost_basis_sol": peak_equity / LAMPORTS,
        "worst_closed_trade_net_pct": min(trade_returns) if trade_returns else None,
        "cvar10_closed_trade_net_pct": sum(tail) / len(tail) if tail else None,
        "total_network_fees_sol": total_fees / LAMPORTS,
        "blocked_reasons": {
            reason: sum(row["reason"] == reason for row in blocked)
            for reason in sorted({row["reason"] for row in blocked})
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True, type=Path)
    parser.add_argument("--states", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--threshold", type=float, default=0.02)
    parser.add_argument("--slippage-bps", type=int, default=100)
    parser.add_argument("--entry-slippage-bps", type=int)
    parser.add_argument("--decision-slippage-bps", type=int)
    parser.add_argument("--exit-slippage-bps", type=int)
    parser.add_argument("--max-entry-pressure", type=float)
    parser.add_argument("--min-entry-fee-bps", type=int)
    parser.add_argument("--entry-delay-events", type=int, default=1)
    parser.add_argument("--exit-delay-events", type=int, default=1)
    parser.add_argument("--network-fee-lamports", type=int, default=65_000)
    args = parser.parse_args()
    candidates, decisions, states = load_inputs(
        args.decisions, args.states, args.threshold,
        max_entry_pressure=args.max_entry_pressure,
        min_entry_fee_bps=args.min_entry_fee_bps,
    )
    result = {
        "schema_version": "per-coin-adaptive-funded-wallet-v1",
        "research_only": True,
        "candidate_count": len(candidates),
        "entry_gate": {"max_external_pressure_ratio": args.max_entry_pressure,
                       "min_entry_fee_bps": args.min_entry_fee_bps},
        "execution": {
            "entry_delay_events": args.entry_delay_events,
            "exit_delay_events": args.exit_delay_events,
            "slippage_bps_each_side": args.slippage_bps,
            "entry_slippage_bps_each_side": args.entry_slippage_bps if args.entry_slippage_bps is not None else args.slippage_bps,
            "decision_slippage_bps_each_side": args.decision_slippage_bps if args.decision_slippage_bps is not None else args.slippage_bps,
            "exit_slippage_bps_each_side": args.exit_slippage_bps if args.exit_slippage_bps is not None else args.slippage_bps,
            "network_fee_lamports_each_side": args.network_fee_lamports,
            "starting_wallet_sol": 0.1, "initial_trade_sol": 0.015,
            "maximum_trade_sol": 0.1, "fee_reserve_sol": 0.005,
            "sizing": "max(0.015 SOL, 15% of cost-basis equity rounded down to 0.001 SOL), capped at 0.1 SOL",
            "concurrency": "1 below 0.2 SOL; 2 at/above 0.2 SOL; 3 at/above 0.3 SOL",
            "unresolved_positions_marked_to_market": False,
        },
        "baseline": wallet_replay(
            candidates, decisions, states, replay_baseline,
            slippage_bps=args.slippage_bps,
            entry_slippage_bps=args.entry_slippage_bps,
            decision_slippage_bps=args.decision_slippage_bps,
            exit_slippage_bps=args.exit_slippage_bps,
            entry_delay_events=args.entry_delay_events,
            exit_delay_events=args.exit_delay_events,
            network_fee_lamports=args.network_fee_lamports,
        ),
        "adaptive": wallet_replay(
            candidates, decisions, states, replay_adaptive,
            slippage_bps=args.slippage_bps,
            entry_slippage_bps=args.entry_slippage_bps,
            decision_slippage_bps=args.decision_slippage_bps,
            exit_slippage_bps=args.exit_slippage_bps,
            entry_delay_events=args.entry_delay_events,
            exit_delay_events=args.exit_delay_events,
            network_fee_lamports=args.network_fee_lamports,
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
