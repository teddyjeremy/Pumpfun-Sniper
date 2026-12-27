#!/usr/bin/env python3
"""Audit fixed network-fee distortion in dynamic-exit replay trade outcomes.

The replay's net return subtracts two fixed network fees from exit proceeds.
Adding that fee share back isolates the return after curve/protocol fees and
modeled slippage but before the fixed network fee; it is not a pure spot-price
return and does not remove other execution costs.
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path


def percentile(values, p):
    values = sorted(float(v) for v in values)
    if not values:
        return None
    index = (len(values) - 1) * p
    lo = math.floor(index)
    hi = math.ceil(index)
    if lo == hi:
        return values[lo]
    return values[lo] + (values[hi] - values[lo]) * (index - lo)


def mean(values):
    return sum(values) / len(values) if values else None


def median(values):
    return percentile(values, 0.5)


def pearson(xs, ys):
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    mx, my = mean(xs), mean(ys)
    dx = [x - mx for x in xs]
    dy = [y - my for y in ys]
    denom = math.sqrt(sum(v * v for v in dx) * sum(v * v for v in dy))
    return None if denom == 0 else sum(a * b for a, b in zip(dx, dy)) / denom


def audit_payload(payload, policy="adaptive_combined_v3", network_fee_lamports=65_000):
    if network_fee_lamports < 0:
        raise ValueError("network fee must be non-negative")
    try:
        trades = payload["policies"][policy]["trades"]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"policy not found or malformed: {policy}") from exc

    rows = []
    for trade in trades:
        stake = int(trade.get("stake_lamports") or trade.get("actual_stake_lamports") or 0)
        if stake <= 0:
            raise ValueError("every audited trade must have a positive stake_lamports")
        fee_share = 2.0 * network_fee_lamports / stake * 100.0
        exit_net = trade.get("exit_net_pct")
        trigger = trade.get("trigger") or {}
        trigger_net = trigger.get("trigger_net_pct")
        gap = trade.get("trigger_to_fill_gap_pct_points")
        history = trade.get("adaptive_state_history") or []
        trigger_state = history[-1] if history else {}
        history_gross_crossings = {}
        for threshold in (-5.0, -8.0, -10.0):
            history_gross_crossings[str(int(threshold))] = any(
                state.get("net_pct") is not None
                and float(state["net_pct"]) + fee_share <= threshold
                for state in (trade.get("adaptive_state_history") or [])
            )
        gross_trigger = (
            float(trigger_net) + fee_share if trigger_net is not None else None
        )
        rows.append({
            "reason": trade.get("reason", "unknown"),
            "status": trade.get("status", "unknown"),
            "stake_lamports": stake,
            "fixed_network_fee_share_pct": fee_share,
            "exit_net_pct": exit_net,
            "exit_before_fixed_network_fee_pct": (
                float(exit_net) + fee_share if exit_net is not None else None
            ),
            "trigger_net_pct": trigger_net,
            "trigger_before_fixed_network_fee_pct": gross_trigger,
            "history_gross_stop_crossings": history_gross_crossings,
            "trigger_to_fill_gap_pct_points": gap,
            "trigger_external_flow_net_lamports_last_5": trigger_state.get("external_flow_net_lamports_last_5"),
            "trigger_external_sell_count_last_5": trigger_state.get("external_sell_count_last_5"),
            "trigger_exit_impact_ratio_precise": trigger_state.get("exit_impact_ratio_precise"),
            "trigger_volatility_pct": trigger_state.get("volatility_pct"),
        })

    def vals(key):
        return [float(r[key]) for r in rows if r[key] is not None]

    by_reason = defaultdict(list)
    for row in rows:
        by_reason[row["reason"]].append(row)

    reason_summary = {}
    for reason, group in sorted(by_reason.items()):
        net = [r["exit_net_pct"] for r in group if r["exit_net_pct"] is not None]
        adjusted = [r["exit_before_fixed_network_fee_pct"] for r in group
                    if r["exit_before_fixed_network_fee_pct"] is not None]
        gaps = [r["trigger_to_fill_gap_pct_points"] for r in group
                if r["trigger_to_fill_gap_pct_points"] is not None]
        flow = [r["trigger_external_flow_net_lamports_last_5"] for r in group
                if r["trigger_external_flow_net_lamports_last_5"] is not None]
        sells = [r["trigger_external_sell_count_last_5"] for r in group
                 if r["trigger_external_sell_count_last_5"] is not None]
        impact = [r["trigger_exit_impact_ratio_precise"] for r in group
                  if r["trigger_exit_impact_ratio_precise"] is not None]
        reason_summary[reason] = {
            "count": len(group),
            "mean_net_exit_pct": mean(net),
            "mean_exit_before_fixed_network_fee_pct": mean(adjusted),
            "median_trigger_to_fill_gap_pct_points": median(gaps),
            "negative_external_flow_count_at_trigger": sum(v <= 0 for v in flow),
            "two_or_more_external_sells_count_at_trigger": sum(v >= 2 for v in sells),
            "median_precise_exit_impact_ratio_at_trigger": median(impact),
        }

    fee_shares = vals("fixed_network_fee_share_pct")
    net_returns = vals("exit_net_pct")
    adjusted_returns = vals("exit_before_fixed_network_fee_pct")
    gaps = vals("trigger_to_fill_gap_pct_points")
    return {
        "policy": policy,
        "network_fee_lamports_per_side": network_fee_lamports,
        "round_trip_network_fee_lamports": 2 * network_fee_lamports,
        "trade_count": len(rows),
        "status_counts": {k: sum(r["status"] == k for r in rows)
                          for k in sorted({r["status"] for r in rows})},
        "reason_counts": {k: len(v) for k, v in sorted(by_reason.items())},
        "fixed_network_fee_share_pct": {
            "mean": mean(fee_shares), "median": median(fee_shares),
            "p90": percentile(fee_shares, 0.9), "max": max(fee_shares, default=None),
        },
        "net_exit_return_pct": {
            "mean": mean(net_returns), "median": median(net_returns),
            "p10": percentile(net_returns, 0.1), "min": min(net_returns, default=None),
        },
        "exit_return_before_fixed_network_fee_pct": {
            "mean": mean(adjusted_returns), "median": median(adjusted_returns),
            "p10": percentile(adjusted_returns, 0.1),
            "min": min(adjusted_returns, default=None),
        },
        "trigger_to_fill_gap_pct_points": {
            "mean": mean(gaps), "median": median(gaps),
            "p90": percentile(gaps, 0.9), "min": min(gaps, default=None),
            "max": max(gaps, default=None),
        },
        "fee_share_vs_net_return_pair_count": sum(
            row["exit_net_pct"] is not None for row in rows
        ),
        "fee_share_vs_net_return_pearson": pearson(
            [row["fixed_network_fee_share_pct"] for row in rows
             if row["exit_net_pct"] is not None],
            [float(row["exit_net_pct"]) for row in rows
             if row["exit_net_pct"] is not None],
        ),
        "fee_share_threshold_counts": {
            str(limit): sum(value > limit for value in fee_shares)
            for limit in (5, 10, 20, 50, 100)
        },
        "hard_loss_cap_fee_basis_diagnostic": {
            "warning": "Counts only whether the recorded pre-trigger history had crossed the hypothetical gross-return threshold by the original trigger; it does not simulate an alternative fill or later path.",
            "hard_loss_cap_trade_count": sum(r["reason"] == "hard_loss_cap" for r in rows),
            "gross_trigger_return_pct": {
                "mean": mean([r["trigger_before_fixed_network_fee_pct"] for r in rows
                              if r["reason"] == "hard_loss_cap" and r["trigger_before_fixed_network_fee_pct"] is not None]),
                "median": median([r["trigger_before_fixed_network_fee_pct"] for r in rows
                                  if r["reason"] == "hard_loss_cap" and r["trigger_before_fixed_network_fee_pct"] is not None]),
                "min": min([r["trigger_before_fixed_network_fee_pct"] for r in rows
                            if r["reason"] == "hard_loss_cap" and r["trigger_before_fixed_network_fee_pct"] is not None], default=None),
            },
            "history_crossed_gross_threshold_by_original_trigger": {
                str(int(threshold)): sum(
                    r["reason"] == "hard_loss_cap" and r["history_gross_stop_crossings"][str(int(threshold))]
                    for r in rows
                )
                for threshold in (-5.0, -8.0, -10.0)
            },
            "history_not_crossed_gross_threshold_by_original_trigger": {
                str(int(threshold)): sum(
                    r["reason"] == "hard_loss_cap" and not r["history_gross_stop_crossings"][str(int(threshold))]
                    for r in rows
                )
                for threshold in (-5.0, -8.0, -10.0)
            },
        },
        "by_exit_reason": reason_summary,
        "trades": rows,
        "interpretation": (
            "The adjusted return adds back only the modeled fixed network fee. "
            "It still includes modeled curve/protocol fees and slippage. "
            "This is a cost attribution audit, not a strategy performance uplift."
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--policy", default="adaptive_combined_v3")
    parser.add_argument("--network-fee-lamports", type=int, default=65_000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.loads(args.input.read_text())
    result = audit_payload(payload, args.policy, args.network_fee_lamports)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered)
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
