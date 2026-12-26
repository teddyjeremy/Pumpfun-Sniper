#!/usr/bin/env python3
"""Backfill one or more disconnected Pump.fun reserve paths with Helius Parsed Events Scan."""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

try:
    from .post_entry_chain_gap_audit import audit_gap, load_jsonl
except ImportError:
    from post_entry_chain_gap_audit import audit_gap, load_jsonl

PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
SCAN_URL = "https://mainnet.helius-rpc.com/v1/parsed-events/scan"


def event_key(row):
    return (
        row.get("mint"), row.get("signature"), row.get("is_buy"),
        str(row.get("sol_amount")), str(row.get("token_amount")),
        str(row.get("virtual_sol_reserves")), str(row.get("virtual_token_reserves")),
    )


def extract_trade_events(transaction, target_mint):
    parsed = transaction.get("parsed") or {}
    signature = transaction.get("signature")
    slot = parsed.get("slot")
    status = "successful" if parsed.get("transactionStatus") == "OK" else "failed"
    instructions = parsed.get("instructions") or []
    trade_instruction = next(
        (ix.get("instructionName") for ix in instructions
         if ix.get("programId") == PUMP_PROGRAM
         and str(ix.get("instructionName", "")).lower() in {
             "buy", "buy_exact_sol_in", "buy_v2", "buy_exact_quote_in_v2",
             "sell", "sell_v2"
         }),
        None,
    )
    output = []
    for ix in instructions:
        if ix.get("programId") != PUMP_PROGRAM or ix.get("instructionName") != "TradeEvent":
            continue
        args = (ix.get("decoded") or {}).get("args") or {}
        mint = args.get("mint") or target_mint
        if mint != target_mint:
            continue
        row = {
            "mint": mint,
            "signature": signature,
            "slot": slot,
            "transaction_index": (parsed.get("transactionIndex")
                                 if parsed.get("transactionIndex") is not None
                                 else transaction.get("transactionIndex")),
            "block_time": parsed.get("blockTime"),
            "received_at": None,
            "elapsed_ms": None,
            "timestamp_basis": "helius_parsed_events_block_time",
            "commitment": "finalized",
            "status": status,
            "classification": ["buy"] if args.get("is_buy") else ["sell"],
            "is_create_transaction": False,
            "instruction_name": "TradeEvent",
            "trade_instruction_name": trade_instruction,
            "program_id": PUMP_PROGRAM,
            "instruction_index": ix.get("instructionIndex"),
            "inner_instruction_index": ix.get("innerInstructionIndex"),
            "user": args.get("user"),
            "quote_mint": args.get("quote_mint"),
            "virtual_quote_reserves": args.get("virtual_quote_reserves"),
            "real_quote_reserves": args.get("real_quote_reserves"),
            "creator": args.get("creator"),
            "trade_event_creator": args.get("creator"),
            "trade_event_creator_semantics": "creator value emitted on this historical TradeEvent; not canonical original-deployer identity",
            "is_buy": args.get("is_buy"),
            "mayhem_mode": args.get("mayhem_mode"),
            "sol_amount": args.get("sol_amount"),
            "token_amount": args.get("token_amount"),
            "quote_amount": args.get("quote_amount"),
            "virtual_sol_reserves": args.get("virtual_sol_reserves"),
            "virtual_token_reserves": args.get("virtual_token_reserves"),
            "real_sol_reserves": args.get("real_sol_reserves"),
            "real_token_reserves": args.get("real_token_reserves"),
            "fee": args.get("fee"),
            "fee_basis_points": args.get("fee_basis_points"),
            "creator_fee": args.get("creator_fee"),
            "creator_fee_basis_points": args.get("creator_fee_basis_points"),
            "buyback_fee": args.get("buyback_fee"),
            "buyback_fee_basis_points": args.get("buyback_fee_basis_points"),
            "cashback": args.get("cashback"),
            "cashback_fee_basis_points": args.get("cashback_fee_basis_points"),
            "holder_rewards": args.get("holder_rewards"),
            "holder_rewards_bps": args.get("holder_rewards_bps"),
            "block0_fee": args.get("block0_fee"),
            "quote_transfer_fee": args.get("quote_transfer_fee"),
            "timestamp": args.get("timestamp"),
        }
        if status == "successful" and row["virtual_sol_reserves"] is not None:
            output.append(row)
    return output


def post_scan(api_key, payload, retries=5):
    request = urllib.request.Request(
        f"{SCAN_URL}?api-key={api_key}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    last_error = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            last_error = RuntimeError(f"Helius HTTP {exc.code}: {body[:1000]}")
            if exc.code not in (429, 500, 502, 503, 504) or attempt == retries - 1:
                raise last_error
            retry_after = exc.headers.get("Retry-After")
            delay = float(retry_after) if retry_after else min(2 ** attempt, 30)
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
            if attempt == retries - 1:
                raise
            time.sleep(min(2 ** attempt, 30))
    raise last_error or RuntimeError("Helius scan failed without a response")


def select_targets(raw_events, replay, max_mints, priority_replay=None, priority_policy="adaptive_trailing_stop_v2"):
    if priority_replay is not None and priority_policy not in priority_replay.get("policies", {}):
        raise ValueError(f"priority policy not found in replay: {priority_policy}")
    gap = audit_gap(raw_events, replay)
    gap_by_mint = {row["mint"]: row for row in gap["rows"]}
    by_mint = {}
    if priority_replay is not None:
        priority_trades = priority_replay["policies"][priority_policy]["trades"]
        for trade in priority_trades:
            if trade.get("status") != "unresolved":
                continue
            mint = trade["mint"]
            gap_row = gap_by_mint.get(mint, {})
            current = by_mint.get(mint)
            candidate = {
                "mint": mint,
                "entry_slot": int(trade["entry_slot"]),
                "later_raw_trade_events": int(gap_row.get("later_raw_trade_events", 0)),
                "existing_post_entry_chain_states": int(trade.get("post_entry_chain_states", 0)),
                "priority_reason": trade.get("reason"),
                "priority_status": trade.get("status"),
            }
            if current is None or candidate["entry_slot"] < current["entry_slot"]:
                by_mint[mint] = candidate
        return sorted(by_mint.values(), key=lambda x: x["entry_slot"])[:max_mints]

    for row in gap["rows"]:
        if (row["continuous_post_entry_chain_states"] == 0
                and row["later_raw_trade_events"] > 0
                and row["direct_successor_candidates"] == 0):
            current = by_mint.get(row["mint"])
            if current is None:
                by_mint[row["mint"]] = {
                    "mint": row["mint"], "entry_slot": row["entry_slot"],
                    "later_raw_trade_events": row["later_raw_trade_events"],
                    "existing_post_entry_chain_states": 0,
                }
            else:
                current["entry_slot"] = min(current["entry_slot"], row["entry_slot"])
                current["later_raw_trade_events"] = max(
                    current["later_raw_trade_events"], row["later_raw_trade_events"])
    return sorted(by_mint.values(),
                  key=lambda x: x["later_raw_trade_events"], reverse=True)[:max_mints]


MAX_SCAN_REQUEST_CREDITS = 25  # Conservative headroom: observed scan request charged 21 credits at a 10,000-tx budget


def scan_target(api_key, target, end_slot, max_pages, max_scanned, max_credits,
                limit, after_signature=None):
    token = None
    rows = []
    pages = 0
    credits = 0
    scanned = 0
    matched = 0
    stopped_on = None
    page_stats = []
    last_scanned_signature = None
    while pages < max_pages and credits + MAX_SCAN_REQUEST_CREDITS <= max_credits:
        payload = {
            "address": target["mint"],
            "match": {"programs": [{"programId": PUMP_PROGRAM}]},
            "slot": {"gte": target["entry_slot"], "lte": end_slot},
            "sortOrder": "asc",
            "commitment": "finalized",
            "status": "succeeded",
            "returnShape": "transactions",
            "limit": limit,
            "budget": {"maxScannedTransactions": max_scanned},
        }
        if token:
            payload["paginationToken"] = token
        elif after_signature:
            payload["afterSignature"] = after_signature
        page = post_scan(api_key, payload)
        pages += 1
        scan = page.get("scan") or {}
        page_credits = int(scan.get("creditsCharged") or 0)
        credits += page_credits
        scanned += int(scan.get("scannedTransactions") or 0)
        matched += int(scan.get("matchedTransactions") or 0)
        stopped_on = scan.get("stoppedOn")
        data = page.get("data") or []
        if data:
            last_scanned_signature = data[-1].get("signature") or last_scanned_signature
        page_stats.append({
            "credits_charged": page_credits,
            "scanned_transactions": int(scan.get("scannedTransactions") or 0),
            "matched_transactions": int(scan.get("matchedTransactions") or 0),
            "stopped_on": stopped_on,
            "last_signature": last_scanned_signature,
        })
        for transaction in data:
            rows.extend(extract_trade_events(transaction, target["mint"]))
        token = page.get("paginationToken")
        if not token:
            break
    return {
        "target": target, "pages": pages, "credits_charged": credits,
        "scanned_transactions": scanned, "matched_transactions": matched,
        "stopped_on": stopped_on or ("credit_guard" if pages == 0 else None),
        "pagination_complete": token is None and pages > 0,
        "next_pagination_token": token,
        "next_after_signature": last_scanned_signature,
        "page_stats": page_stats,
        "trade_event_rows": len(rows), "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--replay-results", required=True)
    parser.add_argument("--priority-results")
    parser.add_argument("--priority-policy", default="adaptive_trailing_stop_v2",
                        help="Policy key used to choose unresolved positions from --priority-results")
    parser.add_argument("--existing-backfill-jsonl")
    parser.add_argument("--after-signature")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-mints", type=int, default=1)
    parser.add_argument("--max-pages-per-mint", type=int, default=10)
    parser.add_argument("--max-scanned-transactions", type=int, default=10000)
    parser.add_argument("--max-credits", type=int, default=120)
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    api_key = os.environ.get("HELIUS_API_KEY")
    if not api_key:
        parser.error("HELIUS_API_KEY is required")
    if min(args.max_mints, args.max_pages_per_mint, args.max_scanned_transactions,
           args.max_credits, args.limit) < 1 or args.limit > 100:
        parser.error("all limits must be positive and limit must be <= 100")

    raw_path = Path(args.trade_events)
    raw_events = load_jsonl(raw_path)
    replay = json.loads(Path(args.replay_results).read_text(encoding="utf-8"))
    priority_replay = (json.loads(Path(args.priority_results).read_text(encoding="utf-8"))
                       if args.priority_results else None)
    targets = select_targets(raw_events, replay, args.max_mints, priority_replay, args.priority_policy)
    if not targets:
        raise SystemExit("No disconnected post-entry reserve paths with later raw TradeEvents were selected.")
    end_slot = max(int(row["slot"]) for row in raw_events)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    existing_backfill = (load_jsonl(Path(args.existing_backfill_jsonl))
                         if args.existing_backfill_jsonl else [])
    recovered = list(existing_backfill)
    known_rows = {event_key(row): row for row in raw_events}
    known_rows.update({event_key(row): row for row in existing_backfill})
    results = []
    credits_total = 0
    for target_index, target in enumerate(targets):
        remaining_credits = args.max_credits - credits_total
        if remaining_credits <= 0:
            break
        result = scan_target(
            api_key, target, end_slot, args.max_pages_per_mint,
            args.max_scanned_transactions, remaining_credits, args.limit,
            args.after_signature if target_index == 0 else None)
        credits_total += result["credits_charged"]
        rows = result.pop("rows")
        new_rows = []
        enriched_duplicates = 0
        for row in rows:
            key = event_key(row)
            existing = known_rows.get(key)
            if existing is not None:
                for field in ("transaction_index", "block_time", "instruction_index",
                              "inner_instruction_index"):
                    if existing.get(field) is None and row.get(field) is not None:
                        existing[field] = row[field]
                        enriched_duplicates += 1
                continue
            known_rows[key] = row
            new_rows.append(row)
        recovered.extend(new_rows)
        result["new_unique_trade_events"] = len(new_rows)
        result["enriched_duplicate_metadata_fields"] = enriched_duplicates
        results.append(result)

    recovered_path = output_dir / "recovered_trade_events.jsonl"
    with recovered_path.open("w", encoding="utf-8") as handle:
        for row in recovered:
            handle.write(json.dumps(row, separators=(",", ":")) + "\n")

    combined_path = output_dir / "combined_trade_events.jsonl"
    with combined_path.open("w", encoding="utf-8") as target_handle:
        for row in raw_events:
            clean_row = {key: value for key, value in row.items() if key != "_source_line"}
            target_handle.write(json.dumps(clean_row, separators=(",", ":")) + chr(10))
        for row in recovered:
            target_handle.write(json.dumps(row, separators=(",", ":")) + chr(10))

    summary = {
        "selected_targets": targets,
        "target_results": results,
        "helius_credits_charged": credits_total,
        "max_credits": args.max_credits,
        "max_mints": args.max_mints,
        "max_pages_per_mint": args.max_pages_per_mint,
        "max_scanned_transactions_per_request": args.max_scanned_transactions,
        "original_trade_event_rows": len(raw_events),
        "previous_backfill_rows": len(existing_backfill),
        "new_unique_trade_event_rows": sum(r.get("new_unique_trade_events", 0) for r in results),
        "recovered_unique_trade_event_rows": len(recovered),
        "combined_trade_event_rows": len(raw_events) + len(recovered),
        "combined_trade_events_path": str(combined_path),
        "notes": [
            "Historical backfill rows retain block time and transaction index only when Helius returns them.",
            "No receipt timestamps are invented for historical events.",
            "Only decoded Pump.fun TradeEvent instructions are appended.",
            "Existing raw rows are preserved unchanged and recovered rows are appended for stable source-line references.",
            "Exact reserve continuity can establish a same-slot successor even when transaction_index is unavailable; receipt-time sorting is never used.",
            "The hard credit guard reserves 25 credits per scan request, covering the observed 21-credit charge at a 10,000-transaction budget.",
            "When resuming, use next_after_signature or next_pagination_token from the prior summary and pass prior recovered rows with --existing-backfill-jsonl.",
            "A recovered event is not accepted as a chain link unless exact virtual reserve transitions match.",
        ],
    }
    (output_dir / "parsed_events_backfill_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "notes"}, indent=2))


if __name__ == "__main__":
    main()
