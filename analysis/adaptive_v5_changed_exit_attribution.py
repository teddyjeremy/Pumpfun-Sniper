#!/usr/bin/env python3
"""Attribute changed v3/v5 exits in the independent per-entry shadow replay."""
import argparse
import json
from collections import Counter
from pathlib import Path


def state_at_trigger(trade):
    history = trade.get("adaptive_state_history") or []
    return history[-1] if history else {}


def reason_family(reason):
    value = str(reason or "")
    if "hard_loss_cap" in value:
        return "hard_loss_cap"
    if "trailing" in value:
        return "trailing"
    if "protective" in value:
        return "protective"
    if "flow" in value:
        return "flow"
    return "other"


def pair_row(v3, v5):
    a, b = state_at_trigger(v3), state_at_trigger(v5)
    t3, t5 = v3.get("trigger") or {}, v5.get("trigger") or {}
    delta = None
    if v3.get("status") == "resolved" and v5.get("status") == "resolved":
        delta = float(v5["exit_net_pct"]) - float(v3["exit_net_pct"])
    return {
        "mint": v3["mint"],
        "entry_source_line": v3["entry_source_line"],
        "entry_slot": v3["entry_slot"],
        "v3_status": v3.get("status"), "v5_status": v5.get("status"),
        "v3_reason": v3.get("reason"), "v5_reason": v5.get("reason"),
        "v3_reason_family": reason_family(v3.get("reason")),
        "v5_reason_family": reason_family(v5.get("reason")),
        "v3_trigger_index": t3.get("trigger_index"),
        "v5_trigger_index": t5.get("trigger_index"),
        "trigger_index_delta_v5_minus_v3": (
            int(t5["trigger_index"]) - int(t3["trigger_index"])
            if t3.get("trigger_index") is not None and t5.get("trigger_index") is not None else None),
        "v3_trigger_slot": t3.get("trigger_slot"),
        "v5_trigger_slot": t5.get("trigger_slot"),
        "v3_trigger_net_pct": t3.get("trigger_net_pct"),
        "v5_trigger_net_pct": t5.get("trigger_net_pct"),
        "v5_trigger_risk_pct": t5.get("trigger_risk_pct"),
        "v5_fixed_fee_share_pct": t5.get("fixed_network_fee_share_pct"),
        "v3_exit_slot": v3.get("exit_slot"), "v5_exit_slot": v5.get("exit_slot"),
        "v3_exit_net_pct": v3.get("exit_net_pct"), "v5_exit_net_pct": v5.get("exit_net_pct"),
        "paired_exit_return_delta_v5_minus_v3_pp": delta,
        "v3_trigger_to_fill_gap_pp": v3.get("trigger_to_fill_gap_pct_points"),
        "v5_trigger_to_fill_gap_pp": v5.get("trigger_to_fill_gap_pct_points"),
        "v3_protective_boundary_pct": a.get("protective_boundary_pct"),
        "v5_protective_boundary_pct": b.get("protective_boundary_pct"),
        "v3_trailing_boundary_pct": a.get("trailing_boundary_pct"),
        "v5_trailing_boundary_pct": b.get("trailing_boundary_pct"),
        "v3_volatility_pct": a.get("volatility_pct"),
        "v5_volatility_pct": b.get("volatility_pct"),
        "v3_flow_net_lamports": a.get("external_flow_net_lamports_last_5"),
        "v5_flow_net_lamports": b.get("external_flow_net_lamports_last_5"),
        "v3_flow_sells": a.get("external_sell_count_last_5"),
        "v5_flow_sells": b.get("external_sell_count_last_5"),
        "v3_exit_impact_ratio": a.get("exit_impact_ratio_precise"),
        "v5_exit_impact_ratio": b.get("exit_impact_ratio_precise"),
        "v3_peak_pct": a.get("peak_net_pct"),
        "v5_peak_risk_pct": b.get("peak_net_pct"),
    }


def build_attribution(payload):
    v3 = {(t["mint"], t["entry_source_line"]): t
          for t in payload["policies"]["adaptive_combined_v3"]["trades"]}
    v5 = {(t["mint"], t["entry_source_line"]): t
          for t in payload["policies"]["adaptive_combined_v5_fee_independent"]["trades"]}
    rows = [pair_row(v3[k], v5[k]) for k in sorted(set(v3) & set(v5))]
    changed = [
        r for r in rows
        if r["v3_status"] != r["v5_status"]
        or (r["paired_exit_return_delta_v5_minus_v3_pp"] is not None
            and abs(r["paired_exit_return_delta_v5_minus_v3_pp"]) > 1e-9)
    ]
    paired = [r for r in rows if r["paired_exit_return_delta_v5_minus_v3_pp"] is not None]
    trigger_pairs = [r for r in rows if r["trigger_index_delta_v5_minus_v3"] is not None]
    deltas = [r["paired_exit_return_delta_v5_minus_v3_pp"] for r in paired]
    import statistics
    reason_pairs = Counter((r["v3_reason"], r["v5_reason"]) for r in changed)
    trigger_deltas = [r["trigger_index_delta_v5_minus_v3"] for r in trigger_pairs]
    changed_joint = [r for r in changed if r["paired_exit_return_delta_v5_minus_v3_pp"] is not None]

    def flow_flag(row, prefix):
        net, sells = row.get(f"{prefix}_flow_net_lamports"), row.get(f"{prefix}_flow_sells")
        if net is None or sells is None:
            return None
        return int(net) <= 0 and int(sells) >= 2

    flow_transitions = Counter((flow_flag(r, "v3"), flow_flag(r, "v5")) for r in changed_joint)
    sell_deltas = [
        int(r["v5_flow_sells"]) - int(r["v3_flow_sells"])
        for r in changed_joint
        if r.get("v3_flow_sells") is not None and r.get("v5_flow_sells") is not None
    ]
    sign_transitions = Counter((
        int(r["v3_flow_net_lamports"]) <= 0,
        int(r["v5_flow_net_lamports"]) <= 0
    ) for r in changed_joint
      if r.get("v3_flow_net_lamports") is not None and r.get("v5_flow_net_lamports") is not None)
    return {
        "metadata": {
            "research_only": True,
            "source": "independent per-entry shadow replay",
            "changed_definition": "status differs or both resolved and net exit returns differ by more than 1e-9 percentage points",
            "positive_delta_means": "v5 produced a higher realized net return than v3 for that matched entry",
            "limitations": [
                "at-trigger states are the last recorded adaptive state for each policy, not necessarily the same chain event",
                "flow/impact/volatility differences can arise because policies trigger at different chain states",
                "this is attribution of observed replay differences, not causal inference",
            ],
        },
        "summary": {
            "matched_candidates": len(rows),
            "changed_candidates": len(changed),
            "changed_reason_pairs": {f"{a} -> {b}": n for (a, b), n in sorted(reason_pairs.items())},
            "jointly_resolved_pairs": len(paired),
            "paired_exit_return_delta_mean_pp": statistics.mean(deltas) if deltas else None,
            "paired_exit_return_delta_median_pp": statistics.median(deltas) if deltas else None,
            "v5_better_count": sum(x > 1e-9 for x in deltas),
            "v5_worse_count": sum(x < -1e-9 for x in deltas),
            "identical_exit_return_count": sum(abs(x) <= 1e-9 for x in deltas),
            "both_triggered_pairs": len(trigger_pairs),
            "v5_triggered_later_count": sum(x > 0 for x in trigger_deltas),
            "same_trigger_index_count": sum(x == 0 for x in trigger_deltas),
            "v5_triggered_earlier_count": sum(x < 0 for x in trigger_deltas),
            "trigger_index_delta_median": statistics.median(trigger_deltas) if trigger_deltas else None,
            "changed_joint_resolved_pairs": len(changed_joint),
            "rolling_flow_condition_transitions_v3_to_v5": {
                f"{a} -> {b}": n for (a, b), n in sorted(flow_transitions.items(), key=lambda item: str(item[0]))
            },
            "changed_pairs_flow_condition_entered_count": flow_transitions[(False, True)],
            "changed_pairs_flow_condition_left_count": flow_transitions[(True, False)],
            "changed_pairs_external_sell_count_delta": {
                "median": statistics.median(sell_deltas) if sell_deltas else None,
                "increased": sum(x > 0 for x in sell_deltas),
                "unchanged": sum(x == 0 for x in sell_deltas),
                "decreased": sum(x < 0 for x in sell_deltas),
            },
            "changed_pairs_external_flow_sign_transitions_v3_to_v5": {
                f"{a} -> {b}": n for (a, b), n in sorted(sign_transitions.items())
            },
            "changed_pairs_trigger_impact_ratio_median": {
                "v3": statistics.median([r["v3_exit_impact_ratio"] for r in changed_joint if r.get("v3_exit_impact_ratio") is not None]) if any(r.get("v3_exit_impact_ratio") is not None for r in changed_joint) else None,
                "v5": statistics.median([r["v5_exit_impact_ratio"] for r in changed_joint if r.get("v5_exit_impact_ratio") is not None]) if any(r.get("v5_exit_impact_ratio") is not None for r in changed_joint) else None,
            },
            "changed_pairs_trigger_volatility_median_pct": {
                "v3": statistics.median([r["v3_volatility_pct"] for r in changed_joint if r.get("v3_volatility_pct") is not None]) if any(r.get("v3_volatility_pct") is not None for r in changed_joint) else None,
                "v5": statistics.median([r["v5_volatility_pct"] for r in changed_joint if r.get("v5_volatility_pct") is not None]) if any(r.get("v5_volatility_pct") is not None for r in changed_joint) else None,
            },
        },
        "changed_pairs": changed,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shadow", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    payload = json.loads(Path(args.shadow).read_text())
    result = build_attribution(payload)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
