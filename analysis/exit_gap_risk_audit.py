#!/usr/bin/env python3
"""Audit stop-trigger gaps, unresolved exposure and size sensitivity from replay ZIPs."""
import argparse
import json
import math
import statistics
import zipfile
from pathlib import Path


def percentile(values, p):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p * len(ordered)) - 1)]


def policy_audit(document, policy):
    block = document["policies"][policy]
    trades = block["trades"]
    resolved = [t for t in trades if t.get("status") == "resolved"]
    unresolved = [t for t in trades if t.get("status") != "resolved"]
    gaps = [float(t["trigger_to_fill_gap_pct_points"]) for t in resolved
            if t.get("trigger_to_fill_gap_pct_points") is not None]
    trigger_levels = [float(t["trigger"]["trigger_net_pct"]) for t in resolved
                      if t.get("trigger")]
    exit_values = [float(t["exit_net_pct"]) for t in resolved
                   if t.get("exit_net_pct") is not None]
    stake_usd = [float(t.get("stake_lamports", 0)) / 1_000_000_000 * 58
                 for t in resolved]
    pnl_usd = [s * r / 100 for s, r in zip(stake_usd, exit_values)]
    reasons = {}
    for t in resolved:
        reason = t.get("reason", "unknown")
        reasons[reason] = reasons.get(reason, 0) + 1
    unresolved_reasons = {}
    for t in unresolved:
        reason = t.get("reason", "unknown")
        unresolved_reasons[reason] = unresolved_reasons.get(reason, 0) + 1
    exposure = block.get("portfolio_exposure", {})
    return {
        "entries": len(trades), "resolved": len(resolved), "unresolved": len(unresolved),
        "resolved_mean_net_pct": statistics.mean(exit_values) if exit_values else None,
        "worst_resolved_net_pct": min(exit_values) if exit_values else None,
        "worst_resolved_loss_usd": min(pnl_usd) if pnl_usd else None,
        "trigger_to_fill_gap": {
            "n": len(gaps), "median_pct_points": statistics.median(gaps) if gaps else None,
            "p10_pct_points": percentile(gaps, 0.10),
            "worst_pct_points": min(gaps) if gaps else None,
            "gaps_worse_than_5pp": sum(g < -5 for g in gaps),
        },
        "trigger_net_pct_median": statistics.median(trigger_levels) if trigger_levels else None,
        "exit_reasons": reasons, "unresolved_reasons": unresolved_reasons,
        "peak_concurrent_positions": exposure.get("peak_concurrent_positions"),
        "peak_committed_stake_usd": exposure.get("peak_committed_stake_usd"),
        "terminal_unresolved_stake_usd": exposure.get("terminal_unresolved_stake_usd"),
        "realized_net_pnl_usd": exposure.get("realized_net_pnl_usd"),
        "mark_to_market_drawdown_estimate_usd": exposure.get("max_mark_to_market_drawdown_estimate_usd"),
    }


def read_zip(path):
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        main_name = "dynamic-exit-results-100bps.json"
        if main_name not in names:
            raise ValueError(f"{path}: missing {main_name}")
        main = json.loads(archive.read(main_name))
        sizes = {}
        for name in sorted(n for n in names if n.startswith("dynamic-exit-size-") and n.endswith("-100bps.json")):
            sizes[name] = json.loads(archive.read(name))
        depth = {}
        for name in sorted(n for n in names if n.startswith("dynamic-exit-depthcap-") and n.endswith("-100bps.json")):
            depth[name] = json.loads(archive.read(name))
    return main, sizes, depth


def build_report(session4_zip, session5_zip):
    output = {"slippage_bps_each_side": 100, "sol_usd_conversion": 58,
              "sessions": {}, "pooled": {}}
    for label, path in (("session4", session4_zip), ("session5", session5_zip)):
        main, sizes, depth = read_zip(path)
        output["sessions"][label] = {
            "fixed_8_5": policy_audit(main, "fixed_8_5"),
            "legacy_trailing": policy_audit(main, "trailing"),
            "adaptive_trailing_v2": policy_audit(main, "adaptive_trailing_stop_v2"),
            "fixed_stake_grid": {
                name: policy_audit(doc, "adaptive_trailing_stop_v2")
                for name, doc in sizes.items()
            },
            "depth_cap_grid": {
                name: policy_audit(doc, "adaptive_trailing_stop_v2")
                for name, doc in depth.items()
            },
        }
    for policy in ("fixed_8_5", "legacy_trailing", "adaptive_trailing_v2"):
        key = {"fixed_8_5":"fixed_8_5", "legacy_trailing":"trailing",
               "adaptive_trailing_v2":"adaptive_trailing_stop_v2"}[policy]
        sessions = [output["sessions"][s][key] for s in ("session4", "session5")]
        n = sum(x["resolved"] for x in sessions)
        means = [x["resolved_mean_net_pct"] * x["resolved"] for x in sessions
                 if x["resolved"] and x["resolved_mean_net_pct"] is not None]
        output["pooled"][policy] = {
            "resolved": n, "unresolved": sum(x["unresolved"] for x in sessions),
            "resolved_mean_net_pct": sum(means) / n if n else None,
            "worst_resolved_net_pct": min(x["worst_resolved_net_pct"] for x in sessions
                                          if x["worst_resolved_net_pct"] is not None),
        }
    output["interpretation_limits"] = [
        "resolved means exclude unresolved entries and are not whole-cohort expectancy",
        "trigger-to-fill gap is measured from trigger-state quote to next eligible successor fill",
        "a stop can already be breached by the time an observed event supplies a valid decision state",
        "USD conversion uses the replay's 58 USD/SOL assumption",
        "mark-to-market drawdown and unresolved stakes inherit stale-mark limitations",
    ]
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session4-zip", required=True)
    parser.add_argument("--session5-zip", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = build_report(args.session4_zip, args.session5_zip)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["pooled"], indent=2))


if __name__ == "__main__":
    main()
