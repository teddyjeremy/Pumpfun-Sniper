#!/usr/bin/env python3
"""Audit launch-creator inventory and sell pressure around gated entries."""
import argparse
import json
import statistics
from collections import defaultdict, Counter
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


def load_unique_events(path):
    unique = {}
    for event in read_jsonl(path):
        unique.setdefault(event_key(event), event)
    by_mint = defaultdict(list)
    for event in unique.values():
        by_mint[event.get("mint")].append(event)
    return by_mint, len(unique)


def load_launches(path):
    return {row["mint"]: row for row in read_jsonl(path) if row.get("mint")}


def load_chains(path):
    return {row["component_id"]: row["events"] for row in read_jsonl(path)}


def creator_identity(launch):
    creator = launch.get("creator")
    create_user = launch.get("create_user")
    return creator, bool(creator and create_user and creator == create_user)


def summarize_group(rows):
    resolved = [row for row in rows if row["status"] == "resolved" and row["exit_net_pct"] is not None]
    returns = [row["exit_net_pct"] for row in resolved]
    return {
        "entries": len(rows),
        "resolved": len(resolved),
        "unresolved": sum(row["status"] == "unresolved" for row in rows),
        "capacity_abstained": sum(
            row["status"] == "abstained"
            and row.get("reason") == "portfolio_concurrent_position_cap"
            for row in rows
        ),
        "wins": sum(value > 0 for value in returns),
        "losses": sum(value < 0 for value in returns),
        "mean_net_pct": statistics.mean(returns) if returns else None,
        "median_net_pct": statistics.median(returns) if returns else None,
        "worst_net_pct": min(returns) if returns else None,
    }


def analyze_session(session, launches_path, events_path, chains_path, replay_path):
    launches = load_launches(launches_path)
    events_by_mint, unique_event_count = load_unique_events(events_path)
    chains = load_chains(chains_path)
    with open(replay_path, encoding="utf-8") as handle:
        replay = json.load(handle)

    creator_sold_launches = 0
    creator_traded_launches = 0
    identity_matched_launches = 0
    identity_mismatched_launches = 0
    for mint, launch in launches.items():
        creator, matched = creator_identity(launch)
        if matched:
            identity_matched_launches += 1
        else:
            identity_mismatched_launches += 1
        if not creator:
            continue
        creator_events = [e for e in events_by_mint.get(mint, []) if e.get("user") == creator]
        if creator_events:
            creator_traded_launches += 1
        if any(not e.get("is_buy") for e in creator_events):
            creator_sold_launches += 1

    trades = replay["policies"]["adaptive_combined_v3"]["trades"]
    rows = []
    for trade in trades:
        mint = trade.get("mint")
        launch = launches.get(mint, {})
        creator, matched = creator_identity(launch)
        creator_events = [
            event for event in events_by_mint.get(mint, [])
            if creator and event.get("user") == creator
        ]
        entry_slot = trade.get("entry_slot")
        pre_entry = [
            event for event in creator_events
            if entry_slot is not None and event.get("slot") is not None
            and int(event["slot"]) < int(entry_slot)
        ]
        pre_buys = [event for event in pre_entry if event.get("is_buy")]
        pre_sells = [event for event in pre_entry if not event.get("is_buy")]
        pre_token_position = sum(
            int(event.get("token_amount") or 0) * (1 if event.get("is_buy") else -1)
            for event in pre_entry
        )
        pre_sol_position = sum(
            int(event.get("sol_amount") or 0) * (1 if event.get("is_buy") else -1)
            for event in pre_entry
        )

        chain = chains.get(trade.get("chain_id"), [])
        trigger = trade.get("trigger") or {}
        trigger_index = trigger.get("trigger_index")
        trigger_slot = trigger.get("trigger_slot")
        creator_sells_after_entry_through_trigger = []
        creator_sells_after_trigger = []
        trigger_slot_sells = []
        entry_index = next(
            (index for index, event in enumerate(chain)
             if event.get("input_line") == trade.get("entry_source_line")),
            None,
        )
        if entry_index is None and entry_slot is not None:
            entry_index = next(
                (index for index, event in enumerate(chain)
                 if event.get("slot") is not None and int(event["slot"]) >= int(entry_slot)),
                None,
            )
        if creator and trigger_index is not None:
            for index, event in enumerate(chain):
                if event.get("user") != creator or event.get("is_buy"):
                    continue
                if entry_index is not None and entry_index <= index <= trigger_index:
                    creator_sells_after_entry_through_trigger.append(event)
                elif index > trigger_index:
                    creator_sells_after_trigger.append(event)
                if trigger_slot is not None and event.get("slot") == trigger_slot:
                    trigger_slot_sells.append(event)

        trigger_slot_total_sell_sol = sum(
            int(event.get("sol_amount") or 0)
            for event in chain
            if trigger_slot is not None and event.get("slot") == trigger_slot
            and not event.get("is_buy")
        )
        creator_trigger_sell_sol = sum(
            int(event.get("sol_amount") or 0) for event in trigger_slot_sells
        )
        trigger_event = (
            chain[trigger_index]
            if trigger_index is not None and 0 <= trigger_index < len(chain)
            else None
        )
        trigger_event_is_creator_sell = bool(
            trigger_event
            and creator
            and trigger_event.get("user") == creator
            and not trigger_event.get("is_buy")
        )
        trigger_price_change_pct = None
        if trigger_event_is_creator_sell:
            pre_state = trigger_event.get("pre_state")
            post_state = trigger_event.get("post_state")
            if pre_state and post_state and pre_state[0] and pre_state[1] and post_state[0] and post_state[1]:
                before = int(pre_state[0]) / int(pre_state[1])
                after = int(post_state[0]) / int(post_state[1])
                trigger_price_change_pct = (after / before - 1.0) * 100.0

        creator_launch_buy_sol = sum(
            int(event.get("sol_amount") or 0)
            for event in creator_events
            if event.get("is_buy") and event.get("signature") == launch.get("signature")
        )
        creator_launch_buy_tokens = sum(
            int(event.get("token_amount") or 0)
            for event in creator_events
            if event.get("is_buy") and event.get("signature") == launch.get("signature")
        )
        rows.append({
            "session": session,
            "mint": mint,
            "status": trade.get("status"),
            "reason": trade.get("reason"),
            "exit_net_pct": trade.get("exit_net_pct"),
            "entry_slot": entry_slot,
            "exit_slot": trade.get("exit_slot"),
            "creator": creator,
            "creator_identity_match": matched,
            "creator_pre_entry_buy_sol": sum(int(e.get("sol_amount") or 0) for e in pre_buys) / 1e9,
            "creator_pre_entry_sell_sol": sum(int(e.get("sol_amount") or 0) for e in pre_sells) / 1e9,
            "creator_pre_entry_net_sol": pre_sol_position / 1e9,
            "creator_pre_entry_net_tokens": pre_token_position,
            "creator_launch_buy_sol": creator_launch_buy_sol / 1e9,
            "creator_launch_buy_tokens": creator_launch_buy_tokens,
            "creator_sells_after_entry_through_trigger": len(creator_sells_after_entry_through_trigger),
            "creator_sell_sol_through_trigger": sum(
                int(e.get("sol_amount") or 0) for e in creator_sells_after_entry_through_trigger
            ) / 1e9,
            "creator_sells_after_trigger_in_chain": len(creator_sells_after_trigger),
            "creator_sell_sol_after_trigger_in_chain": sum(
                int(e.get("sol_amount") or 0) for e in creator_sells_after_trigger
            ) / 1e9,
            "creator_sell_trigger_slot_sol": creator_trigger_sell_sol / 1e9,
            "trigger_slot_total_sell_sol": trigger_slot_total_sell_sol / 1e9,
            "creator_share_of_trigger_slot_sell_sol": (
                creator_trigger_sell_sol / trigger_slot_total_sell_sol
                if trigger_slot_total_sell_sol else None
            ),
            "trigger_event_is_creator_sell": trigger_event_is_creator_sell,
            "trigger_event_price_change_pct": trigger_price_change_pct,
        })

    resolved = [row for row in rows if row["status"] == "resolved"]
    creator_sold_trigger = [
        row for row in resolved if row["creator_sells_after_entry_through_trigger"] > 0
    ]
    no_creator_sold_trigger = [
        row for row in resolved if row["creator_sells_after_entry_through_trigger"] == 0
    ]
    creator_launch_buys = [
        row for row in rows if row["creator_identity_match"] and row["creator_launch_buy_sol"] > 0
    ]
    return {
        "session": session,
        "source_counts": {
            "launch_records": len(launches),
            "unique_trade_events": unique_event_count,
            "reserve_chains": len(chains),
            "creator_identity_matched_launches": identity_matched_launches,
            "creator_identity_mismatched_launches": identity_mismatched_launches,
            "creator_traded_launches": creator_traded_launches,
            "creator_sold_launches": creator_sold_launches,
        },
        "entry_outcomes": {
            "all": summarize_group(rows),
            "resolved_with_creator_sell_after_entry_through_trigger": summarize_group(creator_sold_trigger),
            "resolved_without_creator_sell_after_entry_through_trigger": summarize_group(no_creator_sold_trigger),
        },
        "creator_launch_buy_coverage": {
            "entries_with_confirmed_creator_launch_buy": len(creator_launch_buys),
            "median_creator_launch_buy_sol": (
                statistics.median(row["creator_launch_buy_sol"] for row in creator_launch_buys)
                if creator_launch_buys else None
            ),
        },
        "trade_rows": rows,
    }


def main():
    parser = argparse.ArgumentParser()
    for session in ("session4", "session5"):
        parser.add_argument(f"--{session}-launches", required=True)
        parser.add_argument(f"--{session}-events", required=True)
        parser.add_argument(f"--{session}-chains", required=True)
        parser.add_argument(f"--{session}-replay", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    results = [
        analyze_session(
            "s4", args.session4_launches, args.session4_events,
            args.session4_chains, args.session4_replay,
        ),
        analyze_session(
            "s5", args.session5_launches, args.session5_events,
            args.session5_chains, args.session5_replay,
        ),
    ]
    output = {
        "method": {
            "creator_identity": "launch creator and create_user must match; TradeEvent creator alone is not treated as canonical",
            "pre_entry_inventory": "creator buy/sell token and SOL amounts in slots strictly before entry slot",
            "sell_before_trigger": "creator sell appears after the entry event and at or before the v3 trigger index in the unique exact-reserve chain",
            "same_slot_ordering": "reserve-chain continuity only; transaction_index absence remains a limitation",
            "outcome_policy": "adaptive_combined_v3",
            "no_causal_claim": True,
        },
        "sessions": results,
    }
    Path(args.output).write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    compact = []
    for session in results:
        compact.append({
            "session": session["session"],
            "source_counts": session["source_counts"],
            "entry_outcomes": session["entry_outcomes"],
        })
    print(json.dumps(compact, indent=2))


if __name__ == "__main__":
    main()
