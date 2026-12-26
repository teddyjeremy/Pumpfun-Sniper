#!/usr/bin/env python3
"""Build descriptive and receipt-time-as-of participant profiles from Pumpfun session artifacts.

This script deliberately does not estimate PnL, beneficial ownership, wallet skill,
creator quality, or causal relationships. Notification receipt time is not block time.
"""
import argparse, csv, glob, json, os
from collections import defaultdict, Counter
from datetime import datetime


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-root", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    trade_files = glob.glob(os.path.join(args.input_root, "*", "trade_events.jsonl"))
    launch_files = glob.glob(os.path.join(args.input_root, "*", "launches.jsonl"))
    if not trade_files or not launch_files:
        raise SystemExit("Expected session subdirectories containing trade_events.jsonl and launches.jsonl")

    wallets = defaultdict(lambda: {"sessions": set(), "mints": set(), "events": 0, "buys": 0, "sells": 0,
                                   "first_seen": None, "last_seen": None, "trade_event_creators": set(),
                                   "roles": set(), "per_session": Counter(), "gross_quote_raw": 0})
    creators = defaultdict(lambda: {"sessions": set(), "mints": set(), "launches": 0, "first_seen": None,
                                    "last_seen": None, "payers": set()})
    launches_by_session_mint = {}
    launches_total = 0
    creator_payer_diff_launches = 0
    creator_payer_comparable = 0
    all_events = []

    for path in launch_files:
        session = os.path.basename(os.path.dirname(path))
        for r in read_jsonl(path):
            launches_total += 1
            mint = r.get("mint")
            launches_by_session_mint[(session, mint)] = r
            declared = r.get("creator_arg") or r.get("creator")
            payer = r.get("create_payer") or r.get("create_user")
            ts = r.get("notification_received_at")
            if declared:
                x = creators[declared]
                x["sessions"].add(session)
                x["mints"].add(mint)
                x["launches"] += 1
                if ts and (x["first_seen"] is None or ts < x["first_seen"]):
                    x["first_seen"] = ts
                if ts and (x["last_seen"] is None or ts > x["last_seen"]):
                    x["last_seen"] = ts
                if payer:
                    x["payers"].add(payer)
            if payer:
                wallets[payer]["roles"].add("create_instruction_user_payer")
            if declared and payer:
                creator_payer_comparable += 1
                if declared != payer:
                    creator_payer_diff_launches += 1

    for path in trade_files:
        session = os.path.basename(os.path.dirname(path))
        for r in read_jsonl(path):
            user = r.get("user")
            if not user:
                continue
            mint = r.get("mint")
            ts = r.get("received_at")
            x = wallets[user]
            x["sessions"].add(session)
            x["mints"].add(mint)
            x["events"] += 1
            x["per_session"][session] += 1
            if r.get("is_buy") is True:
                x["buys"] += 1
            elif r.get("is_buy") is False:
                x["sells"] += 1
            try:
                x["gross_quote_raw"] += int(r.get("quote_amount") or r.get("sol_amount") or 0)
            except (TypeError, ValueError):
                pass
            if r.get("creator"):
                x["trade_event_creators"].add(r["creator"])
            if ts and (x["first_seen"] is None or ts < x["first_seen"]):
                x["first_seen"] = ts
            if ts and (x["last_seen"] is None or ts > x["last_seen"]):
                x["last_seen"] = ts
            if r.get("is_create_transaction"):
                x["roles"].add("appears_in_create_transaction_trade_event")
            all_events.append((ts or "", session, r))

    # Retrospective descriptive wallet profiles; not point-in-time model features.
    with open(os.path.join(args.output_dir, "wallet_profiles_retrospective.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["wallet", "sessions_seen", "distinct_mints", "trade_events", "buys", "sells",
                    "first_seen_receipt_utc", "last_seen_receipt_utc", "distinct_trade_event_creator_values",
                    "role_flags", "per_session_event_counts", "gross_quote_amount_raw_not_pnl"])
        for addr, x in sorted(wallets.items(), key=lambda z: (-z[1]["events"], z[0])):
            w.writerow([addr, len(x["sessions"]), len(x["mints"]), x["events"], x["buys"], x["sells"],
                        x["first_seen"], x["last_seen"], len(x["trade_event_creators"]),
                        "|".join(sorted(x["roles"])),
                        ";".join(f"{k}:{v}" for k, v in sorted(x["per_session"].items())), x["gross_quote_raw"]])

    with open(os.path.join(args.output_dir, "declared_creator_profiles_retrospective.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["declared_creator_arg", "sessions_seen", "launch_records", "distinct_mints",
                    "first_seen_receipt_utc", "last_seen_receipt_utc", "distinct_create_payers"])
        for addr, x in sorted(creators.items(), key=lambda z: (-z[1]["launches"], z[0])):
            w.writerow([addr, len(x["sessions"]), x["launches"], len(x["mints"]),
                        x["first_seen"], x["last_seen"], len(x["payers"])])

    # Same-receipt-time events share the same prior state. This is not chain ordering.
    events_by_time = defaultdict(list)
    for ts, session, r in all_events:
        events_by_time[ts].append((session, r))
    state = defaultdict(lambda: {"events": 0, "buys": 0, "sells": 0, "mints": set(), "first_seen": None})
    with open(os.path.join(args.output_dir, "wallet_event_features_asof_receipt_time.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["signature", "mint", "wallet", "session", "received_at", "slot", "transaction_index",
                    "prior_trade_events_strictly_before_receipt_time", "prior_buy_events", "prior_sell_events",
                    "prior_distinct_mints", "seconds_since_first_seen_receipt", "asof_ordering_warning"])
        for ts in sorted(events_by_time):
            batch = events_by_time[ts]
            for session, r in batch:
                u = r.get("user")
                x = state[u]
                try:
                    age = (datetime.fromisoformat(ts.replace("Z", "+00:00")) -
                           datetime.fromisoformat(x["first_seen"].replace("Z", "+00:00"))).total_seconds() if x["first_seen"] else ""
                except Exception:
                    age = ""
                w.writerow([r.get("signature"), r.get("mint"), u, session, ts, r.get("slot"), r.get("transaction_index"),
                            x["events"], x["buys"], x["sells"], len(x["mints"]), age,
                            "receipt-time only; same-slot execution order unresolved when transaction_index is null"])
            for session, r in batch:
                u = r.get("user")
                x = state[u]
                x["events"] += 1
                if r.get("is_buy") is True:
                    x["buys"] += 1
                elif r.get("is_buy") is False:
                    x["sells"] += 1
                if r.get("mint"):
                    x["mints"].add(r["mint"])
                if x["first_seen"] is None:
                    x["first_seen"] = ts

    per_mint = defaultdict(lambda: {"values": [], "rows": 0})
    comp = Counter()
    for ts, session, r in sorted(all_events, key=lambda x: (x[0], x[1])):
        mint = r.get("mint")
        ev_creator = r.get("creator")
        launch = launches_by_session_mint.get((session, mint), {})
        launch_creator = launch.get("creator_arg") or launch.get("creator")
        if ev_creator:
            q = per_mint[(session, mint)]
            q["rows"] += 1
            q["values"].append((ts, ev_creator))
        if ev_creator and launch_creator:
            comp["rows"] += 1
            if ev_creator == launch_creator:
                comp["match_rows"] += 1
            else:
                comp["mismatch_rows"] += 1

    with open(os.path.join(args.output_dir, "mint_creator_observations.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["session", "mint", "declared_creator_arg", "create_instruction_payer",
                    "trade_event_creator_values_observed", "first_trade_event_creator", "last_trade_event_creator",
                    "trade_event_creator_changed_during_capture", "trade_event_rows"])
        for (session, mint), q in sorted(per_mint.items()):
            launch = launches_by_session_mint.get((session, mint), {})
            vals = [v for _, v in q["values"]]
            w.writerow([session, mint, launch.get("creator_arg") or launch.get("creator"),
                        launch.get("create_payer") or launch.get("create_user"), "|".join(sorted(set(vals))),
                        vals[0], vals[-1], len(set(vals)) > 1, q["rows"]])

    trade_wallets = {r.get("user") for _, _, r in all_events if r.get("user")}
    summary = {
        "sessions": len(trade_files),
        "trade_event_rows": len(all_events),
        "distinct_trade_wallets": len(trade_wallets),
        "wallet_addresses_including_payer_only": len(wallets),
        "trade_wallets_seen_in_2plus_sessions": sum(len(x["sessions"]) >= 2 for x in wallets.values() if x["events"]),
        "trade_wallets_seen_in_3plus_sessions": sum(len(x["sessions"]) >= 3 for x in wallets.values() if x["events"]),
        "trade_wallets_seen_in_all_5_sessions": sum(len(x["sessions"]) == 5 for x in wallets.values() if x["events"]),
        "trade_wallets_on_2plus_mints": sum(len(x["mints"]) >= 2 for x in wallets.values() if x["events"]),
        "trade_wallets_on_5plus_mints": sum(len(x["mints"]) >= 5 for x in wallets.values() if x["events"]),
        "trade_wallets_on_10plus_mints": sum(len(x["mints"]) >= 10 for x in wallets.values() if x["events"]),
        "launch_records": launches_total,
        "distinct_declared_creator_addresses": len(creators),
        "declared_creators_seen_in_2plus_sessions": sum(len(x["sessions"]) >= 2 for x in creators.values()),
        "declared_creators_seen_in_3plus_sessions": sum(len(x["sessions"]) >= 3 for x in creators.values()),
        "declared_creators_seen_in_all_5_sessions": sum(len(x["sessions"]) == 5 for x in creators.values()),
        "launches_where_declared_creator_differs_from_create_payer": creator_payer_diff_launches,
        "launches_with_both_creator_and_payer": creator_payer_comparable,
        "trade_event_creator_vs_declared_creator_rows_comparable": comp["rows"],
        "trade_event_creator_vs_declared_creator_match_rows": comp["match_rows"],
        "trade_event_creator_vs_declared_creator_mismatch_rows": comp["mismatch_rows"],
        "warnings": [
            "Receipt time is not block time or guaranteed execution order.",
            "transaction_index is absent in archived TradeEvents; same-slot order cannot be reconstructed.",
            "Gross amounts are not PnL.",
            "Wallet and creator profiles are retrospective descriptive summaries; use the as-of table for receipt-time-only features.",
            "No beneficial ownership, wallet skill, creator quality, or causal relationship is inferred."
        ]
    }
    with open(os.path.join(args.output_dir, "participant_profile_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
