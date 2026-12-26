#!/usr/bin/env python3
"""Separate missing post-entry reserve continuity from absence of later raw trades."""
import argparse
import json
import statistics
from collections import defaultdict, Counter
from pathlib import Path


def state_pre(event):
    try:
        x = int(event["virtual_sol_reserves"])
        y = int(event["virtual_token_reserves"])
        sol = int(event["sol_amount"])
        token = int(event["token_amount"])
    except (KeyError, TypeError, ValueError):
        return None
    if event.get("is_buy"):
        return (x - sol, y + token)
    return (x + sol, y - token)


def state_post(event):
    try:
        return (int(event["virtual_sol_reserves"]), int(event["virtual_token_reserves"]))
    except (KeyError, TypeError, ValueError):
        return None


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                row = json.loads(line)
                row["_source_line"] = line_no
                rows.append(row)
    return rows


def audit_gap(raw_events, replay_document):
    raw_events = [
        {**event, "_source_line": event.get("_source_line", index + 1)}
        for index, event in enumerate(raw_events)
    ]
    by_mint = defaultdict(list)
    for event in raw_events:
        if event.get("status") != "successful" or event.get("mayhem_mode") is True:
            continue
        if state_pre(event) is None or state_post(event) is None:
            continue
        by_mint[event.get("mint")].append(event)

    trades = replay_document["policies"]["adaptive_trailing_stop_v2"]["trades"]
    audited = []
    for trade in trades:
        line = int(trade["entry_source_line"])
        if line < 1 or line > len(raw_events):
            continue
        entry = raw_events[line - 1]
        if entry.get("mint") != trade.get("mint"):
            continue
        entry_post = state_post(entry)
        if entry_post is None:
            continue
        same_mint_events = by_mint.get(trade["mint"], [])
        later_by_slot = [event for event in same_mint_events
                         if int(event.get("slot", -1)) > int(trade["entry_slot"])]
        same_slot_direct = [
            event for event in same_mint_events
            if int(event.get("slot", -1)) == int(trade["entry_slot"])
            and event.get("signature") != entry.get("signature")
            and state_pre(event) == entry_post
        ]
        # Same-slot transitions are admitted only when exact reserve continuity
        # proves the edge. Receipt timestamps are never used to order them.
        later = later_by_slot + same_slot_direct
        direct = [event for event in later if state_pre(event) == entry_post]
        first_slot = min((int(event["slot"]) for event in later), default=None)
        first_slot_events = [event for event in later if int(event["slot"]) == first_slot]
        first_event = min(first_slot_events, key=lambda e: e["_source_line"]) if first_slot_events else None
        first_pre = state_pre(first_event) if first_event else None
        audited.append({
            "mint": trade["mint"],
            "entry_slot": int(trade["entry_slot"]),
            "entry_source_line": line,
            "continuous_post_entry_chain_states": int(trade.get("post_entry_chain_states", 0)),
            "later_raw_trade_events": len(later),
            "direct_successor_candidates": len(direct),
            "same_slot_direct_successor_candidates": len(same_slot_direct),
            "first_later_slot": first_slot,
            "first_later_slot_delta": first_slot - int(trade["entry_slot"]) if first_slot is not None else None,
            "first_later_pre_state": list(first_pre) if first_pre else None,
            "entry_post_state": list(entry_post),
            "first_later_pre_state_matches_entry_post": first_pre == entry_post if first_pre else False,
        })

    zero_chain = [x for x in audited if x["continuous_post_entry_chain_states"] == 0]
    no_later_raw = [x for x in zero_chain if x["later_raw_trade_events"] == 0]
    disconnected_later_raw = [x for x in zero_chain if x["later_raw_trade_events"] > 0 and x["direct_successor_candidates"] == 0]
    direct_but_no_chain = [x for x in zero_chain if x["direct_successor_candidates"] > 0]
    later_counts = [x["later_raw_trade_events"] for x in disconnected_later_raw]
    slot_gaps = [x["first_later_slot_delta"] for x in disconnected_later_raw
                 if x["first_later_slot_delta"] is not None]
    return {
        "candidate_entries_audited": len(audited),
        "zero_continuous_post_entry_chain": len(zero_chain),
        "zero_chain_with_no_later_raw_trade_events": len(no_later_raw),
        "zero_chain_with_later_raw_events_but_no_direct_reserve_successor": len(disconnected_later_raw),
        "zero_chain_with_direct_successor_candidate": len(direct_but_no_chain),
        "later_raw_event_count_median": statistics.median(later_counts) if later_counts else None,
        "later_raw_event_count_max": max(later_counts) if later_counts else None,
        "first_later_slot_gap_median": statistics.median(slot_gaps) if slot_gaps else None,
        "first_later_slot_gap_max": max(slot_gaps) if slot_gaps else None,
        "diagnosis": "disconnected observed reserve paths; this audit does not identify whether the cause is missed notifications, event-decoding/schema semantics, or unobserved non-TradeEvent reserve changes",
        "examples": sorted(disconnected_later_raw,
                           key=lambda x: x["later_raw_trade_events"], reverse=True)[:10],
        "rows": audited,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--replay-results", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    raw = load_jsonl(args.trade_events)
    replay = json.loads(Path(args.replay_results).read_text(encoding="utf-8"))
    result = audit_gap(raw, replay)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("rows", "examples")}, indent=2))


if __name__ == "__main__":
    main()
