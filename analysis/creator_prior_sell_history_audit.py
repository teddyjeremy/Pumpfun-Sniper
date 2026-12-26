#!/usr/bin/env python3
"""Point-in-time creator sell-history audit across session 4 -> session 5."""
import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def event_key(event):
    return (
        event.get("mint"), event.get("signature"), event.get("instruction_index"),
        event.get("inner_instruction_index"), event.get("user"), event.get("is_buy"),
        event.get("sol_amount"), event.get("token_amount"),
    )


def load_session(launch_path, event_path):
    launches = [row for row in read_jsonl(launch_path) if row.get("mint")]
    unique = {}
    for event in read_jsonl(event_path):
        unique.setdefault(event_key(event), event)
    events_by_mint = defaultdict(list)
    for event in unique.values():
        events_by_mint[event.get("mint")].append(event)

    profiles = {}
    for launch in launches:
        mint = launch["mint"]
        creator = launch.get("creator")
        matched = bool(creator and launch.get("create_user") and creator == launch.get("create_user"))
        if not matched:
            profiles[mint] = None
            continue
        launch_slot = int(launch["slot"]) if launch.get("slot") is not None else None
        creator_events = [
            event for event in events_by_mint.get(mint, [])
            if event.get("user") == creator and event.get("slot") is not None
        ]
        sells = [
            event for event in creator_events
            if not event.get("is_buy")
            and launch_slot is not None
            and int(event["slot"]) > launch_slot
        ]
        first_sell = min(
            sells,
            key=lambda event: (
                int(event["elapsed_ms"]) if event.get("elapsed_ms") is not None else 10**18,
                int(event["slot"]),
            ),
            default=None,
        )
        profiles[mint] = {
            "creator": creator,
            "identity_match": True,
            "launch_slot": launch_slot,
            "sold": bool(sells),
            "sell_events": len(sells),
            "sell_sol": sum(int(event.get("sol_amount") or 0) for event in sells) / 1e9,
            "sell_tokens": sum(int(event.get("token_amount") or 0) for event in sells),
            "first_sell_slot": int(first_sell["slot"]) if first_sell else None,
            "first_sell_elapsed_ms": (
                int(first_sell["elapsed_ms"])
                if first_sell and first_sell.get("elapsed_ms") is not None else None
            ),
            "creator_events": creator_events,
        }
    return launches, events_by_mint, profiles, len(unique)


def build_history(session4_launches, session4_profiles, session5_launches, session5_profiles):
    s4_by_creator = defaultdict(list)
    s5_by_creator = defaultdict(list)
    for launch in session4_launches:
        profile = session4_profiles.get(launch["mint"])
        if profile and profile["launch_slot"] is not None:
            s4_by_creator[profile["creator"]].append(launch)
    for launch in session5_launches:
        profile = session5_profiles.get(launch["mint"])
        if profile and profile["launch_slot"] is not None:
            s5_by_creator[profile["creator"]].append(launch)
    for grouped in (s4_by_creator, s5_by_creator):
        for creator in grouped:
            grouped[creator].sort(key=lambda launch: int(launch["slot"]))

    history = {"s4": {}, "s5": {}}
    for launch in session4_launches:
        profile = session4_profiles.get(launch["mint"])
        if not profile:
            continue
        creator = profile["creator"]
        prior = [
            item for item in s4_by_creator[creator]
            if int(item["slot"]) < int(launch["slot"])
        ]
        prior_sold = sum(bool(session4_profiles[item["mint"]]["sold"]) for item in prior)
        history["s4"][launch["mint"]] = {
            "creator": creator,
            "prior_launches": len(prior),
            "prior_sold_launches": prior_sold,
            "prior_sell_rate": prior_sold / len(prior) if prior else None,
        }

    for launch in session5_launches:
        profile = session5_profiles.get(launch["mint"])
        if not profile:
            continue
        creator = profile["creator"]
        prior4 = s4_by_creator.get(creator, [])
        prior5 = [
            item for item in s5_by_creator.get(creator, [])
            if int(item["slot"]) < int(launch["slot"])
        ]
        prior = prior4 + prior5
        prior_sold = (
            sum(bool(session4_profiles[item["mint"]]["sold"]) for item in prior4)
            + sum(bool(session5_profiles[item["mint"]]["sold"]) for item in prior5)
        )
        history["s5"][launch["mint"]] = {
            "creator": creator,
            "prior_launches": len(prior),
            "prior_sold_launches": prior_sold,
            "prior_sell_rate": prior_sold / len(prior) if prior else None,
        }
    return history


def group_summary(rows):
    total = len(rows)
    current_sells = [row for row in rows if row["current_sold"]]
    creators = {row["creator"] for row in rows}
    selling_creators = {row["creator"] for row in current_sells}
    first_sell_times = [
        row["first_sell_elapsed_ms"] for row in current_sells
        if row["first_sell_elapsed_ms"] is not None
    ]
    return {
        "launches": total,
        "unique_creators": len(creators),
        "current_creator_sells": len(current_sells),
        "current_creator_sell_rate": len(current_sells) / total if total else None,
        "unique_creators_with_current_sell": len(selling_creators),
        "median_first_sell_elapsed_ms": (
            statistics.median(first_sell_times) if first_sell_times else None
        ),
        "current_sells_within_2s": sum(value <= 2000 for value in first_sell_times),
        "current_sells_within_10s": sum(value <= 10000 for value in first_sell_times),
        "current_sells_without_elapsed_ms": len(current_sells) - len(first_sell_times),
    }


def summarize_session(session, launches, profiles, history):
    valid = []
    for launch in launches:
        profile = profiles.get(launch["mint"])
        prior = history[session].get(launch["mint"])
        if profile is None or prior is None:
            continue
        valid.append({
            "mint": launch["mint"],
            "creator": profile["creator"],
            "prior_launches": prior["prior_launches"],
            "prior_sold_launches": prior["prior_sold_launches"],
            "prior_sell_rate": prior["prior_sell_rate"],
            "current_sold": profile["sold"],
            "current_sell_sol": profile["sell_sol"],
            "current_sell_events": profile["sell_events"],
            "first_sell_elapsed_ms": profile["first_sell_elapsed_ms"],
        })

    groups = {
        "prior_seller": [row for row in valid if row["prior_launches"] > 0 and row["prior_sold_launches"] > 0],
        "repeat_never_sold": [row for row in valid if row["prior_launches"] > 0 and row["prior_sold_launches"] == 0],
        "first_time_creator": [row for row in valid if row["prior_launches"] == 0],
    }
    bins = {
        "prior_sell_rate_0_to_25pct": [
            row for row in valid if row["prior_sell_rate"] is not None
            and 0 < row["prior_sell_rate"] <= 0.25
        ],
        "prior_sell_rate_25_to_50pct": [
            row for row in valid if row["prior_sell_rate"] is not None
            and 0.25 < row["prior_sell_rate"] <= 0.50
        ],
        "prior_sell_rate_50_to_75pct": [
            row for row in valid if row["prior_sell_rate"] is not None
            and 0.50 < row["prior_sell_rate"] <= 0.75
        ],
        "prior_sell_rate_75_to_100pct": [
            row for row in valid if row["prior_sell_rate"] is not None
            and 0.75 < row["prior_sell_rate"] <= 1.0
        ],
    }
    return {
        "valid_identity_launches": len(valid),
        "groups": {name: group_summary(rows) for name, rows in groups.items()},
        "prior_sell_rate_bins": {name: group_summary(rows) for name, rows in bins.items()},
        "rows": valid,
    }


def gated_entry_creator_history(session, replay_path, launches, events_by_mint, profiles, history):
    with open(replay_path, encoding="utf-8") as handle:
        replay = json.load(handle)
    trades = replay["policies"]["adaptive_combined_v3"]["trades"]
    launches_by_mint = {row["mint"]: row for row in launches}
    output = []
    for trade in trades:
        mint = trade.get("mint")
        launch = launches_by_mint.get(mint, {})
        profile = profiles.get(mint)
        prior = history[session].get(mint)
        if not profile or not prior:
            output.append({
                "mint": mint,
                "status": trade.get("status"),
                "exit_net_pct": trade.get("exit_net_pct"),
                "creator_history": "unknown_identity_or_history",
            })
            continue
        creator = profile["creator"]
        entry_slot = trade.get("entry_slot")
        creator_events = [
            event for event in events_by_mint.get(mint, [])
            if event.get("user") == creator and event.get("slot") is not None
        ]
        pre_entry_sells = [
            event for event in creator_events
            if not event.get("is_buy")
            and entry_slot is not None
            and int(event["slot"]) < int(entry_slot)
        ]
        pre_entry_sells_elapsed = [
            int(event["elapsed_ms"]) for event in pre_entry_sells
            if event.get("elapsed_ms") is not None
        ]
        output.append({
            "mint": mint,
            "status": trade.get("status"),
            "exit_net_pct": trade.get("exit_net_pct"),
            "creator_prior_launches": prior["prior_launches"],
            "creator_prior_sold_launches": prior["prior_sold_launches"],
            "creator_prior_sell_rate": prior["prior_sell_rate"],
            "creator_current_sold": profile["sold"],
            "creator_pre_entry_sell_sol": sum(
                int(event.get("sol_amount") or 0) for event in pre_entry_sells
            ) / 1e9,
            "creator_pre_entry_sell_events": len(pre_entry_sells),
            "creator_first_pre_entry_sell_elapsed_ms": (
                min(pre_entry_sells_elapsed) if pre_entry_sells_elapsed else None
            ),
            "entry_ms": trade.get("entry_ms"),
            "entry_slot": entry_slot,
            "creator_total_current_sell_sol": profile["sell_sol"],
        })
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session4-launches", required=True)
    parser.add_argument("--session4-events", required=True)
    parser.add_argument("--session5-launches", required=True)
    parser.add_argument("--session5-events", required=True)
    parser.add_argument("--session4-gated-replay", required=True)
    parser.add_argument("--session5-gated-replay", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    s4_launches, s4_events, s4_profiles, s4_unique = load_session(
        args.session4_launches, args.session4_events
    )
    s5_launches, s5_events, s5_profiles, s5_unique = load_session(
        args.session5_launches, args.session5_events
    )
    history = build_history(s4_launches, s4_profiles, s5_launches, s5_profiles)
    summary4 = summarize_session("s4", s4_launches, s4_profiles, history)
    summary5 = summarize_session("s5", s5_launches, s5_profiles, history)

    output = {
        "method": {
            "creator_identity": "launch creator and create_user must match",
            "session4_history": "strictly earlier session-4 launch slots only",
            "session5_history": "all confirmed session-4 launches plus strictly earlier session-5 launch slots",
            "current_creator_sell": "at least one creator sell in a slot strictly after that launch slot",
            "same_slot_launch_events": "not counted as prior; transaction order unavailable",
            "point_in_time": True,
            "no_causal_claim": True,
        },
        "sessions": {
            "s4": {
                "launch_records": len(s4_launches),
                "unique_trade_events": s4_unique,
                "creator_history": summary4,
                "gated_entry_creator_history": gated_entry_creator_history(
                    "s4", args.session4_gated_replay, s4_launches, s4_events, s4_profiles, history
                ),
            },
            "s5": {
                "launch_records": len(s5_launches),
                "unique_trade_events": s5_unique,
                "creator_history": summary5,
                "gated_entry_creator_history": gated_entry_creator_history(
                    "s5", args.session5_gated_replay, s5_launches, s5_events, s5_profiles, history
                ),
            },
        },
    }
    Path(args.output).write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        session: {
            "groups": data["creator_history"]["groups"],
            "gated_entries": data["gated_entry_creator_history"],
        }
        for session, data in output["sessions"].items()
    }, indent=2))


if __name__ == "__main__":
    main()
