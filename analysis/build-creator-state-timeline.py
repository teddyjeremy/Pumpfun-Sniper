#!/usr/bin/env python3
"""Build conservative creator-state observations and receipt-time as-of features.

Create arguments, creator-update instructions and TradeEvent.creator are kept as
separate evidence. Same-slot conflicts and update instructions without a
confirmed follow-up creator value remain unknown, never guessed.
"""
import argparse
import csv
import glob
import json
import os
from collections import defaultdict, Counter


def read_jsonl(path):
    if not path or not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


def build_slot_intervals(observations):
    grouped = defaultdict(list)
    for row in observations:
        if row.get("source") in {"trade_event_creator", "creator_update_instruction"} and row.get("slot") is not None:
            try:
                grouped[int(row["slot"])].append(row)
            except (TypeError, ValueError):
                continue
    slots = sorted(grouped)
    intervals = []
    current = None
    for i, slot in enumerate(slots):
        batch = grouped[slot]
        updates = [r for r in batch if r["source"] == "creator_update_instruction"
                   and r.get("transaction_status") == "successful"]
        trade_values = sorted({r["creator_value"] for r in batch
                               if r["source"] == "trade_event_creator" and r.get("creator_value")})
        if updates:
            state = {
                "creator_value": None,
                "state_status": "pending_update_confirmation_or_same_slot_order",
                "state_reason": "creator update instruction observed; transaction index/event confirmation unavailable",
                "source_types": "creator_update_instruction" + ("|trade_event_creator_same_slot" if trade_values else ""),
                "evidence_count": len(batch),
            }
        elif len(trade_values) == 1:
            state = {
                "creator_value": trade_values[0],
                "state_status": "observed_trade_event_creator",
                "state_reason": "",
                "source_types": "trade_event_creator",
                "evidence_count": sum(1 for r in batch if r["source"] == "trade_event_creator"),
            }
        elif len(trade_values) > 1:
            state = {
                "creator_value": None,
                "state_status": "ambiguous_same_slot_creator_values",
                "state_reason": "multiple creator values observed in one slot without transaction index",
                "source_types": "trade_event_creator",
                "evidence_count": sum(1 for r in batch if r["source"] == "trade_event_creator"),
            }
        else:
            continue

        if (current and state["state_status"] == "observed_trade_event_creator"
                and current["state_status"] == state["state_status"]
                and current["creator_value"] == state["creator_value"]):
            current["observed_to_slot_exclusive"] = slot + 1
            current["last_observed_slot"] = slot
            current["evidence_count"] += state["evidence_count"]
            continue

        if current:
            current["observed_to_slot_exclusive"] = slot
            intervals.append(current)
        current = {
            "observed_from_slot": slot,
            "observed_to_slot_exclusive": None,
            "last_observed_slot": slot,
            **state,
        }
    if current:
        intervals.append(current)
    return intervals


def build_asof_features(trades, updates, declared_by_mint):
    timeline = defaultdict(list)
    for r in trades:
        if r.get("received_at") and r.get("mint"):
            timeline[(r.get("session", ""), r["mint"], r["received_at"])].append(("trade", r))
    for r in updates:
        if r.get("transaction_status") != "successful":
            continue
        ts = r.get("notification_received_at") or r.get("received_at")
        if ts and r.get("mint"):
            timeline[(r.get("session", ""), r["mint"], ts)].append(("update", r))

    state = defaultdict(lambda: {
        "creator": None, "source": "unknown", "last_slot": None,
        "last_receipt": None, "change_count": 0, "pending_update": False,
        "ambiguous": False,
    })
    output = []
    keys = sorted(timeline)
    for session, mint, ts in keys:
        batch = timeline[(session, mint, ts)]
        st = state[(session, mint)]
        trade_rows = [r for kind, r in batch if kind == "trade"]
        update_rows = [r for kind, r in batch if kind == "update"]
        for r in trade_rows:
            declared = declared_by_mint.get((session, mint), {})
            output.append({
                "session": session, "mint": mint, "signature": r.get("signature"),
                "wallet": r.get("user"), "received_at": ts, "slot": r.get("slot"),
                "transaction_index": r.get("transaction_index"),
                "current_trade_event_creator": r.get("creator"),
                "declared_create_creator_arg": declared.get("creator_arg") or declared.get("creator"),
                "prior_confirmed_trade_event_creator": st["creator"],
                "prior_creator_state_source": st["source"],
                "prior_creator_state_slot": st["last_slot"],
                "prior_creator_state_receipt_time": st["last_receipt"],
                "prior_creator_change_count": st["change_count"],
                "prior_creator_update_pending": st["pending_update"],
                "prior_state_ambiguous": st["ambiguous"],
                "same_receipt_time_batch_size": len(trade_rows) + len(update_rows),
                "asof_warning": "strictly prior receipt time only; receipt time is not block time and same-slot transaction order may be unknown",
            })
        # Same timestamp observations are applied only after every row in the batch
        # has received its prior-state features.
        if update_rows:
            st["creator"] = None
            st["source"] = "creator_update_pending_confirmation"
            st["pending_update"] = True
            st["ambiguous"] = True
            st["last_slot"] = update_rows[-1].get("slot")
            st["last_receipt"] = ts
        values = sorted({r.get("creator") for r in trade_rows if r.get("creator")})
        if not update_rows:
            if len(values) == 1:
                if st["creator"] != values[0]:
                    st["change_count"] += 1
                st["creator"] = values[0]
                st["source"] = "trade_event_creator"
                st["pending_update"] = False
                st["ambiguous"] = False
                st["last_slot"] = trade_rows[-1].get("slot")
                st["last_receipt"] = ts
            elif len(values) > 1:
                st["creator"] = None
                st["source"] = "ambiguous_same_receipt_time_values"
                st["pending_update"] = False
                st["ambiguous"] = True
                st["last_slot"] = trade_rows[-1].get("slot")
                st["last_receipt"] = ts
    return output


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-root", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.output_dir, exist_ok=True)

    session_dirs = sorted(d for d in glob.glob(os.path.join(args.input_root, "*"))
                          if os.path.isdir(d) and os.path.exists(os.path.join(d, "trade_events.jsonl")))
    if not session_dirs and os.path.exists(os.path.join(args.input_root, "trade_events.jsonl")):
        session_dirs = [args.input_root]
    if not session_dirs:
        raise SystemExit("No session directories with trade_events.jsonl found")

    all_observations, all_trades, all_updates = [], [], []
    declared_by_mint = {}
    all_launch_mints = set()
    launches_count = 0
    for session_dir in session_dirs:
        session = os.path.basename(session_dir.rstrip("/"))
        launches = read_jsonl(os.path.join(session_dir, "launches.jsonl"))
        trades = read_jsonl(os.path.join(session_dir, "trade_events.jsonl"))
        events = read_jsonl(os.path.join(session_dir, "events.jsonl"))
        for launch in launches:
            launches_count += 1
            mint = launch.get("mint")
            if mint:
                all_launch_mints.add((session, mint))
            declared = launch.get("creator_arg") or launch.get("creator")
            if mint and declared:
                declared_by_mint[(session, mint)] = launch
                all_observations.append({
                    "session": session, "mint": mint, "slot": launch.get("slot"),
                    "received_at": launch.get("notification_received_at"),
                    "signature": launch.get("signature"), "source": "declared_create_creator_arg",
                    "creator_value": declared, "transaction_status": "launch_record",
                    "creator_update_type": None, "evidence_note": "declared create argument; not assumed to equal mutable TradeEvent.creator",
                })
        for row in trades:
            row = dict(row)
            row["session"] = session
            all_trades.append(row)
            if row.get("mint") and row.get("creator"):
                all_observations.append({
                    "session": session, "mint": row.get("mint"), "slot": row.get("slot"),
                    "received_at": row.get("received_at"), "signature": row.get("signature"),
                    "source": "trade_event_creator", "creator_value": row.get("creator"),
                    "transaction_status": row.get("status"), "creator_update_type": None,
                    "evidence_note": "observed TradeEvent creator field; state observation, not beneficial ownership",
                })
        for row in events:
            if row.get("type") != "creator_update_instruction_observed":
                continue
            row = dict(row)
            row["session"] = session
            all_updates.append(row)
            all_observations.append({
                "session": session, "mint": row.get("mint"), "slot": row.get("slot"),
                "received_at": row.get("notification_received_at") or row.get("received_at"),
                "signature": row.get("signature"), "source": "creator_update_instruction",
                "creator_value": row.get("new_creator"), "transaction_status": row.get("transaction_status"),
                "creator_update_type": row.get("creator_update_type") or row.get("instruction_name"),
                "new_creator_source": row.get("new_creator_source"),
                "requires_followup_trade_confirmation": row.get("requires_followup_trade_confirmation"),
                "instruction_name": row.get("instruction_name"),
                "evidence_note": "instruction observation; explicit creator argument remains pending TradeEvent confirmation",
            })

    observations_by_mint = defaultdict(list)
    for row in all_observations:
        if row.get("mint"):
            observations_by_mint[(row["session"], row["mint"])].append(row)
    intervals = []
    same_slot_conflicts = 0
    pending_updates = 0
    mints_with_multiple_values = 0
    for key, rows in sorted(observations_by_mint.items()):
        trade_values = {r["creator_value"] for r in rows if r["source"] == "trade_event_creator" and r.get("creator_value")}
        if len(trade_values) > 1:
            mints_with_multiple_values += 1
        slot_intervals = build_slot_intervals(rows)
        intervals.extend({"session": key[0], "mint": key[1], **r} for r in slot_intervals)
        same_slot_conflicts += sum(r["state_status"] == "ambiguous_same_slot_creator_values" for r in slot_intervals)
        pending_updates += sum(r["state_status"] == "pending_update_confirmation_or_same_slot_order" for r in slot_intervals)

    asof = build_asof_features(all_trades, all_updates, declared_by_mint)
    obs_fields = ["session","mint","slot","received_at","signature","source","creator_value",
                  "transaction_status","creator_update_type","new_creator_source",
                  "requires_followup_trade_confirmation","instruction_name","evidence_note"]
    interval_fields = ["session","mint","observed_from_slot","observed_to_slot_exclusive",
                       "last_observed_slot","creator_value","state_status","state_reason",
                       "source_types","evidence_count"]
    asof_fields = ["session","mint","signature","wallet","received_at","slot","transaction_index",
                   "current_trade_event_creator","declared_create_creator_arg",
                   "prior_confirmed_trade_event_creator","prior_creator_state_source",
                   "prior_creator_state_slot","prior_creator_state_receipt_time",
                   "prior_creator_change_count","prior_creator_update_pending",
                   "prior_state_ambiguous","same_receipt_time_batch_size","asof_warning"]
    write_csv(os.path.join(args.output_dir, "creator_state_observations.csv"), all_observations, obs_fields)
    write_csv(os.path.join(args.output_dir, "creator_state_intervals_by_slot.csv"), intervals, interval_fields)
    write_csv(os.path.join(args.output_dir, "creator_state_asof_receipt_time.csv"), asof, asof_fields)

    trade_creator_by_mint = defaultdict(list)
    for row in all_observations:
        if row["source"] == "trade_event_creator" and row.get("creator_value"):
            trade_creator_by_mint[(row["session"], row["mint"])].append(row)
    first_creator_matches = 0
    first_creator_mismatches = 0
    for key, rows in trade_creator_by_mint.items():
        ordered = sorted(rows, key=lambda r: (int(r["slot"]) if r.get("slot") is not None else 2**63,
                                               r.get("received_at") or "", r.get("signature") or ""))
        launch = declared_by_mint.get(key, {})
        declared = launch.get("creator_arg") or launch.get("creator")
        if declared and ordered:
            if declared == ordered[0]["creator_value"]:
                first_creator_matches += 1
            else:
                first_creator_mismatches += 1
    interval_mints = {(r["session"], r["mint"]) for r in intervals}
    multi_interval_mints = sum(1 for key in interval_mints
                               if sum(1 for r in intervals if (r["session"], r["mint"]) == key) > 1)
    multi_known_state_mints = sum(
        1 for key in interval_mints
        if len({r["creator_value"] for r in intervals
                if (r["session"], r["mint"]) == key
                and r["state_status"] == "observed_trade_event_creator"
                and r.get("creator_value")}) > 1)
    summary = {
        "sessions": len(session_dirs), "launch_records": launches_count,
        "trade_event_rows": len(all_trades),
        "trade_event_creator_observations": sum(r["source"] == "trade_event_creator" for r in all_observations),
        "session_mints_with_declared_creator_arg": len(declared_by_mint),
        "launch_mints_with_trade_events_and_creator": len(trade_creator_by_mint),
        "launch_mints_with_any_creator_observation": len(set(declared_by_mint) | set(trade_creator_by_mint)),
        "launch_mints_without_trade_events": len(all_launch_mints - set(trade_creator_by_mint)),
        "declared_creator_mints_without_trade_events": len(set(declared_by_mint) - set(trade_creator_by_mint)),
        "first_trade_event_creator_matches_declared_arg": first_creator_matches,
        "first_trade_event_creator_mismatches_declared_arg": first_creator_mismatches,
        "mints_with_multiple_trade_event_creator_values": mints_with_multiple_values,
        "mints_with_multiple_observed_state_intervals": multi_interval_mints,
        "mints_with_multiple_distinct_known_creator_states": multi_known_state_mints,
        "same_slot_ambiguous_intervals": same_slot_conflicts,
        "creator_update_instruction_observations": len(all_updates),
        "creator_update_instructions_successful": sum(r.get("transaction_status") == "successful" for r in all_updates),
        "creator_update_instructions_failed": sum(r.get("transaction_status") == "failed" for r in all_updates),
        "creator_update_instructions_with_explicit_new_creator": sum(bool(r.get("new_creator")) for r in all_updates),
        "creator_update_instructions_without_explicit_new_creator": sum(not bool(r.get("new_creator")) for r in all_updates),
        "pending_update_intervals": pending_updates,
        "receipt_time_asof_rows": len(asof),
        "warnings": [
            "Create-argument creator and mutable TradeEvent.creator are separate fields.",
            "TradeEvent.creator is treated as an observed state value, not beneficial ownership or wallet identity.",
            "Same-slot conflicts remain unknown when transaction_index is missing.",
            "Creator-update instructions without a confirmed subsequent TradeEvent value do not create a new canonical state.",
            "Receipt-time as-of features are not block-time causal ordering."
        ]
    }
    with open(os.path.join(args.output_dir, "creator_state_timeline_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
