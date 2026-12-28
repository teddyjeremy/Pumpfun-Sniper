#!/usr/bin/env python3
"""Audit exact linear reserve-chain coverage for hard short-hold exits."""
import argparse, json
from collections import Counter, defaultdict
from pathlib import Path

def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                yield n, json.loads(line)

def audit(trade_events_path, reserve_chains_path, replay_path, max_hold_ms=60000):
    if max_hold_ms <= 0:
        raise ValueError("max_hold_ms must be positive")
    raw_by_line, raw_by_mint = {}, defaultdict(list)
    for line_no, row in read_jsonl(trade_events_path):
        if row.get("status") != "successful" or row.get("mayhem_mode") is True:
            continue
        try:
            row["_elapsed_ms"], row["_slot"] = int(row["elapsed_ms"]), int(row["slot"])
        except (KeyError, TypeError, ValueError):
            continue
        row["_line"] = line_no
        raw_by_line[line_no] = row
        raw_by_mint[row.get("mint")].append(row)

    chain_by_line = {}
    for _, comp in read_jsonl(reserve_chains_path):
        if comp.get("status") != "linear":
            continue
        events = comp.get("events") or []
        for pos, event in enumerate(events):
            chain_by_line[int(event["input_line"])] = (comp.get("component_id"), pos, events)

    replay = json.loads(Path(replay_path).read_text(encoding="utf-8"))
    counts, entries = Counter(), []
    for trade in replay.get("trades", []):
        if not trade.get("entry_line"):
            counts["no_entry:" + str(trade.get("reason", "unknown"))] += 1
            continue
        line_no = int(trade["entry_line"])
        entry = raw_by_line.get(line_no)
        if entry is None:
            counts["entry_line_missing_from_raw"] += 1
            continue
        mint, slot, entry_ms = entry.get("mint"), entry["_slot"], entry["_elapsed_ms"]
        deadline = entry_ms + max_hold_ms
        info = chain_by_line.get(line_no)
        comp_id, later_chain, deadline_marks = None, [], []
        if info:
            comp_id, pos, events = info
            later_chain = [e for e in events[pos+1:] if int(e["slot"]) > slot]
            deadline_marks = [e for e in later_chain if e.get("elapsed_ms") is not None and int(e["elapsed_ms"]) >= deadline]
        else:
            counts["entry_not_in_linear_component"] += 1
        same_mint_later = [r for r in raw_by_mint.get(mint, []) if r["_slot"] > slot and r["_elapsed_ms"] >= deadline]
        same_component_later = [r for r in same_mint_later if int(r["_line"]) in chain_by_line and chain_by_line[int(r["_line"])][0] == comp_id] if comp_id else []
        other_linear = [r for r in same_mint_later if int(r["_line"]) in chain_by_line and chain_by_line[int(r["_line"])][0] != comp_id] if comp_id else []
        unlinked = [r for r in same_mint_later if int(r["_line"]) not in chain_by_line]
        outcome = trade.get("exit")
        if outcome in ("TP", "SL"):
            counts["resolved_" + outcome] += 1
        elif outcome == "TIME":
            counts["resolved_TIME"] += 1
        else:
            counts["entered_unresolved"] += 1
            if deadline_marks:
                counts["unresolved_but_entry_component_has_deadline_mark"] += 1
            else:
                counts["entry_component_missing_deadline_mark"] += 1
            if same_mint_later and not deadline_marks:
                counts["same_mint_later_events_disconnected_from_entry_component"] += 1
            elif not same_mint_later:
                counts["no_same_mint_raw_event_at_deadline"] += 1
        entries.append({
            "mint": mint, "entry_line": line_no, "entry_slot": slot, "entry_ms": entry_ms,
            "deadline_ms": deadline, "status": trade.get("status"), "exit": outcome,
            "reason": trade.get("reason"), "entry_component_id": comp_id,
            "later_same_component_states": len(later_chain),
            "last_same_component_elapsed_ms": max((int(e["elapsed_ms"]) for e in later_chain if e.get("elapsed_ms") is not None), default=None),
            "deadline_mark_in_entry_component": bool(deadline_marks),
            "same_mint_raw_events_at_or_after_deadline": len(same_mint_later),
            "same_mint_events_in_other_linear_components": len(other_linear),
            "same_mint_events_not_in_linear_components": len(unlinked),
            "first_same_mint_later_elapsed_ms": min((r["_elapsed_ms"] for r in same_mint_later), default=None),
        })
    return {
        "max_hold_ms": max_hold_ms,
        "replay_summary": replay.get("summary", {}),
        "coverage_summary": dict(sorted(counts.items())),
        "entries_with_entry_line": len(entries),
        "entries": entries,
        "rules": [
            "Only the entry's exact linear reserve component can supply its exit mark.",
            "Same-mint events in disconnected components are not substituted as exits.",
            "TP/SL exits remain valid if they occur before the hard deadline.",
            "Entries without a valid deadline mark remain unresolved; no stale mark is invented.",
        ],
    }

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--trade-events", required=True)
    p.add_argument("--reserve-chains", required=True)
    p.add_argument("--replay", required=True)
    p.add_argument("--max-hold-ms", type=int, default=60000)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    result = audit(a.trade_events, a.reserve_chains, a.replay, a.max_hold_ms)
    Path(a.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"replay_summary": result["replay_summary"], "coverage_summary": result["coverage_summary"], "entries_with_entry_line": result["entries_with_entry_line"]}, indent=2))

if __name__ == "__main__":
    main()
