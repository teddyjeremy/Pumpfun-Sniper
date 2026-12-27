#!/usr/bin/env python3
"""Matched v3/v5 trigger, successor-fill and portfolio-occupancy audit."""
import argparse
import importlib.util
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

BASE_PATH = Path(__file__).with_name("strict-chain-curve-replay.py")
SPEC = importlib.util.spec_from_file_location("strict_chain_curve_replay", BASE_PATH)
BASE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BASE)


def median(values):
    clean = [float(v) for v in values if v is not None]
    return statistics.median(clean) if clean else None


def load_chain_maps(path):
    by_line = {}
    for _, component in BASE.read_jsonl(path):
        if component.get("status") != "linear":
            continue
        events = component.get("events") or []
        for index, event in enumerate(events):
            by_line[int(event["input_line"])] = (component["component_id"], index, events)
    return by_line


def event_flow(events, raw_by_line):
    net, sells = 0, 0
    for event in events[-5:]:
        raw = raw_by_line.get(int(event.get("input_line", -1)))
        if not raw:
            continue
        user, creator = raw.get("user"), raw.get("creator")
        if not user or user == creator:
            continue
        try:
            amount = int(raw.get("sol_amount", 0))
        except (TypeError, ValueError):
            continue
        if raw.get("is_buy"):
            net += amount
        else:
            net -= amount
            sells += 1
    return net, sells


def quote_state(tokens, stake, event, network_fee, slippage_bps, fee_mode, fixed_fee_bps):
    post = event.get("post_state")
    if not post:
        return None
    fee = fixed_fee_bps if fee_mode == "fixed" else BASE.event_fee_bps(event)
    if fee is None:
        return None
    proceeds = BASE.sell_lamports(tokens, int(post[0]), int(post[1]), fee, slippage_bps)
    if proceeds is None:
        return None
    return (proceeds - 2 * network_fee) / stake * 100.0 - 100.0


def trade_details(trade, raw_by_line, chain_maps, metadata, session_end_slot):
    line = int(trade["entry_source_line"])
    raw = raw_by_line.get(line)
    chain_info = chain_maps.get(line)
    trigger = trade.get("trigger") or {}
    history = trade.get("adaptive_state_history") or []
    state = history[-1] if history else {}
    stake = int(trade.get("stake_lamports") or 0)
    if raw is None or chain_info is None or stake <= 0:
        return {"data_quality": "missing_entry_raw_chain_or_stake"}
    component_id, entry_pos, chain = chain_info
    tokens = BASE.buy_tokens(stake, *raw["_post"], int(trade["entry_fee_bps"]),
                             int(metadata["slippage_bps_each_side"]))
    if not tokens:
        return {"data_quality": "entry_quote_failed"}
    trigger_index = trigger.get("trigger_index")
    trigger_event = None
    successor = None
    trigger_net_recalc = None
    successor_net_recalc = None
    trigger_flow_net = trigger_sells = None
    trigger_impact_ratio = None
    if trigger_index is not None and 0 <= int(trigger_index) < len(chain):
        trigger_index = int(trigger_index)
        trigger_event = chain[trigger_index]
        trigger_net_recalc = quote_state(
            tokens, stake, trigger_event, int(metadata["network_fee_lamports"]),
            int(metadata["slippage_bps_each_side"]), metadata["fee_mode"],
            int(trade["entry_fee_bps"]))
        trigger_flow_net, trigger_sells = event_flow(\n            chain[max(entry_pos + 1, trigger_index - 4):trigger_index + 1], raw_by_line)
        post = trigger_event.get("post_state")
        if post:
            impact = (tokens * 10_000.0) / (int(post[1]) + tokens)
            entry_impact = (tokens * 10_000.0) / (int(raw["_post"][1]) + tokens)
            trigger_impact_ratio = impact / entry_impact if entry_impact else None
        for event in chain[trigger_index + 1:]:
            slot = int(event.get("slot", -1))
            if slot < int(trigger.get("trigger_slot", -1)):
                continue
            value = quote_state(
                tokens, stake, event, int(metadata["network_fee_lamports"]),
                int(metadata["slippage_bps_each_side"]), metadata["fee_mode"],
                int(trade["entry_fee_bps"]))
            if value is not None:
                successor = event
                successor_net_recalc = value
                break
    entry_slot = int(trade["entry_slot"])
    trigger_slot = trigger.get("trigger_slot")
    exit_slot = trade.get("exit_slot")
    last_observed_slot = trade.get("last_observed_slot")
    status = trade.get("status")
    age_slot = (int(exit_slot) - entry_slot if exit_slot is not None else
                int(last_observed_slot) - entry_slot if last_observed_slot is not None else None)
    return {
        "data_quality": "ok",
        "mint": trade["mint"], "entry_source_line": line,
        "entry_slot": entry_slot, "entry_ms": trade.get("entry_ms"),
        "stake_lamports": stake, "tokens": tokens, "status": status,
        "reason": trade.get("reason"),
        "trigger_slot": trigger_slot, "trigger_ms": trigger.get("trigger_ms"),
        "trigger_index": trigger_index,
        "trigger_net_pct": trigger.get("trigger_net_pct"),
        "trigger_risk_pct": trigger.get("trigger_risk_pct"),
        "fixed_network_fee_share_pct": trigger.get("fixed_network_fee_share_pct"),
        "trigger_boundary_pct": state.get("protective_boundary_pct"),
        "trigger_trailing_boundary_pct": state.get("trailing_boundary_pct"),
        "trigger_volatility_pct": state.get("volatility_pct"),
        "trigger_external_flow_net_lamports_last_5": state.get("external_flow_net_lamports_last_5", trigger_flow_net),
        "trigger_external_sell_count_last_5": state.get("external_sell_count_last_5", trigger_sells),
        "trigger_exit_impact_ratio_precise": state.get("exit_impact_ratio_precise", trigger_impact_ratio),
        "trigger_net_recalculated_pct": trigger_net_recalc,
        "successor_slot": int(successor["slot"]) if successor else None,
        "successor_ms": successor.get("elapsed_ms") if successor else None,
        "successor_net_recalculated_pct": successor_net_recalc,
        "exit_slot": exit_slot, "exit_ms": trade.get("exit_ms"),
        "exit_net_pct": trade.get("exit_net_pct"),
        "trigger_to_fill_gap_pct_points": trade.get("trigger_to_fill_gap_pct_points"),
        "observed_later_states": trade.get("observed_later_states"),
        "last_observed_slot": last_observed_slot,
        "observed_age_slots": age_slot,
        "unresolved_age_to_session_end_slots": (
            int(session_end_slot) - entry_slot if status == "unresolved" else None),
        "holding_duration_ms": (
            int(trade["exit_ms"]) - int(trade["entry_ms"])
            if trade.get("exit_ms") is not None and trade.get("entry_ms") is not None else None),
        "trigger_to_fill_slots": (
            int(exit_slot) - int(trigger_slot)
            if exit_slot is not None and trigger_slot is not None else None),
        "component_id": component_id,
    }


def occupancy_audit(trades, max_open_positions):
    """Reproduce the replay's conservative same-slot batch reservation convention."""
    by_slot = defaultdict(list)
    for row in trades:
        by_slot[int(row["entry_slot"])].append(row)
    active = []
    timeline = []
    capacity_blocked = []
    max_occupancy = 0
    for slot in sorted(by_slot):
        active = [p for p in active if p["exit_slot"] is None or p["exit_slot"] >= slot]
        batch = by_slot[slot]
        before = len(active)
        blocked = before + len(batch) > max_open_positions
        if blocked:
            capacity_blocked.extend(batch)
        else:
            for row in batch:
                if row.get("status") == "abstained":
                    continue
                active.append({"exit_slot": row.get("exit_slot")})
        max_occupancy = max(max_occupancy, before if blocked else len(active))
        timeline.append({
            "entry_slot": slot, "candidate_batch": len(batch),
            "active_before_batch": before, "capacity_blocked": blocked,
            "active_after_batch": before if blocked else len(active),
            "candidate_mints": [r["mint"] for r in batch],
        })
    return {
        "max_open_positions_configured": max_open_positions,
        "max_observed_open_positions": max_occupancy,
        "capacity_blocked_candidate_count": len(capacity_blocked),
        "capacity_blocked_candidates": [
            {"mint": r["mint"], "entry_source_line": r["entry_source_line"],
             "entry_slot": r["entry_slot"]} for r in capacity_blocked
        ],
        "occupancy_timeline": timeline,
    }


def summarize(rows):
    resolved = [r for r in rows if r.get("status") == "resolved"]
    triggered = [r for r in rows if r.get("trigger_slot") is not None]
    unresolved = [r for r in rows if r.get("status") == "unresolved"]
    return {
        "candidate_count": len(rows),
        "resolved": len(resolved), "unresolved": len(unresolved),
        "triggered": len(triggered),
        "exit_reason_counts": {
            reason: sum(r.get("reason") == reason for r in resolved)
            for reason in sorted({r.get("reason") for r in resolved})
        },
        "median_entry_to_exit_slots": median([r.get("observed_age_slots") for r in resolved]),
        "median_entry_to_exit_ms": median([r.get("holding_duration_ms") for r in resolved]),
        "median_trigger_to_fill_slots": median([r.get("trigger_to_fill_slots") for r in resolved]),
        "median_trigger_to_fill_gap_pct_points": median([r.get("trigger_to_fill_gap_pct_points") for r in resolved]),
        "median_trigger_risk_pct": median([r.get("trigger_risk_pct") for r in triggered]),
        "median_trigger_net_pct": median([r.get("trigger_net_pct") for r in triggered]),
        "unresolved_median_observed_age_slots": median([r.get("observed_age_slots") for r in unresolved]),
        "unresolved_median_age_to_session_end_slots": median([r.get("unresolved_age_to_session_end_slots") for r in unresolved]),
    }


def build_audit(payload, raw_path, chain_path, max_open_positions=3):
    metadata = payload["metadata"]
    raw_rows = BASE.load_raw(raw_path, exit_horizon_ms=0)
    raw_by_line = {int(row["_line"]): row for row in raw_rows}
    chain_maps = load_chain_maps(chain_path)
    session_end = int(payload["coverage"]["session_end_slot_from_all_linear_chains"])
    policies = {}
    for name in ("adaptive_combined_v3", "adaptive_combined_v5_fee_independent"):
        trades = payload["policies"][name]["trades"]
        details = [trade_details(t, raw_by_line, chain_maps, metadata, session_end) for t in trades]
        occupancy = occupancy_audit(details, max_open_positions)
        policies[name] = {
            "summary": summarize(details),
            "occupancy": occupancy,
            "trades": details,
        }
    v3 = {(r["mint"], r["entry_source_line"]): r for r in policies["adaptive_combined_v3"]["trades"]}
    v5 = {(r["mint"], r["entry_source_line"]): r for r in policies["adaptive_combined_v5_fee_independent"]["trades"]}
    matched = []
    for key in sorted(set(v3) & set(v5)):
        a, b = v3[key], v5[key]
        matched.append({
            "mint": key[0], "entry_source_line": key[1], "entry_slot": a["entry_slot"],
            "v3_status": a["status"], "v5_status": b["status"],
            "v3_reason": a["reason"], "v5_reason": b["reason"],
            "v3_trigger_slot": a["trigger_slot"], "v5_trigger_slot": b["trigger_slot"],
            "trigger_slot_delta_v5_minus_v3": (
                b["trigger_slot"] - a["trigger_slot"]
                if a["trigger_slot"] is not None and b["trigger_slot"] is not None else None),
            "v3_trigger_risk_pct": a["trigger_risk_pct"], "v5_trigger_risk_pct": b["trigger_risk_pct"],
            "v3_trigger_net_pct": a["trigger_net_pct"], "v5_trigger_net_pct": b["trigger_net_pct"],
            "v3_exit_slot": a["exit_slot"], "v5_exit_slot": b["exit_slot"],
            "exit_slot_delta_v5_minus_v3": (
                b["exit_slot"] - a["exit_slot"]
                if a["exit_slot"] is not None and b["exit_slot"] is not None else None),
            "v3_exit_net_pct": a["exit_net_pct"], "v5_exit_net_pct": b["exit_net_pct"],
            "v3_trigger_to_fill_gap_pct_points": a["trigger_to_fill_gap_pct_points"],
            "v5_trigger_to_fill_gap_pct_points": b["trigger_to_fill_gap_pct_points"],
            "v3_v5_observed_age_slots": [a["observed_age_slots"], b["observed_age_slots"]],
            "v3_v5_status_reason": [a["reason"], b["reason"]],
        })
    return {
        "metadata": {
            "research_only": True, "session_end_slot": session_end,
            "max_open_positions": max_open_positions,
            "same_slot_reservation_convention": "same-slot candidate batches are atomic; entries are retained until exit_slot < next candidate entry_slot; unresolved entries retain their slot through session end",
            "limitations": [
                "quote reconstruction uses the same constant-product approximation and event fee data as replay",
                "flow classification inherits raw user/creator identity limitations",
                "unresolved age to session end is a lower-bound occupancy duration, not an exit time",
                "session end slot is an observation boundary, not proof that a position could be liquidated there",
            ],
        },
        "policies": policies,
        "matched_entries": {"count": len(matched), "rows": matched},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", required=True)
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--reserve-chains", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-open-positions", type=int, default=3)
    args = parser.parse_args()
    payload = json.loads(Path(args.replay).read_text())
    result = build_audit(payload, args.trade_events, args.reserve_chains, args.max_open_positions)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({
        name: {"summary": item["summary"],
               "occupancy": {k: v for k, v in item["occupancy"].items() if k != "occupancy_timeline"}}
        for name, item in result["policies"].items()
    }, indent=2))


if __name__ == "__main__":
    main()
