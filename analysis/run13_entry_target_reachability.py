#!/usr/bin/env python3
"""Run #13 entry-conditioned reachability of a 1.7x net return target.

This is a target-reachability diagnostic, not a trading strategy. It evaluates
predefined 500/1000/1500/2000ms snapshots, waits two slots, and uses only one
exact linear reserve component. A target touch is confirmed by an observed
same-component quote; failure to touch is called a miss only when the component
also supplies a valid mark at/after the full hold deadline.
"""
import argparse
import json
import statistics
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

try:
    from analysis.launch_window_price_path_audit import chain_components
    from analysis.run13_multitime_entry_context_audit import (
        LAMPORTS, STAKE_LAMPORTS, SLIPPAGE_BPS, SNAPSHOTS_MS,
        read_jsonl, parse_time, select_launches, final_transaction_states,
        external_event, snapshot_features, fee_bps, tx_fee, buy_quote, sell_quote,
    )
except ModuleNotFoundError:
    from launch_window_price_path_audit import chain_components
    from run13_multitime_entry_context_audit import (
        LAMPORTS, STAKE_LAMPORTS, SLIPPAGE_BPS, SNAPSHOTS_MS,
        read_jsonl, parse_time, select_launches, final_transaction_states,
        external_event, snapshot_features, fee_bps, tx_fee, buy_quote, sell_quote,
    )

TARGET_MULTIPLE = 1.70
MAX_ENTRY_MS = 10_000
HOLD_WINDOWS_MS = (60_000, 300_000)


def load_rows(launches, trades, started, observation_minutes=6):
    cohort = select_launches(launches, started, window_minutes=10)
    launch_times = {mint: parse_time(row["notification_received_at"])
                    for mint, row in cohort.items()}
    selected, seen, conflicts = [], {}, 0
    for source_line, row in enumerate(trades, 1):
        mint = row.get("mint")
        if mint not in cohort or row.get("status") != "successful" or row.get("mayhem_mode") is True:
            continue
        received = parse_time(row.get("received_at"))
        launched = launch_times[mint]
        if not received or not (launched <= received < launched + timedelta(minutes=observation_minutes)):
            continue
        try:
            x, y, sol, token = map(int, (
                row["virtual_sol_reserves"], row["virtual_token_reserves"],
                row["sol_amount"], row["token_amount"],
            ))
            elapsed_ms, slot = int(row["elapsed_ms"]), int(row["slot"])
        except (KeyError, TypeError, ValueError):
            continue
        pre = (x - sol, y + token) if row.get("is_buy") else (x + sol, y - token)
        post = (x, y)
        if min(*pre, *post) <= 0 or sol <= 0 or token <= 0 or elapsed_ms < 0:
            continue
        item = dict(row)
        item.update({"_source_line": source_line, "elapsed_ms": elapsed_ms,
                     "slot": slot, "sol": sol / LAMPORTS, "pre": pre, "post": post})
        key = (mint, row.get("signature"), row.get("instruction_index"),
               row.get("inner_instruction_index"))
        prior = seen.get(key)
        if prior is None:
            seen[key] = item
            selected.append(item)
        elif (prior["pre"], prior["post"], prior.get("is_buy"),
              prior.get("sol_amount"), prior.get("token_amount")) != (
              pre, post, row.get("is_buy"), row.get("sol_amount"), row.get("token_amount")):
            conflicts += 1
    return cohort, selected, conflicts


def target_path(chain, entry, hold_ms):
    entry_fee, entry_tx_fee = fee_bps(entry), tx_fee(entry)
    if entry_fee is None or entry_tx_fee is None:
        return {"status": "unknown", "reason": "entry_fee_missing"}
    tokens = buy_quote(STAKE_LAMPORTS, *entry["post"], entry_fee)
    if not tokens:
        return {"status": "unknown", "reason": "entry_quote_failed"}

    deadline = int(entry["elapsed_ms"]) + hold_ms
    max_multiple = None
    max_net_pct = None
    max_mark_ms = None
    deadline_mark = False
    deadline_mark_multiple = None
    first_target_ms = None
    first_stop_ms = None
    marks = 0
    for row in chain:
        elapsed = int(row["elapsed_ms"])
        if elapsed <= int(entry["elapsed_ms"]) or int(row["slot"]) <= int(entry["slot"]):
            continue
        is_deadline_mark = elapsed >= deadline
        exit_tx_fee = tx_fee(row)
        proceeds = sell_quote(tokens, row)
        if exit_tx_fee is None or proceeds is None:
            # The first observed state at/after the deadline is the time-exit
            # candidate. If its fee/quote is unavailable, do not skip forward
            # and substitute a later state.
            if is_deadline_mark:
                break
            continue
        net_multiple = (proceeds - entry_tx_fee - exit_tx_fee) / STAKE_LAMPORTS
        net_pct = (net_multiple - 1) * 100
        if is_deadline_mark:
            deadline_mark = True
            deadline_mark_multiple = net_multiple
            # A valid quote exactly at the deadline is inside the hold window;
            # a quote observed later is only a delayed time-exit mark.
            if elapsed == deadline:
                if net_multiple >= TARGET_MULTIPLE and first_target_ms is None:
                    first_target_ms = elapsed
                if net_multiple <= 0.95 and first_stop_ms is None:
                    first_stop_ms = elapsed
                max_multiple, max_net_pct, max_mark_ms = net_multiple, net_pct, elapsed
                marks += 1
            break
        marks += 1
        if net_multiple >= TARGET_MULTIPLE and first_target_ms is None:
            first_target_ms = elapsed
        if net_multiple <= 0.95 and first_stop_ms is None:
            first_stop_ms = elapsed
        if max_multiple is None or net_multiple > max_multiple:
            max_multiple, max_net_pct, max_mark_ms = net_multiple, net_pct, elapsed

    if max_multiple is not None and max_multiple >= TARGET_MULTIPLE:
        status = "reached_1_7x"
    elif deadline_mark:
        status = "not_reached_with_full_deadline_mark"
    else:
        status = "unknown_incomplete_chain"
    if first_target_ms is not None and first_stop_ms is not None:
        target_order = "target_before_stop" if first_target_ms < first_stop_ms else (
            "stop_before_target" if first_stop_ms < first_target_ms else "same_mark"
        )
    elif first_target_ms is not None:
        target_order = "target_without_prior_stop"
    elif first_stop_ms is not None:
        target_order = "stop_without_target"
    else:
        target_order = "neither_observed"
    return {
        "status": status, "max_net_multiple": max_multiple,
        "max_net_pct": max_net_pct, "max_mark_ms": max_mark_ms,
        "first_target_ms": first_target_ms, "first_stop_ms": first_stop_ms,
        "target_order": target_order,
        "deadline_ms": deadline, "deadline_mark": deadline_mark,
        "deadline_mark_net_multiple": deadline_mark_multiple,
        "valid_forward_marks_before_deadline": marks,
    }


def audit(launches_path, trades_path, events_path):
    launches = list(read_jsonl(launches_path))
    trades = list(read_jsonl(trades_path))
    events = list(read_jsonl(events_path))
    started = next((row for row in events if row.get("type") == "collector_started"), None)
    if not started:
        raise ValueError("events file has no collector_started record")
    cohort, rows, duplicate_conflicts = load_rows(launches, trades, started, observation_minutes=6)
    by_mint = defaultdict(list)
    for row in rows:
        by_mint[row["mint"]].append(row)

    chains, fragmented = {}, 0
    for mint, mint_rows in by_mint.items():
        components = chain_components(mint_rows)
        if len(components) != 1 or components[0][0] != "linear":
            fragmented += 1
            continue
        full_chain = [mint_rows[index] for index in components[0][1]]
        executable = final_transaction_states(full_chain)
        if any(int(a["elapsed_ms"]) > int(b["elapsed_ms"])
               for a, b in zip(executable, executable[1:])):
            fragmented += 1
            continue
        chains[mint] = {"events": full_chain, "states": executable}

    per_snapshot = {}
    for snapshot_ms in SNAPSHOTS_MS:
        outcomes = {}
        counts = Counter()
        for mint, chain_data in chains.items():
            chain, flow_events = chain_data["states"], chain_data["events"]
            feature = snapshot_features(chain, flow_events, cohort[mint], snapshot_ms)
            if feature is None:
                counts["no_snapshot"] += 1
                continue
            snapshot_slot = feature["snapshot_slot"]
            entry = next((row for row in chain
                          if snapshot_ms < int(row["elapsed_ms"]) < MAX_ENTRY_MS
                          and int(row["slot"]) >= snapshot_slot + 2
                          and external_event(row, cohort[mint])
                          and row.get("is_buy")), None)
            if entry is None:
                counts["no_eligible_entry"] += 1
                continue
            result = {"entry_ms": int(entry["elapsed_ms"]),
                      "entry_slot": int(entry["slot"]),
                      "entry_signature": entry.get("signature")}
            for hold_ms in HOLD_WINDOWS_MS:
                result[str(hold_ms)] = target_path(chain, entry, hold_ms)
                counts[f"{hold_ms}:{result[str(hold_ms)]['status']}"] += 1
            outcomes[mint] = result

        summary = {}
        for hold_ms in HOLD_WINDOWS_MS:
            key = str(hold_ms)
            values = [row[key]["max_net_multiple"] for row in outcomes.values()
                      if row[key]["max_net_multiple"] is not None]
            summary[key] = {
                "entries": len(outcomes),
                "reached_1_7x": sum(row[key]["status"] == "reached_1_7x" for row in outcomes.values()),
                "reached_1_7x_before_minus_5pct_stop": sum(row[key]["target_order"] in {"target_before_stop", "target_without_prior_stop"} for row in outcomes.values()),
                "reached_1_7x_after_minus_5pct_stop": sum(row[key]["target_order"] == "stop_before_target" for row in outcomes.values()),
                "reached_1_7x_same_mark_as_stop": sum(row[key]["target_order"] == "same_mark" for row in outcomes.values()),
                "minus_5pct_stop_without_1_7x": sum(row[key]["target_order"] == "stop_without_target" for row in outcomes.values()),
                "not_reached_with_full_deadline_mark": sum(row[key]["status"] == "not_reached_with_full_deadline_mark" for row in outcomes.values()),
                "unknown_incomplete_chain": sum(row[key]["status"] == "unknown_incomplete_chain" for row in outcomes.values()),
                "unknown_entry_or_quote": sum(row[key]["status"] == "unknown" for row in outcomes.values()),
                "median_max_net_multiple": statistics.median(values) if values else None,
                "p90_max_net_multiple": sorted(values)[int(0.9 * (len(values)-1))] if values else None,
            }
        per_snapshot[str(snapshot_ms)] = {
            "entry_count": len(outcomes),
            "no_entry_or_snapshot": dict(counts),
            "summary_by_hold_ms": summary,
            "outcomes": outcomes,
        }

    common = set.intersection(*[
        set(per_snapshot[str(t)]["outcomes"]) for t in SNAPSHOTS_MS
    ]) if per_snapshot else set()
    matched = {}
    for hold_ms in HOLD_WINDOWS_MS:
        key = str(hold_ms)
        matched[key] = {
            "mints_with_entry_at_all_snapshots": len(common),
            "reached_1_7x_by_snapshot": {
                str(t): sum(
                    per_snapshot[str(t)]["outcomes"][mint][key]["status"] == "reached_1_7x"
                    for mint in common
                ) for t in SNAPSHOTS_MS
            },
            "median_max_net_multiple_by_snapshot": {
                str(t): statistics.median([
                    per_snapshot[str(t)]["outcomes"][mint][key]["max_net_multiple"]
                    for mint in common
                    if per_snapshot[str(t)]["outcomes"][mint][key]["max_net_multiple"] is not None
                ]) if any(per_snapshot[str(t)]["outcomes"][mint][key]["max_net_multiple"] is not None for mint in common) else None
                for t in SNAPSHOTS_MS
            },
        }

    return {
        "cohort_launches_with_full_10m_observation": len(cohort),
        "trade_rows_in_first_6m": len(rows),
        "mints_with_trade_rows": len(by_mint),
        "single_linear_chains": len(chains),
        "fragmented_or_ambiguous_mints": fragmented,
        "conflicting_duplicate_keys": duplicate_conflicts,
        "target_net_multiple": TARGET_MULTIPLE,
        "snapshot_times_ms": list(SNAPSHOTS_MS),
        "hold_windows_ms": list(HOLD_WINDOWS_MS),
        "matched_entry_mints_all_snapshots": len(common),
        "matched_target_results": matched,
        "per_snapshot": per_snapshot,
        "assumptions": {
            "entry": "first external buy after snapshot, at least two slots after latest snapshot state, strictly before 10 seconds",
            "target": "maximum net sell multiple >= 1.70x within 60s or 300s from entry",
            "fees": "protocol + creator bps and transaction_fee_lamports from each TradeEvent",
            "slippage": "100 bps adverse haircut on both buy and sell",
            "stake_usd": 1, "sol_usd": 58,
            "cohort": "non-Mayhem launches with at least 10 minutes of follow-up in Run 13",
            "research_only": True,
        },
        "limitations": [
            "A target touch is confirmed only by a valid observed state in the entry's exact linear reserve component.",
            "A non-touch is conclusive only when that component contains a valid mark at/after the full deadline; otherwise it is unknown.",
            "Constant-product reserve quotes are approximations, not SDK-exact fills.",
            "Priority fees, ATA/rent, buyback/cashback/transfer fees and execution latency are not modelled.",
            "Run 13 is one collection; this is exploratory, not independent validation.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--launches", required=True)
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--events", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = audit(args.launches, args.trade_events, args.events)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cohort": result["cohort_launches_with_full_10m_observation"],
                      "single_linear_chains": result["single_linear_chains"],
                      "matched_entry_mints_all_snapshots": result["matched_entry_mints_all_snapshots"],
                      "matched_target_results": result["matched_target_results"]}, indent=2))


if __name__ == "__main__":
    main()
