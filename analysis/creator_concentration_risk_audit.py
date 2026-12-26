#!/usr/bin/env python3
"""Audit declared-creator net-buy concentration and later creator sell pressure.

This is observational research, not a trading signal. Creator identity is sourced
from the declared create-event creator argument; TradeEvent.creator is diagnostic
only because it can differ at entry.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

LAMPORTS_PER_SOL = 1_000_000_000


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if line.strip():
                row = json.loads(line)
                row["_audit_line_no"] = line_no
                rows.append(row)
    return rows


def creator_maps(path):
    declared = defaultdict(set)
    event_creators = defaultdict(set)
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            mint, value = row.get("mint"), row.get("creator_value")
            if not mint or not value:
                continue
            if row.get("source") == "declared_create_creator_arg":
                declared[mint].add(value)
            elif row.get("source") == "trade_event_creator":
                event_creators[mint].add(value)
    return declared, event_creators


def index_chains(path):
    by_id, by_mint = {}, defaultdict(list)
    for chain in read_jsonl(path):
        if chain.get("status") != "linear":
            continue
        by_id[chain["component_id"]] = chain
        by_mint[chain["mint"]].append(chain)
    return by_id, by_mint


def find_entry_index(trade, chain):
    source_line, slot = trade.get("entry_source_line"), trade.get("entry_slot")
    matches = [
        i for i, event in enumerate(chain.get("events", []))
        if event.get("slot") == slot
        and (source_line is None or event.get("input_line") == source_line)
    ]
    if matches:
        return matches[0]
    fallback = [i for i, e in enumerate(chain.get("events", [])) if e.get("slot") == slot]
    return fallback[0] if fallback else None


def sol_amount(event):
    try:
        return int(event.get("sol_amount") or 0) / LAMPORTS_PER_SOL
    except (TypeError, ValueError):
        return 0.0


def sell_price_impact_pct(event):
    try:
        pre, post = event["pre_state"], event["post_state"]
        pre_price = float(pre[0]) / float(pre[1])
        post_price = float(post[0]) / float(post[1])
        return (post_price / pre_price - 1.0) * 100.0 if pre_price > 0 else None
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def trade_fill_index(trade):
    trigger = trade.get("trigger") or {}
    index = trigger.get("trigger_index")
    if index is None or trade.get("status") != "resolved":
        return None
    return int(index) + 1 + int(trade.get("eligible_successors_skipped") or 0) + int(
        trade.get("missing_fee_states_skipped") or 0
    )


def collect_trade(trade, chain_by_id, chains_by_mint, declared_map, event_creator_map):
    chain_id = trade.get("chain_id")
    chain = chain_by_id.get(chain_id)
    if not chain:
        return None
    events = chain.get("events", [])
    entry_index = find_entry_index(trade, chain)
    if entry_index is None:
        return None

    mint = trade["mint"]
    declared_values = declared_map.get(mint, set())
    if len(declared_values) != 1:
        return {
            "mint": mint,
            "entry_slot": trade.get("entry_slot"),
            "creator_identity_status": "missing_or_ambiguous_declared_creator",
            "creator_identity_verified": False,
            "status": trade.get("status"),
            "default_exit_net_pct": trade.get("exit_net_pct"),
            "default_trigger_to_fill_gap_pct_points": trade.get("trigger_to_fill_gap_pct_points"),
            "default_reason": trade.get("reason"),
        }

    creator = next(iter(declared_values))
    entry_event = events[entry_index]
    prior_events, future_sells, same_component_future_sells = [], [], []

    for component in chains_by_mint.get(mint, []):
        component_id, component_events = component.get("component_id"), component.get("events", [])
        if component_id == chain_id:
            prior_events.extend(component_events[: entry_index + 1])
            for i, event in enumerate(component_events[entry_index + 1 :], entry_index + 1):
                if event.get("user") == creator and not event.get("is_buy"):
                    future_sells.append((component_id, i, event))
                    same_component_future_sells.append((i, event))
        else:
            # Cross-component same-slot order is not proven; exclude it.
            for event in component_events:
                if event.get("user") != creator:
                    continue
                if event.get("slot", -1) < trade.get("entry_slot", -1):
                    prior_events.append(event)
                elif event.get("slot", -1) > trade.get("entry_slot", -1) and not event.get("is_buy"):
                    future_sells.append((component_id, None, event))

    prior_events = [e for e in prior_events if e.get("user") == creator]
    prior_buy = sum(sol_amount(e) for e in prior_events if e.get("is_buy"))
    prior_sell = sum(sol_amount(e) for e in prior_events if not e.get("is_buy"))
    net_buy = prior_buy - prior_sell
    try:
        quote_reserve = float(entry_event["post_state"][0]) / LAMPORTS_PER_SOL
    except (KeyError, TypeError, ValueError, IndexError):
        quote_reserve = 0.0
    ratio_pct = net_buy / quote_reserve * 100.0 if quote_reserve > 0 else None

    fill_index = trade_fill_index(trade)
    before_fill = [
        (i, e) for i, e in same_component_future_sells
        if fill_index is not None and i <= fill_index
    ]
    future_total = sum(sol_amount(e) for _, _, e in future_sells)
    future_max = max((sol_amount(e) for _, _, e in future_sells), default=0.0)
    impacts = [sell_price_impact_pct(e) for _, _, e in future_sells]
    impacts = [x for x in impacts if x is not None]

    return {
        "mint": mint,
        "entry_slot": trade.get("entry_slot"),
        "entry_source_line": trade.get("entry_source_line"),
        "chain_id": chain_id,
        "declared_creator": creator,
        "entry_trade_event_creator": entry_event.get("creator"),
        "entry_trade_event_creator_matches_declared": entry_event.get("creator") == creator,
        "trade_event_creator_values_seen": len(event_creator_map.get(mint, set())),
        "creator_identity_status": "declared_create_creator_available",
        "creator_identity_verified": True,
        "creator_prior_buy_sol": round(prior_buy, 6),
        "creator_prior_sell_sol": round(prior_sell, 6),
        "creator_net_buy_sol": round(net_buy, 6),
        "entry_virtual_quote_reserve_sol": round(quote_reserve, 6),
        "creator_net_buy_to_quote_reserve_pct": round(ratio_pct, 6) if ratio_pct is not None else None,
        "future_creator_sell_total_sol": round(future_total, 6),
        "future_creator_sell_max_single_sol": round(future_max, 6),
        "future_creator_sell_count": len(future_sells),
        "future_creator_sell_max_price_impact_pct": round(min(impacts), 6) if impacts else None,
        "future_creator_sell_total_ge_5_sol": future_total >= 5.0,
        "future_creator_sell_single_ge_5_sol": future_max >= 5.0,
        "default_creator_sell_before_or_at_fill_count": len(before_fill),
        "default_creator_sell_before_or_at_fill_sol": round(sum(sol_amount(e) for _, e in before_fill), 6),
        "default_creator_sell_before_or_at_fill_max_single_sol": round(
            max((sol_amount(e) for _, e in before_fill), default=0.0), 6
        ),
        "default_fill_event_index_estimate": fill_index,
        "status": trade.get("status"),
        "default_exit_net_pct": trade.get("exit_net_pct"),
        "default_trigger_to_fill_gap_pct_points": trade.get("trigger_to_fill_gap_pct_points"),
        "default_reason": trade.get("reason"),
    }


def attach_sessionrisk(rows, sessionrisk_trades, chain_by_id):
    by_key = {(t.get("mint"), t.get("entry_slot")): t for t in sessionrisk_trades}
    out = []
    for row in rows:
        trade = by_key.get((row.get("mint"), row.get("entry_slot")))
        copy = dict(row)
        if trade:
            copy["sessionrisk_status"] = trade.get("status")
            copy["sessionrisk_exit_net_pct"] = trade.get("exit_net_pct")
            copy["sessionrisk_trigger_to_fill_gap_pct_points"] = trade.get("trigger_to_fill_gap_pct_points")
            copy["sessionrisk_reason"] = trade.get("reason")
            chain = chain_by_id.get(trade.get("chain_id"))
            if chain and row.get("declared_creator"):
                events = chain.get("events", [])
                entry_index = find_entry_index(trade, chain)
                fill_index = trade_fill_index(trade)
                sells = []
                if entry_index is not None and fill_index is not None:
                    sells = [
                        (i, e) for i, e in enumerate(events[entry_index + 1 :], entry_index + 1)
                        if i <= fill_index and e.get("user") == row["declared_creator"] and not e.get("is_buy")
                    ]
                copy["sessionrisk_creator_sell_before_or_at_fill_count"] = len(sells)
                copy["sessionrisk_creator_sell_before_or_at_fill_sol"] = round(
                    sum(sol_amount(e) for _, e in sells), 6
                )
                copy["sessionrisk_creator_sell_before_or_at_fill_max_single_sol"] = round(
                    max((sol_amount(e) for _, e in sells), default=0.0), 6
                )
                copy["sessionrisk_fill_event_index_estimate"] = fill_index
        out.append(copy)
    return out


def group_stats(rows, threshold, prefix):
    verified = [
        r for r in rows
        if r.get("creator_identity_verified")
        and r.get("creator_net_buy_to_quote_reserve_pct") is not None
    ]
    high = [r for r in verified if r["creator_net_buy_to_quote_reserve_pct"] >= threshold]
    low = [r for r in verified if r["creator_net_buy_to_quote_reserve_pct"] < threshold]

    def summarize(group):
        status_key = "sessionrisk_status" if prefix == "sessionrisk" else "status"
        return_key = "sessionrisk_exit_net_pct" if prefix == "sessionrisk" else "default_exit_net_pct"
        resolved = [r for r in group if r.get(status_key) == "resolved" and r.get(return_key) is not None]
        returns = [float(r[return_key]) for r in resolved]
        before_key = (
            "sessionrisk_creator_sell_before_or_at_fill_count"
            if prefix == "sessionrisk"
            else "default_creator_sell_before_or_at_fill_count"
        )
        return {
            "entries": len(group),
            "resolved": len(resolved),
            "mean_net_pct": round(statistics.mean(returns), 6) if returns else None,
            "median_net_pct": round(statistics.median(returns), 6) if returns else None,
            "worst_net_pct": round(min(returns), 6) if returns else None,
            "wins": sum(x > 0 for x in returns),
            "future_creator_sell_total_ge_5_sol": sum(bool(r.get("future_creator_sell_total_ge_5_sol")) for r in group),
            "future_creator_sell_single_ge_5_sol": sum(bool(r.get("future_creator_sell_single_ge_5_sol")) for r in group),
            "creator_sell_before_or_at_fill": sum(((r.get(before_key)) or 0) > 0 for r in group),
        }

    return {"threshold_pct": threshold, "high": summarize(high), "low": summarize(low)}


def audit(replay_path, sessionrisk_path, chains_path, observations_path,
          policy="adaptive_combined_v3", thresholds=(10, 15, 20, 25)):
    replay, sessionrisk = read_json(replay_path), read_json(sessionrisk_path)
    if policy not in replay.get("policies", {}) or policy not in sessionrisk.get("policies", {}):
        raise ValueError(f"policy not found in both replay documents: {policy}")
    declared_map, event_creator_map = creator_maps(observations_path)
    chain_by_id, chains_by_mint = index_chains(chains_path)
    default_trades = replay["policies"][policy]["trades"]
    sessionrisk_trades = sessionrisk["policies"][policy]["trades"]

    rows = []
    for trade in default_trades:
        row = collect_trade(trade, chain_by_id, chains_by_mint, declared_map, event_creator_map)
        if row is not None:
            rows.append(row)
    rows = attach_sessionrisk(rows, sessionrisk_trades, chain_by_id)
    verified = [r for r in rows if r.get("creator_identity_verified")]

    return {
        "policy": policy,
        "sample": "session-5 historical reserve-chain replay",
        "identity_method": "declared_create_creator_arg; TradeEvent.creator is diagnostic only",
        "coverage": {
            "replay_entries_with_chain": len(rows),
            "entries_with_declared_creator": len(verified),
            "entry_trade_event_creator_matches_declared": sum(
                bool(r.get("entry_trade_event_creator_matches_declared")) for r in verified
            ),
            "entry_trade_event_creator_mismatches_declared": sum(
                not bool(r.get("entry_trade_event_creator_matches_declared")) for r in verified
            ),
        },
        "threshold_summaries": [
            {
                "threshold_pct": threshold,
                "default_sizing": group_stats(rows, threshold, "default"),
                "cumulative_session_risk": group_stats(rows, threshold, "sessionrisk"),
            }
            for threshold in thresholds
        ],
        "caveats": [
            "Creator net buy is observed SOL flow, not a verified token-balance or supply-ownership measure.",
            "Cross-component events at the exact entry slot are excluded because their ordering relative to entry is not proven.",
            "Future creator sells are descriptive outcomes, not information available to the bot at entry.",
            "This is one session and a small sample; thresholds are exploratory and require a separate holdout.",
        ],
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", required=True)
    parser.add_argument("--sessionrisk", required=True)
    parser.add_argument("--reserve-chains", required=True)
    parser.add_argument("--creator-observations", required=True)
    parser.add_argument("--policy", default="adaptive_combined_v3")
    parser.add_argument("--thresholds", default="10,15,20,25")
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--output-csv", required=True)
    args = parser.parse_args()
    thresholds = tuple(float(x.strip()) for x in args.thresholds.split(",") if x.strip())
    result = audit(
        args.replay, args.sessionrisk, args.reserve_chains,
        args.creator_observations, args.policy, thresholds
    )
    Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    Path(args.output_csv).parent.mkdir(parents=True, exist_ok=True)
    if result["rows"]:
        with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(result["rows"][0].keys()))
            writer.writeheader()
            writer.writerows(result["rows"])
    print(json.dumps({
        "coverage": result["coverage"],
        "threshold_summaries": result["threshold_summaries"],
    }, indent=2))


if __name__ == "__main__":
    main()
