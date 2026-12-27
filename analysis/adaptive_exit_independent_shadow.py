#!/usr/bin/env python3
"""Per-entry shadow replay isolating exit policy from portfolio slot capacity.

Every eligible candidate receives the same initial per-position risk slice
under both policies. No positions are blocked by concurrent slots and losses
do not recycle or shrink later entry slices. This is not a portfolio backtest.
"""
import argparse
import importlib.util
import json
import statistics
from pathlib import Path

DYNAMIC_PATH = Path(__file__).with_name("dynamic-exit-replay.py")
SPEC = importlib.util.spec_from_file_location("dynamic_exit_replay", DYNAMIC_PATH)
DYN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DYN)


def run_shadow(args):
    entries, coverage = DYN.build_entries(
        args.trade_events, args.reserve_chains, args.stake_usd, args.sol_usd,
        args.fee_bps, args.slippage_bps, args.screen_mode, args.fee_mode,
        "session_risk_budget", args.max_exit_impact_bps, args.account_equity_usd,
        args.risk_budget_pct, args.stress_loss_pct, args.max_open_positions,
        args.network_fee_lamports, None)
    policies = {}
    for policy in ("adaptive_combined_v3", "adaptive_combined_v5_fee_independent", "adaptive_combined_v6_launch_creator_aware"):
        trades = []
        results = []
        for entry in entries:
            position = dict(entry)
            position["exit_horizon_ms"] = args.exit_horizon_ms
            result = DYN.execute_policy(
                position, policy, args.network_fee_lamports, args.fee_bps,
                args.slippage_bps, args.fee_mode, args.hard_loss_cap_pct,
                args.exit_delay_states)
            result["actual_stake_lamports"] = entry["stake"]
            results.append(result)
            trades.append({
                "mint": entry["mint"],
                "chain_id": entry["chain_id"],
                "entry_source_line": entry["entry"]["_line"],
                "entry_slot": entry["entry"]["_slot"],
                "entry_ms": entry["entry"]["_ms"],
                "stake_lamports": entry["stake"],
                "tokens": entry["tokens"],
                "entry_fee_bps": entry["entry_fee_bps"],
                "entry_exit_impact_bps": entry["entry_exit_impact_bps"],
                "entry_exit_impact_bps_precise": entry["entry_exit_impact_bps_precise"],
                **{k: v for k, v in result.items() if k != "mark_history"},
            })
        policies[policy] = {
            "summary": DYN.summarize(results),
            "trade_count": len(trades),
            "stake_lamports": {
                "min": min((t["stake_lamports"] for t in trades), default=0),
                "median": statistics.median([t["stake_lamports"] for t in trades]) if trades else 0,
                "max": max((t["stake_lamports"] for t in trades), default=0),
            },
            "fixed_round_trip_fee_share_pct": {
                "min": min((2 * args.network_fee_lamports / t["stake_lamports"] * 100 for t in trades), default=None),
                "median": statistics.median([2 * args.network_fee_lamports / t["stake_lamports"] * 100 for t in trades]) if trades else None,
                "max": max((2 * args.network_fee_lamports / t["stake_lamports"] * 100 for t in trades), default=None),
            },
            "trades": trades,
        }
    by_policy = {
        name: {(t["mint"], t["entry_source_line"]): t for t in item["trades"]}
        for name, item in policies.items()
    }
    v3, v5 = by_policy["adaptive_combined_v3"], by_policy["adaptive_combined_v5_fee_independent"]
    matched = []
    for key in sorted(set(v3) & set(v5)):
        a, b = v3[key], v5[key]
        matched.append({
            "mint": key[0], "entry_source_line": key[1], "entry_slot": a["entry_slot"],
            "v3_status": a["status"], "v5_status": b["status"],
            "v3_reason": a["reason"], "v5_reason": b["reason"],
            "v3_trigger_slot": (a.get("trigger") or {}).get("trigger_slot"),
            "v5_trigger_slot": (b.get("trigger") or {}).get("trigger_slot"),
            "v3_exit_slot": a.get("exit_slot"), "v5_exit_slot": b.get("exit_slot"),
            "v3_exit_net_pct": a.get("exit_net_pct"), "v5_exit_net_pct": b.get("exit_net_pct"),
            "v3_trigger_to_fill_gap_pct_points": a.get("trigger_to_fill_gap_pct_points"),
            "v5_trigger_to_fill_gap_pct_points": b.get("trigger_to_fill_gap_pct_points"),
        })
    v5, v6 = by_policy["adaptive_combined_v5_fee_independent"], by_policy["adaptive_combined_v6_launch_creator_aware"]
    matched_v5_v6 = []
    for key in sorted(set(v5) & set(v6)):
        a, b = v5[key], v6[key]
        matched_v5_v6.append({
            "mint": key[0], "entry_source_line": key[1], "entry_slot": a["entry_slot"],
            "v5_status": a["status"], "v6_status": b["status"],
            "v5_reason": a["reason"], "v6_reason": b["reason"],
            "v5_trigger_slot": (a.get("trigger") or {}).get("trigger_slot"),
            "v6_trigger_slot": (b.get("trigger") or {}).get("trigger_slot"),
            "v5_exit_slot": a.get("exit_slot"), "v6_exit_slot": b.get("exit_slot"),
            "v5_exit_net_pct": a.get("exit_net_pct"), "v6_exit_net_pct": b.get("exit_net_pct"),
            "v5_trigger_to_fill_gap_pct_points": a.get("trigger_to_fill_gap_pct_points"),
            "v6_trigger_to_fill_gap_pct_points": b.get("trigger_to_fill_gap_pct_points"),
        })
    return {
        "metadata": {
            "research_only": True,
            "purpose": "isolate per-entry exit mechanics from portfolio slot blocking",
            "entry_sizing": "same initial per-position risk slice and depth cap for every candidate under both policies",
            "portfolio_constraints": "none; all candidates are replayed independently; concurrent positions and cumulative loss recycling are intentionally not simulated",
            "fee_mode": args.fee_mode,
            "network_fee_lamports_per_side": args.network_fee_lamports,
            "slippage_bps_each_side": args.slippage_bps,
            "max_open_positions_used_only_for_initial_risk_slice": args.max_open_positions,
            "account_equity_usd": args.account_equity_usd,
            "risk_budget_pct": args.risk_budget_pct,
            "stress_loss_pct": args.stress_loss_pct,
            "exit_horizon_ms": args.exit_horizon_ms,
            "limitations": [
                "shadow results are not deployable portfolio outcomes and may overlap in time",
                "no cumulative session-loss reduction or slot-cap abstentions are applied",
                "unresolved positions remain unresolved, not flat",
                "constant-product reserve quote approximation and identity/fee-data limitations remain",
            ],
        },
        "coverage": coverage,
        "policies": policies,
        "matched_entries": {"count": len(matched), "rows": matched},
        "matched_v5_v6_entries": {"count": len(matched_v5_v6), "rows": matched_v5_v6},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--reserve-chains", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--stake-usd", type=float, default=5.0)
    parser.add_argument("--sol-usd", type=float, default=58.0)
    parser.add_argument("--network-fee-lamports", type=int, default=65000)
    parser.add_argument("--fee-bps", type=int, default=95)
    parser.add_argument("--fee-mode", choices=("fixed", "event"), default="event")
    parser.add_argument("--slippage-bps", type=int, default=100)
    parser.add_argument("--screen-mode", choices=("frozen", "all"), default="all")
    parser.add_argument("--account-equity-usd", type=float, default=1000.0)
    parser.add_argument("--risk-budget-pct", type=float, default=0.1)
    parser.add_argument("--stress-loss-pct", type=float, default=100.0)
    parser.add_argument("--max-exit-impact-bps", type=int, default=20)
    parser.add_argument("--max-open-positions", type=int, default=3)
    parser.add_argument("--exit-horizon-ms", type=int, default=0)
    parser.add_argument("--hard-loss-cap-pct", type=float, default=8.0)
    parser.add_argument("--exit-delay-states", type=int, default=0)
    args = parser.parse_args()
    result = run_shadow(args)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({
        name: {"summary": item["summary"], "stake_lamports": item["stake_lamports"],
               "fixed_round_trip_fee_share_pct": item["fixed_round_trip_fee_share_pct"]}
        for name, item in result["policies"].items()
    }, indent=2))


if __name__ == "__main__":
    main()
