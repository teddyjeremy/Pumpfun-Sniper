#!/usr/bin/env python3
"""Chronological SOL-wallet replay with progressive sizing and 1->3 concurrency.

This is a portfolio wrapper around the reserve-state execution reconstruction.
All wallet accounting is in lamports/SOL. Slippage remains an explicit scenario
haircut and is not represented as measured historical execution.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from full_execution_replay import load_inputs, replay_one, as_int, LAMPORTS


def sol(lamports: int) -> float:
    return lamports / LAMPORTS


def dynamic_trade_size(equity_lamports: int, initial_lamports: int,
                       cap_lamports: int, fraction_bps: int,
                       increment_lamports: int) -> int:
    if min(equity_lamports, initial_lamports, cap_lamports,
           increment_lamports) <= 0 or not 0 < fraction_bps <= 10_000:
        raise ValueError("invalid_sizing_configuration")
    target = equity_lamports * fraction_bps // 10_000
    rounded = (target // increment_lamports) * increment_lamports
    return min(cap_lamports, max(initial_lamports, rounded))


def concurrency_limit(equity_lamports: int, two_position_at: int,
                      three_position_at: int) -> int:
    if three_position_at < two_position_at:
        raise ValueError("concurrency_threshold_order_invalid")
    if equity_lamports >= three_position_at:
        return 3
    if equity_lamports >= two_position_at:
        return 2
    return 1


def replay_portfolio(decisions_path, states_path, *,
        initial_wallet_lamports=100_000_000,
        initial_trade_lamports=15_000_000,
        max_trade_lamports=100_000_000,
        sizing_fraction_bps=1500,
        sizing_increment_lamports=1_000_000,
        fee_reserve_lamports=5_000_000,
        two_position_at_lamports=200_000_000,
        three_position_at_lamports=300_000_000,
        threshold=0.10, entry_delay_events=0, exit_delay_events=0,
        entry_failed_attempts=0, exit_failed_attempts=0,
        slippage_bps=100, network_fee_entry_lamports=65_000,
        network_fee_exit_lamports=65_000, max_hold_events=0):
    if initial_wallet_lamports <= 0 or initial_trade_lamports > max_trade_lamports:
        raise ValueError("invalid_wallet_or_trade_limits")
    if initial_wallet_lamports < initial_trade_lamports + fee_reserve_lamports:
        raise ValueError("initial_wallet_cannot_fund_trade_and_fee_reserve")

    candidates, decisions, states = load_inputs(decisions_path, states_path, threshold)
    cash = initial_wallet_lamports
    open_positions = []
    closed = []
    blocked = []
    peak_equity = initial_wallet_lamports
    max_drawdown = 0

    def settle_before(slot):
        nonlocal cash, open_positions, peak_equity, max_drawdown
        still_open = []
        for trade in open_positions:
            exit_slot = as_int(trade.get("exit_fill_slot"))
            if trade.get("status") == "resolved" and exit_slot is not None and exit_slot < slot:
                proceeds = trade["sol_proceeds_lamports"]
                exit_fees = trade["network_fee_exit_total_lamports"]
                cash += proceeds - exit_fees
                trade["portfolio_exit_cash_lamports"] = proceeds - exit_fees
                trade["portfolio_net_pnl_lamports"] = (
                    proceeds - trade["stake_lamports"]
                    - trade["network_fee_entry_total_lamports"] - exit_fees
                )
                closed.append(trade)
            else:
                still_open.append(trade)
        open_positions = still_open
        equity = cash + sum(t["stake_lamports"] for t in open_positions)
        peak_equity = max(peak_equity, equity)
        max_drawdown = max(max_drawdown, peak_equity - equity)

    for candidate in candidates:
        # First create a small quote only to establish the candidate's fill slot.
        probe = replay_one(candidate, decisions, states,
            entry_delay_events=entry_delay_events, exit_delay_events=exit_delay_events,
            entry_failed_attempts=entry_failed_attempts, exit_failed_attempts=exit_failed_attempts,
            slippage_bps=slippage_bps, stake_lamports=initial_trade_lamports,
            network_fee_entry_lamports=network_fee_entry_lamports,
            network_fee_exit_lamports=network_fee_exit_lamports,
            max_hold_events=max_hold_events)
        entry_slot = as_int(probe.get("entry_fill_slot"))
        if entry_slot is None:
            blocked.append({"mint": candidate.get("mint"),
                            "reason": probe.get("reason", "entry_fill_slot_unknown")})
            continue
        settle_before(entry_slot)
        equity = cash + sum(t["stake_lamports"] for t in open_positions)
        limit = concurrency_limit(equity, two_position_at_lamports,
                                  three_position_at_lamports)
        if len(open_positions) >= limit:
            blocked.append({"mint": candidate.get("mint"),
                            "reason": "progressive_concurrency_limit",
                            "active_positions": len(open_positions),
                            "allowed_positions": limit,
                            "equity_sol": sol(equity)})
            continue
        stake = dynamic_trade_size(equity, initial_trade_lamports,
                                   max_trade_lamports, sizing_fraction_bps,
                                   sizing_increment_lamports)
        entry_fees = network_fee_entry_lamports * (1 + entry_failed_attempts)
        if cash - stake - entry_fees < fee_reserve_lamports:
            blocked.append({"mint": candidate.get("mint"),
                            "reason": "insufficient_cash_after_fee_reserve",
                            "cash_sol": sol(cash), "requested_trade_sol": sol(stake),
                            "entry_fees_sol": sol(entry_fees),
                            "required_fee_reserve_sol": sol(fee_reserve_lamports)})
            continue

        trade = replay_one(candidate, decisions, states,
            entry_delay_events=entry_delay_events, exit_delay_events=exit_delay_events,
            entry_failed_attempts=entry_failed_attempts, exit_failed_attempts=exit_failed_attempts,
            slippage_bps=slippage_bps, stake_lamports=stake,
            network_fee_entry_lamports=network_fee_entry_lamports,
            network_fee_exit_lamports=network_fee_exit_lamports,
            max_hold_events=max_hold_events)
        if as_int(trade.get("entry_fill_slot")) is None or as_int(trade.get("tokens_received_raw")) is None:
            blocked.append({"mint": candidate.get("mint"),
                            "reason": trade.get("reason", "entry_execution_unavailable")})
            continue
        cash -= stake + entry_fees
        trade["portfolio_entry_cash_lamports"] = stake + entry_fees
        trade["portfolio_equity_at_entry_lamports"] = equity
        trade["portfolio_concurrency_limit"] = limit
        trade["portfolio_trade_size_lamports"] = stake
        open_positions.append(trade)

    settle_before(2**63 - 1)
    unresolved = open_positions
    realized_pnl = sum(t["portfolio_net_pnl_lamports"] for t in closed)
    unresolved_cost = sum(t["stake_lamports"] for t in unresolved)
    # Unresolved positions are not marked to an invented price; report cash and cost basis separately.
    wins = sum(t["portfolio_net_pnl_lamports"] > 0 for t in closed)
    losses = sum(t["portfolio_net_pnl_lamports"] <= 0 for t in closed)
    return {
        "schema_version": "sol-wallet-progressive-replay-v1",
        "accounting_currency": "SOL",
        "assumptions": {
            "starting_wallet_sol": sol(initial_wallet_lamports),
            "initial_trade_sol": sol(initial_trade_lamports),
            "maximum_trade_sol": sol(max_trade_lamports),
            "sizing_rule": "max(initial trade, 15% of cost-basis wallet equity rounded down to 0.001 SOL), capped at 0.1 SOL",
            "concurrency_rule": "1 position below 0.2 SOL equity; 2 at or above 0.2 SOL; 3 at or above 0.3 SOL",
            "fee_reserve_sol": sol(fee_reserve_lamports),
            "slippage_bps_each_side": slippage_bps,
            "entry_delay_events": entry_delay_events,
            "exit_delay_events": exit_delay_events,
            "entry_failed_attempts": entry_failed_attempts,
            "exit_failed_attempts": exit_failed_attempts,
            "network_fee_sol_per_attempt_each_side": sol(network_fee_entry_lamports),
            "reserve_quotes_are_reconstructed_not_historical_signed_fills": True,
            "unresolved_positions_are_not_marked_to_market": True
        },
        "summary": {
            "candidates": len(candidates),
            "accepted_positions": len(closed) + len(unresolved),
            "closed_trades": len(closed),
            "unresolved_positions": len(unresolved),
            "blocked_entries": len(blocked),
            "wins": wins,
            "losses": losses,
            "win_loss_ratio": wins / losses if losses else ("infinite" if wins else None),
            "starting_wallet_sol": sol(initial_wallet_lamports),
            "ending_available_cash_sol": sol(cash),
            "unresolved_position_cost_basis_sol": sol(unresolved_cost),
            "ending_equity_at_cost_basis_sol": sol(cash + unresolved_cost),
            "realized_net_pnl_sol": sol(realized_pnl),
            "maximum_drawdown_at_cost_basis_sol": sol(max_drawdown),
            "peak_equity_at_cost_basis_sol": sol(peak_equity),
            "total_entry_and_exit_network_fees_sol": sol(
                sum(t["network_fee_entry_total_lamports"] +
                    t.get("network_fee_exit_total_lamports", 0) for t in closed + unresolved)
            )
        },
        "closed_trades": closed,
        "unresolved_positions": unresolved,
        "blocked_entries": blocked
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--decisions", required=True, type=Path)
    p.add_argument("--states", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--initial-wallet-lamports", type=int, default=100_000_000)
    p.add_argument("--initial-trade-lamports", type=int, default=15_000_000)
    p.add_argument("--max-trade-lamports", type=int, default=100_000_000)
    p.add_argument("--fee-reserve-lamports", type=int, default=5_000_000)
    p.add_argument("--two-position-at-lamports", type=int, default=200_000_000)
    p.add_argument("--three-position-at-lamports", type=int, default=300_000_000)
    p.add_argument("--entry-delay-events", type=int, default=1)
    p.add_argument("--exit-delay-events", type=int, default=1)
    p.add_argument("--entry-failed-attempts", type=int, default=0)
    p.add_argument("--exit-failed-attempts", type=int, default=0)
    p.add_argument("--slippage-bps", type=int, default=100)
    p.add_argument("--network-fee-lamports", type=int, default=65_000)
    p.add_argument("--threshold", type=float, default=0.10)
    args = p.parse_args()
    result = replay_portfolio(
        args.decisions, args.states,
        initial_wallet_lamports=args.initial_wallet_lamports,
        initial_trade_lamports=args.initial_trade_lamports,
        max_trade_lamports=args.max_trade_lamports,
        fee_reserve_lamports=args.fee_reserve_lamports,
        two_position_at_lamports=args.two_position_at_lamports,
        three_position_at_lamports=args.three_position_at_lamports,
        entry_delay_events=args.entry_delay_events,
        exit_delay_events=args.exit_delay_events,
        entry_failed_attempts=args.entry_failed_attempts,
        exit_failed_attempts=args.exit_failed_attempts,
        slippage_bps=args.slippage_bps,
        network_fee_entry_lamports=args.network_fee_lamports,
        network_fee_exit_lamports=args.network_fee_lamports,
        threshold=args.threshold)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
