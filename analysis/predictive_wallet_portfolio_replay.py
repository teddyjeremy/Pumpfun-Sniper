#!/usr/bin/env python3
"""Wallet-funded predictive and frozen-baseline portfolio replay."""
import argparse
import json
from pathlib import Path

from predictive_pressure_entry_replay import load_position_zero, pressure_ratio
from full_execution_replay import LAMPORTS, as_int, _summarize, replay_one, load_inputs


def wallet_replay(trades, starting_wallet_lamports, stake_lamports, network_fee_lamports, max_positions=1):
    ordered = sorted(trades, key=lambda t: (
        as_int(t.get("entry_fill_slot")) if as_int(t.get("entry_fill_slot")) is not None else 2**63-1,
        t.get("mint", ""), t.get("component", "")))
    cash, locked, realized, unresolved_entry_fees = starting_wallet_lamports, 0, 0, 0
    active, accepted, blocked, ledger = [], [], [], []
    for trade in ordered:
        entry_slot = as_int(trade.get("entry_fill_slot"))
        active = [p for p in active if p["exit_slot"] is None or
                  (entry_slot is not None and p["exit_slot"] >= entry_slot)]
        if entry_slot is None:
            blocked.append({**trade, "wallet_block_reason": "missing_entry_slot"})
            continue
        if len(active) >= max_positions:
            blocked.append({**trade, "wallet_block_reason": "position_capacity"})
            continue
        entry_cost = stake_lamports + network_fee_lamports * (1 + trade.get("entry_failed_attempts", 0))
        if cash < entry_cost:
            blocked.append({**trade, "wallet_block_reason": "insufficient_free_sol"})
            continue
        cash -= entry_cost
        exit_slot = as_int(trade.get("exit_fill_slot")) if trade.get("status") == "resolved" else None
        if trade.get("status") == "resolved":
            proceeds = as_int(trade.get("sol_proceeds_lamports"))
            exit_cost = network_fee_lamports * (1 + trade.get("exit_failed_attempts", 0))
            if proceeds is None or proceeds < exit_cost:
                raise ValueError("invalid resolved proceeds")
            cash += proceeds - exit_cost
            pnl = proceeds - exit_cost - entry_cost
            realized += pnl
            locked_now = 0
        else:
            proceeds, pnl, locked_now = None, None, stake_lamports
            locked += stake_lamports
            unresolved_entry_fees += entry_cost - stake_lamports
        active.append({"exit_slot": exit_slot})
        accepted.append(trade)
        ledger.append({
            "mint": trade.get("mint"), "status": trade.get("status"),
            "entry_slot": entry_slot, "exit_slot": exit_slot,
            "entry_cost_lamports": entry_cost, "exit_proceeds_lamports": proceeds,
            "net_pnl_lamports": pnl, "locked_stake_lamports": locked_now,
            "free_wallet_after_lamports": cash,
        })
    summary = _summarize(accepted)
    if cash + locked != starting_wallet_lamports + realized - unresolved_entry_fees:
        raise AssertionError("wallet conservation invariant failed")
    summary.update({
        "accepted": len(accepted), "wallet_blocked": len(blocked),
        "starting_wallet_sol": starting_wallet_lamports/LAMPORTS,
        "stake_sol": stake_lamports/LAMPORTS, "max_positions": max_positions,
        "realized_pnl_sol": realized/LAMPORTS, "ending_free_sol": cash/LAMPORTS,
        "unresolved_stake_locked_sol": locked/LAMPORTS,
        "unresolved_entry_fees_expensed_sol": unresolved_entry_fees/LAMPORTS,
        "conservative_equity_at_cost_sol": (cash+locked)/LAMPORTS,
        "ledger": ledger,
    })
    return summary, blocked


def simulate(candidates, decisions, states, *, signal_position, threshold_label,
             starting_wallet_lamports, stake_lamports, network_fee_lamports,
             slippage_bps, entry_delay_events, exit_delay_events,
             entry_failed_attempts, exit_failed_attempts, max_positions):
    trades = [replay_one(
        d, decisions, states,
        entry_delay_events=entry_delay_events, exit_delay_events=exit_delay_events,
        entry_failed_attempts=entry_failed_attempts, exit_failed_attempts=exit_failed_attempts,
        slippage_bps=slippage_bps, stake_lamports=stake_lamports,
        network_fee_entry_lamports=network_fee_lamports,
        network_fee_exit_lamports=network_fee_lamports,
        max_hold_events=0, signal_position=signal_position,
    ) for d in candidates]
    summary, blocked = wallet_replay(
        trades, starting_wallet_lamports, stake_lamports,
        network_fee_lamports, max_positions)
    summary.update({
        "threshold": threshold_label, "signal_candidates": len(candidates),
        "blocked_details": blocked,
    })
    return summary


def run(decisions_path, states_path, thresholds, starting_wallet_lamports,
        stake_lamports, network_fee_lamports, slippage_bps,
        entry_delay_events, exit_delay_events, max_positions):
    candidates, decision_map, state_map = load_position_zero(decisions_path, states_path)
    predictive_results = {}
    for threshold in thresholds:
        selected = [d for d in candidates
                    if pressure_ratio(d) is not None and pressure_ratio(d) > threshold]
        selected.sort(key=lambda d: (
            as_int(d.get("as_of_slot")) if as_int(d.get("as_of_slot")) is not None else 2**63-1,
            d.get("mint", ""), d.get("as_of_chain_component_id", "")))
        predictive_results[str(threshold)] = selected

    baseline_candidates, baseline_decisions, baseline_states = load_inputs(
        decisions_path, states_path, 0.10)
    baseline_candidates.sort(key=lambda d: (
        as_int(d.get("as_of_slot")) if as_int(d.get("as_of_slot")) is not None else 2**63-1,
        d.get("mint", ""), d.get("as_of_chain_component_id", "")))

    common = dict(
        starting_wallet_lamports=starting_wallet_lamports,
        stake_lamports=stake_lamports, network_fee_lamports=network_fee_lamports,
        slippage_bps=slippage_bps, entry_delay_events=entry_delay_events,
        exit_delay_events=exit_delay_events, entry_failed_attempts=0,
        exit_failed_attempts=0, max_positions=max_positions,
    )
    base_results = []
    for threshold in thresholds:
        base_results.append(simulate(
            predictive_results[str(threshold)], decision_map, state_map,
            signal_position=0, threshold_label=threshold, **common))

    baseline = simulate(
        baseline_candidates, baseline_decisions, baseline_states,
        signal_position=1, threshold_label="frozen_strict_position_1",
        **common)

    stress_specs = [
        ("base", 1, 0, 0, 0, 100),
        ("entry_delay_2", 2, 0, 0, 0, 100),
        ("exit_delay_1", 1, 1, 0, 0, 100),
        ("one_failed_entry", 1, 0, 1, 0, 100),
        ("one_failed_exit", 1, 0, 0, 1, 100),
        ("slippage_200bps", 1, 0, 0, 0, 200),
        ("combined_delay_failure_200bps", 2, 1, 1, 1, 200),
    ]
    stress_results = []
    for name, entry_delay, exit_delay, entry_fail, exit_fail, slip in stress_specs:
        for threshold in thresholds:
            summary = simulate(
                predictive_results[str(threshold)], decision_map, state_map,
                signal_position=0, threshold_label=threshold,
                starting_wallet_lamports=starting_wallet_lamports,
                stake_lamports=stake_lamports, network_fee_lamports=network_fee_lamports,
                slippage_bps=slip, entry_delay_events=entry_delay,
                exit_delay_events=exit_delay, entry_failed_attempts=entry_fail,
                exit_failed_attempts=exit_fail, max_positions=max_positions)
            summary.pop("ledger", None)
            summary.pop("blocked_details", None)
            summary["scenario"] = name
            summary["execution"] = {
                "entry_delay_events": entry_delay, "exit_delay_events": exit_delay,
                "entry_failed_attempts": entry_fail, "exit_failed_attempts": exit_fail,
                "slippage_bps_each_side": slip,
            }
            stress_results.append(summary)

    return {
        "schema_version": "predictive-wallet-portfolio-replay-v2",
        "position_zero_components": len(candidates),
        "baseline_definition": (
            "Frozen strict-pressure baseline: signal at chain position 1 using "
            "the existing >10% pressure rule; enter at position 2 after one event. "
            "Same wallet, stake, fees, slippage and one-position ledger as predictive."
        ),
        "assumptions": {
            "starting_wallet_sol": starting_wallet_lamports/LAMPORTS,
            "stake_sol": stake_lamports/LAMPORTS,
            "network_fee_lamports_per_attempt_per_side": network_fee_lamports,
            "slippage_bps_each_side": slippage_bps,
            "entry_delay_events": entry_delay_events,
            "exit_delay_events": exit_delay_events,
            "max_positions": max_positions,
            "unresolved_inventory": "stake locked at cost; no fabricated mark-to-market",
            "quote": "constant-product reserve reconstruction, not signed fills",
            "wallet_invariant": "free cash + unresolved stake = starting wallet + resolved net PnL - entry fees paid on unresolved positions",
        },
        "baseline_wallet_result": baseline,
        "predictive_threshold_results": base_results,
        "stress_results": stress_results,
        "limitations": [
            "event-count delay is not wall-clock or transaction-inclusion latency",
            "slippage is a synthetic adverse haircut, not measured historical slippage",
            "quotes are reconstructed from reserve states, not historical SDK quotes or signed fills",
            "same-slot cross-mint order is ambiguous; deterministic mint order is used",
            "market-cap, USD volume, token age and security gates are not fabricated from reserve proxies",
            "thresholds are exploratory and require untouched cohort validation",
        ],
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--decisions", required=True, type=Path)
    p.add_argument("--states", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--thresholds", default="0.005,0.01,0.02,0.05,0.10")
    p.add_argument("--starting-wallet-lamports", type=int, default=100_000_000)
    p.add_argument("--stake-lamports", type=int, default=15_000_000)
    p.add_argument("--network-fee-lamports", type=int, default=65_000)
    p.add_argument("--slippage-bps", type=int, default=100)
    p.add_argument("--entry-delay-events", type=int, default=1)
    p.add_argument("--exit-delay-events", type=int, default=0)
    p.add_argument("--max-positions", type=int, default=1)
    a = p.parse_args()
    result = run(
        a.decisions, a.states, tuple(float(x) for x in a.thresholds.split(",")),
        a.starting_wallet_lamports, a.stake_lamports, a.network_fee_lamports,
        a.slippage_bps, a.entry_delay_events, a.exit_delay_events, a.max_positions)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({
        "baseline": {
            "signals": result["baseline_wallet_result"]["signal_candidates"],
            "accepted": result["baseline_wallet_result"]["accepted"],
            "wins": result["baseline_wallet_result"]["wins"],
            "losses": result["baseline_wallet_result"]["losses"],
            "realized_pnl_sol": result["baseline_wallet_result"]["realized_pnl_sol"],
            "ending_equity_sol": result["baseline_wallet_result"]["conservative_equity_at_cost_sol"],
        },
        "predictive": [{
            "threshold": x["threshold"], "signals": x["signal_candidates"],
            "accepted": x["accepted"], "wins": x["wins"], "losses": x["losses"],
            "realized_pnl_sol": x["realized_pnl_sol"],
            "ending_equity_sol": x["conservative_equity_at_cost_sol"],
        } for x in result["predictive_threshold_results"]],
    }, indent=2))


if __name__ == "__main__":
    main()
