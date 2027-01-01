#!/usr/bin/env python3
"""Merge live and recovered Pump.fun TradeEvents into an ordered research tape.

Historical replay only. Ambiguous same-slot transaction order is excluded.
"""
from __future__ import annotations
import argparse, json
from collections import defaultdict
from pathlib import Path

def read_jsonl(path):
    p = Path(path)
    if not p.exists(): return []
    rows = []
    for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        try: rows.append(json.loads(line))
        except json.JSONDecodeError as exc: raise ValueError(f"{path}:{n}: invalid JSON: {exc}") from exc
    return rows

def integer(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None

def event_key(row):
    return (row.get("mint"), row.get("signature"), integer(row.get("instruction_index")),
            integer(row.get("inner_instruction_index")))

def normalize(row, source):
    mint, signature, slot = row.get("mint"), row.get("signature"), integer(row.get("slot"))
    if not isinstance(mint, str) or not mint or not isinstance(signature, str) or not signature or slot is None:
        return None, "missing_mint_signature_or_slot"
    tx_index = integer(row.get("transaction_index", row.get("transactionIndex")))
    ix, inner = integer(row.get("instruction_index")), integer(row.get("inner_instruction_index"))
    if ix is None: return None, "missing_instruction_index"
    if source == "live":
        if row.get("status") != "successful": return None, "live_trade_not_successful"
        timestamp, received_at = row.get("timestamp"), row.get("received_at")
    else:
        if row.get("status") != "successful" or row.get("decision_time_usable") is not False:
            return None, "recovered_trade_not_historical_success"
        timestamp, received_at = row.get("event_timestamp", row.get("block_time")), None
    try: event_time = int(timestamp)
    except (TypeError, ValueError): return None, "missing_chain_event_timestamp"
    if event_time < 0: return None, "invalid_chain_event_timestamp"
    return {
        "schema_version":"pumpfun-ordered-replay-event-v1", "mint":mint, "signature":signature,
        "slot":slot, "transaction_index":tx_index, "instruction_index":ix,
        "inner_instruction_index":inner, "chain_timestamp_seconds":event_time,
        "source_tape":source, "received_at":received_at,
        "timestamp_basis":row.get("timestamp_basis"), "is_buy":row.get("is_buy"),
        "user":row.get("user"), "quote_mint":row.get("quote_mint"), "sol_amount":row.get("sol_amount"),
        "token_amount":row.get("token_amount"), "virtual_sol_reserves":row.get("virtual_sol_reserves"),
        "virtual_token_reserves":row.get("virtual_token_reserves"), "real_sol_reserves":row.get("real_sol_reserves"),
        "real_token_reserves":row.get("real_token_reserves"), "fee":row.get("fee"),
        "fee_basis_points":row.get("fee_basis_points"), "creator_fee":row.get("creator_fee"),
        "creator_fee_basis_points":row.get("creator_fee_basis_points"),
        "transaction_fee_lamports":row.get("transaction_fee_lamports"),
        "launch_relative_order_status":row.get("launch_relative_order_status"), "gap_ids":row.get("gap_ids",[])
    }, None

def build_ordered_tape(live_rows, recovered_rows):
    candidates, rejected = [], defaultdict(int)
    for source, rows in (("live",live_rows),("recovered",recovered_rows)):
        for row in rows:
            normalized, reason = normalize(row,source)
            if normalized is None: rejected[f"{source}:{reason}"] += 1
            else: candidates.append(normalized)
    unique, duplicates = {}, 0
    for row in candidates:
        key = event_key(row); prior = unique.get(key)
        if prior is None: unique[key] = row
        else:
            duplicates += 1
            if prior["source_tape"] == "recovered" and row["source_tape"] == "live": unique[key] = row
    rows = list(unique.values())
    by_mint_slot = defaultdict(list)
    for row in rows: by_mint_slot[(row["mint"],row["slot"])].append(row)
    ambiguous_groups, ambiguous_ids = [], set()
    for (mint,slot), group in by_mint_slot.items():
        signatures = {r["signature"] for r in group}
        reason = None
        if len(signatures)>1 and any(r["transaction_index"] is None for r in group):
            reason = "same_slot_transaction_index_missing"
        # Top-level instructions are ordered by instruction_index alone.
        # Inner instructions sharing an outer index additionally need inner order.
        by_instruction = defaultdict(list)
        for r in group: by_instruction[(r["signature"],r["instruction_index"])].append(r)
        if reason is None:
            for same_ix in by_instruction.values():
                if len(same_ix)>1 and any(r["inner_instruction_index"] is None for r in same_ix):
                    reason = "same_instruction_inner_order_missing"; break
                inner_values = [r["inner_instruction_index"] for r in same_ix]
                if len(inner_values) != len(set(inner_values)):
                    reason = "duplicate_instruction_position"; break
        if reason:
            ambiguous_ids.update(id(r) for r in group)
            ambiguous_groups.append({"mint":mint,"slot":slot,"signatures":sorted(signatures),
                                     "rows_excluded":len(group),"reason":reason})
    ordered = [r for r in rows if id(r) not in ambiguous_ids]
    ordered.sort(key=lambda r:(r["mint"],r["slot"],
        r["transaction_index"] if r["transaction_index"] is not None else -1,
        r["signature"],r["instruction_index"],
        r["inner_instruction_index"] if r["inner_instruction_index"] is not None else -1))
    audit = {
        "schema_version":"pumpfun-ordered-replay-tape-audit-v1","live_rows_seen":len(live_rows),
        "recovered_rows_seen":len(recovered_rows),"normalized_candidates":len(candidates),
        "deduplicated_rows":duplicates,"ordered_rows_written":len(ordered),
        "ambiguous_rows_excluded":len(ambiguous_ids),"ambiguous_mint_slot_groups":ambiguous_groups,
        "rejected_rows_by_reason":dict(rejected),"historical_replay_only":True,
        "live_decision_time_usable":False,
        "ordering":"slot, transactionIndex, instructionIndex, innerInstructionIndex; no timestamp or signature inference across same-slot transactions",
        "status":"partial" if ambiguous_ids or rejected else "ordered_observed_tape",
        "limitations":["This merge cannot prove live stream completeness or complete historical token coverage.",
          "Rows lacking required instruction or transaction order are excluded when ambiguous.",
          "Recovered rows have no local live notification receipt time and cannot enter point-in-time eligibility.",
          "An ordered output is not a claim of full block history or an execution/fill replay."]
    }
    return ordered,audit

def main():
    p=argparse.ArgumentParser(); p.add_argument("--live",required=True); p.add_argument("--recovered",required=True)
    p.add_argument("--out",required=True); p.add_argument("--audit-out",required=True); a=p.parse_args()
    rows,audit=build_ordered_tape(read_jsonl(a.live),read_jsonl(a.recovered))
    Path(a.out).write_text("".join(json.dumps(r,separators=(",",":"))+"\n" for r in rows),encoding="utf-8")
    Path(a.audit_out).write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in audit.items() if k!="ambiguous_mint_slot_groups"},indent=2))
if __name__=="__main__": main()
