#!/usr/bin/env python3
"""Per-launch observation-window and trade-data completeness audit for Parsed Streams."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON in {path}:{line_no}: {exc}") from exc


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def audit(launches_path, trade_events_path, events_path, raw_transactions_path=None):
    launches = list(read_jsonl(launches_path))
    trades = list(read_jsonl(trade_events_path))
    events = list(read_jsonl(events_path))
    raw = list(read_jsonl(raw_transactions_path)) if raw_transactions_path else []

    started = next((x for x in events if x.get("type") == "collector_started"), None)
    if not started:
        raise ValueError("events.jsonl has no collector_started event")
    collector_start = parse_time(started["started_at"])
    deadline = parse_time(started.get("collection_deadline_at"))
    if deadline is None:
        deadline = collector_start + timedelta(minutes=int(started["duration_minutes"]))

    decisions = {
        x["mint"]: x for x in events
        if x.get("type") == "launch_filter_decision" and x.get("mint")
    }
    trade_by_mint = defaultdict(list)
    for row in trades:
        if row.get("mint"):
            trade_by_mint[row["mint"]].append(row)
    raw_signatures = {
        row.get("signature") or (row.get("transaction") or {}).get("signature")
        for row in raw
    } - {None}

    per_launch = []
    for launch in launches:
        mint = launch.get("mint")
        launched_at = parse_time(launch.get("notification_received_at"))
        window_end = launched_at + timedelta(minutes=10) if launched_at else None
        window_complete = bool(window_end and window_end <= deadline)
        all_rows = trade_by_mint.get(mint, [])
        window_rows = [
            row for row in all_rows
            if launched_at and (received := parse_time(row.get("received_at"))) is not None
            and launched_at <= received < window_end
        ]
        signatures = {x.get("signature") for x in window_rows if x.get("signature")}
        decision = decisions.get(mint)
        per_launch.append({
            "mint": mint,
            "launch_signature": launch.get("signature"),
            "launched_at": launch.get("notification_received_at"),
            "mayhem_mode": launch.get("mayhem_mode"),
            "ten_minute_window_complete": window_complete,
            "launch_filter_decision": decision.get("passed") if decision else None,
            "filter_version": decision.get("filter_version") if decision else None,
            "filter_elapsed_ms": decision.get("decision_elapsed_ms") if decision else None,
            "filter_buys_2s": decision.get("successful_buy_transactions_2s") if decision else None,
            "filter_distinct_buyers_2s": decision.get("distinct_buyers_2s") if decision else None,
            "filter_sells_2s": decision.get("successful_sell_transactions_2s") if decision else None,
            "trade_rows_first_10m": len(window_rows),
            "unique_trade_signatures_first_10m": len(signatures),
            "buys_first_10m": sum(x.get("is_buy") is True for x in window_rows),
            "sells_first_10m": sum(x.get("is_buy") is False for x in window_rows),
            "distinct_users_first_10m": len({x.get("user") for x in window_rows if x.get("user")}),
            "fee_rows_first_10m": sum(x.get("transaction_fee_lamports") is not None for x in window_rows),
            "reserve_complete_rows_first_10m": sum(all(
                x.get(k) is not None for k in (
                    "virtual_sol_reserves", "virtual_token_reserves",
                    "real_sol_reserves", "real_token_reserves"
                )
            ) for x in window_rows),
            "raw_transaction_signatures_matched_first_10m": len(signatures & raw_signatures),
            "trade_rows_all_observed": len(all_rows),
        })

    non_mayhem = [x for x in per_launch if x["mayhem_mode"] is False]
    full = [x for x in non_mayhem if x["ten_minute_window_complete"]]
    late = [x for x in non_mayhem if not x["ten_minute_window_complete"]]
    passed = [x for x in decisions.values() if x.get("passed") is True]
    failed = [x for x in decisions.values() if x.get("passed") is False]
    full_passed = [x for x in full if x["launch_filter_decision"] is True]
    full_failed = [x for x in full if x["launch_filter_decision"] is False]

    connections = [x for x in events if x.get("type") == "parsed_stream_connected"]
    disconnects = [x for x in events if x.get("type") == "parsed_stream_disconnected"]
    gaps = []
    for disconnected in disconnects:
        at = parse_time(disconnected.get("at"))
        following = [parse_time(x.get("connected_at")) for x in connections
                     if parse_time(x.get("connected_at")) and parse_time(x.get("connected_at")) > at]
        if at and following:
            gaps.append((min(following) - at).total_seconds())

    return {
        "collector": {
            "started_at": started.get("started_at"),
            "collection_deadline_at": deadline.isoformat(),
            "planned_duration_minutes": started.get("duration_minutes"),
            "connections": len(connections),
            "reconnects": len(disconnects),
            "measured_reconnect_gap_seconds": [round(x, 3) for x in gaps],
            "total_measured_reconnect_gap_seconds": round(sum(gaps), 3),
            "window_rule": "A launch has a nominal complete first-10-minute window when launch receipt time + 10 minutes is at or before the collection deadline. The completion tail is excluded.",
        },
        "launches": {
            "total": len(launches),
            "mayhem_excluded": sum(x.get("mayhem_mode") is True for x in launches),
            "non_mayhem": len(non_mayhem),
            "non_mayhem_full_10m_window": len(full),
            "non_mayhem_late_or_incomplete_window": len(late),
            "full_window_with_trade_events": sum(x["trade_rows_first_10m"] > 0 for x in full),
            "full_window_without_trade_events": sum(x["trade_rows_first_10m"] == 0 for x in full),
        },
        "filter": {
            "decisions": len(decisions),
            "passed": len(passed),
            "failed": len(failed),
            "passed_with_full_10m_window": len(full_passed),
            "failed_with_full_10m_window": len(full_failed),
            "non_mayhem_launches_without_decision": len(non_mayhem) - len(decisions),
        },
        "full_window_trade_activity": {
            "trade_event_rows": sum(x["trade_rows_first_10m"] for x in full),
            "unique_trade_signatures": sum(x["unique_trade_signatures_first_10m"] for x in full),
            "buys": sum(x["buys_first_10m"] for x in full),
            "sells": sum(x["sells_first_10m"] for x in full),
            "mints_with_1_trade": sum(x["trade_rows_first_10m"] == 1 for x in full),
            "mints_with_2_to_9_trades": sum(2 <= x["trade_rows_first_10m"] <= 9 for x in full),
            "mints_with_10_plus_trades": sum(x["trade_rows_first_10m"] >= 10 for x in full),
            "trade_rows_with_fee": sum(x["fee_rows_first_10m"] for x in full),
            "trade_rows_with_complete_reserve_tuple": sum(x["reserve_complete_rows_first_10m"] for x in full),
            "trade_signatures_joined_to_raw_transactions": sum(x["raw_transaction_signatures_matched_first_10m"] for x in full),
        },
        "per_launch": per_launch,
        "limitations": [
            "Receipt timestamps are local confirmed-notification receipt times, not exact chain execution timestamps.",
            "Nominally complete windows include brief Parsed Streams reconnect gaps; inspect them before treating windows as perfectly continuous.",
            "No TradeEvents means no matching Pump.fun TradeEvent was observed in the captured window; it does not prove inactivity on other venues.",
            "The launch filter is a collection-retention screen, not a security, quality, or profitability label.",
            "Raw transaction signature joins do not provide complete transaction metadata for every TradeEvent.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launches", required=True)
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--events", required=True)
    parser.add_argument("--raw-transactions")
    parser.add_argument("--output", required=True)
    parser.add_argument("--csv-output")
    args = parser.parse_args()
    result = audit(args.launches, args.trade_events, args.events, args.raw_transactions)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.csv_output:
        rows = result["per_launch"]
        with Path(args.csv_output).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else [])
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps({k: v for k, v in result.items() if k != "per_launch"}, indent=2))


if __name__ == "__main__":
    main()
