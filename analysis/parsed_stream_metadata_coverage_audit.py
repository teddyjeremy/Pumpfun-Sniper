#!/usr/bin/env python3
"""Audit timing and transaction-level metadata coverage in parsed-stream archives."""
import argparse
import json
from pathlib import Path
from collections import defaultdict

TRADE_FIELDS = (
    "signature", "slot", "transaction_index", "instruction_index",
    "inner_instruction_index", "elapsed_ms", "received_at", "block_time",
    "transaction_fee_lamports", "transaction_fee_payer",
    "transaction_compute_units_consumed", "fee_basis_points", "creator_fee_basis_points",
)

def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                yield line_no, json.loads(line)

def pct(numerator, denominator):
    return round(100 * numerator / denominator, 2) if denominator else None

def timestamp_basis_counts(path):
    counts = {}
    for _, row in read_jsonl(path):
        key = row.get("timestamp_basis") or "missing"
        counts[key] = counts.get(key, 0) + 1
    return counts

def audit(trade_events_path, raw_transactions_path, reserve_summary_path=None):
    trade_rows = 0
    trade_signatures = set()
    trade_rows_by_signature = defaultdict(list)
    trade_counts = {field: 0 for field in TRADE_FIELDS}
    for _, row in read_jsonl(trade_events_path):
        trade_rows += 1
        if row.get("signature"):
            trade_signatures.add(row["signature"])
            trade_rows_by_signature[row["signature"]].append(row)
        for field in TRADE_FIELDS:
            if row.get(field) is not None:
                trade_counts[field] += 1

    signature_metadata = {
        "unique_signatures": len(trade_signatures),
        "non_null_any": {},
        "non_null_all": {},
        "conflicting_values": {},
        "interpretation": "Signature-level coverage counts a signature as present when at least one TradeEvent row has the field; all means every row for that signature has it. Conflicts count signatures with multiple distinct non-null values.",
    }
    for field in TRADE_FIELDS:
        any_count = 0
        all_count = 0
        conflict_count = 0
        for rows in trade_rows_by_signature.values():
            values = [row.get(field) for row in rows]
            present = [value for value in values if value is not None]
            any_count += bool(present)
            all_count += len(present) == len(rows)
            try:
                distinct = {json.dumps(value, sort_keys=True) for value in present}
            except TypeError:
                distinct = {str(value) for value in present}
            conflict_count += len(distinct) > 1
        signature_metadata["non_null_any"][field] = any_count
        signature_metadata["non_null_all"][field] = all_count
        signature_metadata["conflicting_values"][field] = conflict_count

    raw_rows = 0
    raw_by_signature = {}
    raw_counts = {
        "signature": 0, "slot": 0, "block_time": 0,
        "transaction_index": 0, "fee_lamports": 0, "fee_payer": 0,
        "compute_units_consumed": 0, "pre_balances": 0, "post_balances": 0,
    }
    for _, row in read_jsonl(raw_transactions_path):
        raw_rows += 1
        tx = row.get("transaction") or {}
        facts = row.get("facts") or {}
        signature = row.get("signature") or tx.get("signature")
        if signature:
            raw_by_signature[signature] = row
        for field in ("signature", "slot", "block_time"):
            if row.get(field) is not None:
                raw_counts[field] += 1
        if row.get("transaction_index") is not None or tx.get("transactionIndex") is not None:
            raw_counts["transaction_index"] += 1
        if facts.get("fee_lamports") is not None:
            raw_counts["fee_lamports"] += 1
        if facts.get("fee_payer") is not None:
            raw_counts["fee_payer"] += 1
        if facts.get("compute_units_consumed") is not None:
            raw_counts["compute_units_consumed"] += 1
        if facts.get("pre_balances"):
            raw_counts["pre_balances"] += 1
        if facts.get("post_balances"):
            raw_counts["post_balances"] += 1

    matched = trade_signatures.intersection(raw_by_signature)
    matched_fee = sum(
        (raw_by_signature[sig].get("facts") or {}).get("fee_lamports") is not None
        for sig in matched
    )
    matched_fee_payer = sum(
        (raw_by_signature[sig].get("facts") or {}).get("fee_payer") is not None
        for sig in matched
    )

    reserve = None
    if reserve_summary_path and Path(reserve_summary_path).exists():
        summary = json.loads(Path(reserve_summary_path).read_text(encoding="utf-8"))
        zero = next((x for x in summary.get("tolerance_sensitivity", [])
                     if x.get("tolerance_base_units") == 0), None)
        if zero:
            reserve = {key: zero.get(key) for key in (
                "edges", "linked_events", "isolated_events", "components",
                "multi_event_components", "largest_component_events",
                "branch_nodes", "cycle_components", "cross_signature_edges",
                "same_slot_cross_signature_edges", "receipt_time_inversions",
            )}

    return {
        "trade_events": {
            "rows": trade_rows,
            "unique_signatures": len(trade_signatures),
            "non_null": trade_counts,
            "coverage_pct": {field: pct(value, trade_rows)
                             for field, value in trade_counts.items()},
            "signature_level_metadata": signature_metadata,
            "timestamp_basis_counts": timestamp_basis_counts(trade_events_path),
        },
        "raw_transactions": {
            "rows": raw_rows,
            "unique_signatures": len(raw_by_signature),
            "non_null": raw_counts,
            "coverage_pct": {field: pct(value, raw_rows)
                             for field, value in raw_counts.items()},
        },
        "trade_signature_join": {
            "matched_signatures": len(matched),
            "unmatched_signatures": len(trade_signatures) - len(matched),
            "coverage_pct": pct(len(matched), len(trade_signatures)),
            "matched_with_fee": matched_fee,
            "matched_with_fee_payer": matched_fee_payer,
            "fee_coverage_pct_of_matched": pct(matched_fee, len(matched)),
        },
        "reserve_chain_zero_tolerance": reserve,
        "interpretation": [
            "Local receipt elapsed_ms is an observation timestamp, not chain execution time.",
            "transaction_index and block_time coverage must be measured; nulls must not be inferred.",
            "Reserve-state continuity can order events within a linear component, but disconnected components remain unordered.",
            "Raw transaction fee coverage is not equivalent to trade-signature fee coverage; report the signature join.",
        ],
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--raw-transactions", required=True)
    parser.add_argument("--reserve-summary")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = audit(args.trade_events, args.raw_transactions, args.reserve_summary)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
