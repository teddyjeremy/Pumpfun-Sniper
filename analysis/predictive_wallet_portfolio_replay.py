#!/usr/bin/env python3
"""Wallet-funded chronological portfolio accounting for predictive pressure replay."""
import argparse
import json
from pathlib import Path
from predictive_pressure_entry_replay import load_position_zero, pressure_ratio
from full_execution_replay import LAMPORTS, as_int, _summarize, replay_one


def wallet_replay(trades, starting_wallet_lamports, stake_lamports, network_fee_lamports, max_positions=1):
    ordered = sorted(trades, key=lambda t: (as_int(t.get("entry_fill_slot")) if as_int(t.get("entry_fill_slot")) is not None else 2**63-1, t.get("mint", "")))
    cash, locked, realized = starting_wallet_lamports, 0, 0
    active, accepted, blocked, ledger = [], [], [], []
    for trade in ordered:
        entry_slot = as_int(trade.get("entry_fill_slot"))
        active = [p for p in active if p["exit_slot"] is None or (entry_slot is not None and p["exit_slot"] >= entry_slot)]
        if entry_slot is None:
            blocked.append({**trade, "wallet_block_reason": "missing_entry_slot"}); continue
        if len(active) >= max_positions:
            blocked.append({**trade, "wallet_block_reason": "position_capacity"}); continue
        entry_cost = stake_lamports + network_fee_lamports * (1 + trade.get("entry_failed_attempts", 0))
        if cash < entry_cost:
            blocked.append({**trade, "wallet_block_reason": "insufficient_free_sol"}); continue
        cash -= entry_cost
        exit_slot = as_int(trade.get("exit_fill_slot")) if trade.get("status") == "resolved" else None
        if trade.get("status") == "resolved":
            proceeds = as_int(trade.get("sol_proceeds_lamports"))
            exit_cost = network_fee_lamports * (1 + trade.get("exit_failed_attempts", 0))
            if proceeds is None or proceeds < exit_cost: raise ValueError("invalid resolved proceeds")
            cash += proceeds - exit_cost
            pnl = proceeds - exit_cost - entry_cost
            realized += pnl
            locked_now = 0
        else:
            proceeds, pnl, locked_now = None, None, stake_lamports
            locked += stake_lamports
        active.append({"exit_slot": exit_slot})
        accepted.append(trade)
        ledger.append({"mint": trade.get("mint"), "status": trade.get("status"), "entry_slot": entry_slot, "exit_slot": exit_slot, "entry_cost_lamports": entry_cost, "exit_proceeds_lamports": proceeds, "net_pnl_lamports": pnl, "locked_stake_lamports": locked_now, "free_wallet_after_lamports": cash})
    summary = _summarize(accepted)
    summary.update({"accepted": len(accepted), "wallet_blocked": len(blocked), "starting_wallet_sol": starting_wallet_lamports/LAMPORTS, "stake_sol": stake_lamports/LAMPORTS, "max_positions": max_positions, "realized_pnl_sol": realized/LAMPORTS, "ending_free_sol": cash/LAMPORTS, "unresolved_stake_locked_sol": locked/LAMPORTS, "conservative_equity_at_cost_sol": (cash+locked)/LAMPORTS, "ledger": ledger})
    return summary, blocked


def run(decisions, states, thresholds, starting_wallet_lamports, stake_lamports, network_fee_lamports, slippage_bps, entry_delay_events, exit_delay_events, max_positions):
    candidates, decision_map, state_map = load_position_zero(decisions, states)
    results=[]
    for threshold in thresholds:
        selected=[d for d in candidates if pressure_ratio(d) is not None and pressure_ratio(d)>threshold]
        selected.sort(key=lambda d: (as_int(d.get("as_of_slot")) if as_int(d.get("as_of_slot")) is not None else 2**63-1, d.get("mint", "")))
        trades=[replay_one(d, decision_map, state_map, entry_delay_events=entry_delay_events, exit_delay_events=exit_delay_events, entry_failed_attempts=0, exit_failed_attempts=0, slippage_bps=slippage_bps, stake_lamports=stake_lamports, network_fee_entry_lamports=network_fee_lamports, network_fee_exit_lamports=network_fee_lamports, max_hold_events=0, signal_position=0) for d in selected]
        summary, blocked=wallet_replay(trades, starting_wallet_lamports, stake_lamports, network_fee_lamports, max_positions)
        summary.update({"threshold":threshold,"signal_candidates":len(selected),"blocked_details":blocked})
        results.append(summary)
    return {"schema_version":"predictive-wallet-portfolio-replay-v1","position_zero_components":len(candidates),"assumptions":{"starting_wallet_sol":starting_wallet_lamports/LAMPORTS,"stake_sol":stake_lamports/LAMPORTS,"network_fee_lamports_per_attempt_per_side":network_fee_lamports,"slippage_bps_each_side":slippage_bps,"entry_delay_events":entry_delay_events,"exit_delay_events":exit_delay_events,"max_positions":max_positions,"unresolved_inventory":"stake locked at cost; no fabricated mark-to-market","quote":"constant-product reserve reconstruction, not signed fills"},"threshold_results":results}


def main():
    p=argparse.ArgumentParser(); p.add_argument("--decisions",required=True,type=Path); p.add_argument("--states",required=True,type=Path); p.add_argument("--output",required=True,type=Path)
    p.add_argument("--thresholds",default="0.005,0.01,0.02,0.05,0.10"); p.add_argument("--starting-wallet-lamports",type=int,default=100_000_000); p.add_argument("--stake-lamports",type=int,default=15_000_000); p.add_argument("--network-fee-lamports",type=int,default=65_000); p.add_argument("--slippage-bps",type=int,default=100); p.add_argument("--entry-delay-events",type=int,default=1); p.add_argument("--exit-delay-events",type=int,default=0); p.add_argument("--max-positions",type=int,default=1); a=p.parse_args()
    result=run(a.decisions,a.states,tuple(float(x) for x in a.thresholds.split(",")),a.starting_wallet_lamports,a.stake_lamports,a.network_fee_lamports,a.slippage_bps,a.entry_delay_events,a.exit_delay_events,a.max_positions)
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps([{"threshold":x["threshold"],"signals":x["signal_candidates"],"accepted":x["accepted"],"wins":x["wins"],"losses":x["losses"],"ending_free_sol":x["ending_free_sol"],"locked_sol":x["unresolved_stake_locked_sol"]} for x in result["threshold_results"]],indent=2))

if __name__=="__main__": main()
