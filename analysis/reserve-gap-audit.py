#!/usr/bin/env python3
"""Audit exact reserve-chain gaps without inventing missing prices or ordering."""
import argparse
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


def integer(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def epoch_ms(value):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trade_events", type=Path)
    ap.add_argument("--events-log", type=Path)
    ap.add_argument("--raw-transactions", type=Path)
    args = ap.parse_args()

    events = [json.loads(line) for line in args.trade_events.read_text().splitlines() if line.strip()]
    valid, invalid, unsupported_quote = [], 0, []
    by_mint = defaultdict(list)
    by_signature = Counter()
    all_by_signature = Counter()
    for row in events:
        all_by_signature[row.get("signature")] += 1
        x, y, sol, token = map(integer, (
            row.get("virtual_sol_reserves"), row.get("virtual_token_reserves"),
            row.get("sol_amount"), row.get("token_amount")
        ))
        quote = integer(row.get("quote_amount"))
        virtual_quote = integer(row.get("virtual_quote_reserves"))
        if sol == 0 and (quote or 0) > 0 and x == 0 and (virtual_quote or 0) > 0:
            unsupported_quote.append(row)
            continue
        if None in (x, y, sol, token):
            invalid += 1
            continue
        pre = (x - sol, y + token) if row.get("is_buy") else (x + sol, y - token)
        post = (x, y)
        if sol <= 0 or token <= 0 or min(*pre, *post) <= 0:
            invalid += 1
            continue
        row["_pre"], row["_post"] = pre, post
        valid.append(row)
        by_mint[row.get("mint")].append(row)
        by_signature[row.get("signature")] += 1

    # Exact graph metrics, matching reserve-transition-reconstruct.py.
    premap = defaultdict(list)
    for i, row in enumerate(valid):
        premap[(row.get("mint"), row["_pre"])].append(i)
    edges = []
    for i, row in enumerate(valid):
        for j in premap.get((row.get("mint"), row["_post"]), []):
            if i != j:
                edges.append((i, j))
    linked = {i for edge in edges for i in edge}

    chronological_pairs = []
    for mint, rows in by_mint.items():
        rows.sort(key=lambda r: (
            integer(r.get("slot")) or 0,
            integer(r.get("elapsed_ms")) or 0,
            integer(r.get("instruction_index")) or 0,
            integer(r.get("inner_instruction_index")) if r.get("inner_instruction_index") is not None else -1
        ))
        for a, b in zip(rows, rows[1:]):
            chronological_pairs.append((a, b, a["_post"] == b["_pre"]))

    same_slot_mismatch = 0
    different_slot_mismatch = 0
    same_signature_mismatch = 0
    gap_price_moves_bps = []
    for a, b, matched in chronological_pairs:
        if matched:
            continue
        if a.get("slot") == b.get("slot"):
            same_slot_mismatch += 1
        else:
            different_slot_mismatch += 1
        if a.get("signature") == b.get("signature"):
            same_signature_mismatch += 1
        previous_price = a["_post"][0] / a["_post"][1]
        next_pre_price = b["_pre"][0] / b["_pre"][1]
        gap_price_moves_bps.append((next_pre_price / previous_price - 1) * 10000)

    reconnects = []
    if args.events_log:
        for line in args.events_log.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("type") == "parsed_stream_disconnected":
                value = epoch_ms(row.get("at"))
                if value is not None:
                    reconnects.append(value)
    reconnect_windows = {}
    if reconnects:
        for window in (1000, 2000, 5000, 10000, 30000, 60000):
            miss = exact = 0
            for a, b, matched in chronological_pairs:
                midpoint = (epoch_ms(a.get("received_at")) + epoch_ms(b.get("received_at"))) / 2
                if min(abs(midpoint - t) for t in reconnects) <= window:
                    if matched:
                        exact += 1
                    else:
                        miss += 1
            reconnect_windows[str(window)] = {"mismatches": miss, "exact_pairs": exact}

    raw_trade_events = 0
    raw_signatures = 0
    raw_count_mismatches = 0
    if args.raw_transactions:
        for line in args.raw_transactions.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            raw_signatures += 1
            count = sum(
                1 for ix in row.get("parsed_instructions") or []
                if ix.get("programId") == "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
                and ix.get("instructionName") == "TradeEvent"
            )
            raw_trade_events += count
            if count != all_by_signature.get(row.get("signature"), 0):
                raw_count_mismatches += 1

    abs_moves = sorted(abs(x) for x in gap_price_moves_bps)
    result = {
        "input_rows": len(events),
        "valid_price_transitions": len(valid),
        "invalid_or_nonpositive_sol_quote_transitions": invalid,
        "unsupported_non_sol_quote_events": len(unsupported_quote),
        "unsupported_non_sol_quote_mints": len({r.get("mint") for r in unsupported_quote}),
        "unsupported_non_sol_quote_signatures": len({r.get("signature") for r in unsupported_quote}),
        "mints_with_valid_events": len(by_mint),
        "exact_edges": len(edges),
        "events_in_exact_edges": len(linked),
        "isolated_valid_events": len(valid) - len(linked),
        "unique_signatures": len(all_by_signature),
        "valid_unique_signatures": len(by_signature),
        "multi_event_signatures": sum(1 for count in all_by_signature.values() if count > 1),
        "max_trade_events_per_signature": max(all_by_signature.values(), default=0),
        "chronological_adjacent_pairs": len(chronological_pairs),
        "chronological_exact_pairs": sum(1 for _, _, match in chronological_pairs if match),
        "chronological_mismatches": sum(1 for _, _, match in chronological_pairs if not match),
        "same_slot_mismatches": same_slot_mismatch,
        "different_slot_mismatches": different_slot_mismatch,
        "same_signature_mismatches": same_signature_mismatch,
        "gap_implied_price_move_bps": {
            "median_absolute": round(statistics.median(abs_moves), 2) if abs_moves else None,
            "p90_absolute": round(abs_moves[int(0.9 * len(abs_moves)) - 1], 2) if abs_moves else None,
            "share_absolute_gt_100bps": round(sum(x > 100 for x in abs_moves) / len(abs_moves), 4) if abs_moves else None,
            "share_absolute_gt_500bps": round(sum(x > 500 for x in abs_moves) / len(abs_moves), 4) if abs_moves else None,
            "share_absolute_gt_1000bps": round(sum(x > 1000 for x in abs_moves) / len(abs_moves), 4) if abs_moves else None
        },
        "single_event_mints": sum(1 for rows in by_mint.values() if len(rows) == 1),
        "reconnect_count": len(reconnects),
        "reconnect_window_pair_counts": reconnect_windows,
        "raw_transaction_signatures": raw_signatures,
        "raw_trade_event_instruction_count": raw_trade_events,
        "raw_signature_trade_event_count_mismatches": raw_count_mismatches,
        "interpretation": [
            "Exact reserve equality establishes observed continuity only; no missing prices are interpolated.",
            "Chronological adjacency uses slot, local notification receipt offset, and instruction indexes; same-slot ordering is not authoritative when transaction_index is absent.",
            "Raw transaction cross-check covers only transactions retained by the collector's detailed-transaction policy, not every stream notification.",
            "Reconnect proximity is descriptive and does not prove a reconnect caused a missing transition.",
            "Gap-implied price movement is the difference from the previous observed post-state to the next observed event's inferred pre-state; it is not an executable quote."
        ]
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
