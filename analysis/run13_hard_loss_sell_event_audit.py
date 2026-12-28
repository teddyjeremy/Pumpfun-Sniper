#!/usr/bin/env python3
"""Audit the exact reserve-chain sell events that triggered Run 13 v6 hard-loss exits."""
import argparse
import json
import statistics
from collections import Counter
from pathlib import Path


def final_transaction_event_indices(chain):
    last = {}
    for index, event in enumerate(chain):
        signature = event.get("signature")
        key = ("signature", str(signature)) if signature else ("row", index)
        last[key] = index
    return set(last.values())


def summarize(rows):
    def vals(key):
        return [float(row[key]) for row in rows if row.get(key) is not None]

    slot_gaps = vals("slot_gap")
    ms_gaps = vals("ms_gap")
    sell_sol = vals("trigger_sell_sol")
    reserve_shares = vals("sell_sol_share_pre_reserve_pct")
    mark_gaps = vals("previous_to_trigger_net_pct_points")
    return {
        "hard_loss_cap_exits": len(rows),
        "trigger_side_counts": dict(Counter(row["trigger_side"] for row in rows)),
        "all_trigger_events_are_sells": bool(rows) and all(row["trigger_side"] == "sell" for row in rows),
        "distinct_trigger_signatures": len({row["trigger_signature"] for row in rows}),
        "same_mint_reserve_events_between_previous_mark_and_trigger": dict(
            Counter(str(row["reserve_events_between_previous_mark_and_trigger"]) for row in rows)),
        "trigger_ms_gap": {
            "min": min(ms_gaps) if ms_gaps else None,
            "median": statistics.median(ms_gaps) if ms_gaps else None,
            "max": max(ms_gaps) if ms_gaps else None,
            "under_250ms": sum(value < 250 for value in ms_gaps),
            "at_most_1000ms": sum(value <= 1000 for value in ms_gaps),
        },
        "trigger_slot_gap": {
            "same_slot": sum(value == 0 for value in slot_gaps),
            "at_most_one_slot": sum(value <= 1 for value in slot_gaps),
            "at_most_three_slots": sum(value <= 3 for value in slot_gaps),
            "max": max(slot_gaps) if slot_gaps else None,
        },
        "previous_to_trigger_net_pct_points": {
            "mean": statistics.mean(mark_gaps) if mark_gaps else None,
            "median": statistics.median(mark_gaps) if mark_gaps else None,
            "at_most_minus_5pp": sum(value <= -5 for value in mark_gaps),
            "at_most_minus_10pp": sum(value <= -10 for value in mark_gaps),
        },
        "trigger_sell_size_sol": {
            "total": sum(sell_sol),
            "mean": statistics.mean(sell_sol) if sell_sol else None,
            "median": statistics.median(sell_sol) if sell_sol else None,
            "min": min(sell_sol) if sell_sol else None,
            "max": max(sell_sol) if sell_sol else None,
        },
        "sell_sol_as_pct_of_pre_trade_virtual_sol_reserve": {
            "mean": statistics.mean(reserve_shares) if reserve_shares else None,
            "median": statistics.median(reserve_shares) if reserve_shares else None,
            "max": max(reserve_shares) if reserve_shares else None,
        },
        "interpretation_limits": [
            "Exact reserve continuity supports the observed event ordering; it cannot prove that every off-chain or non-reserve notification was delivered.",
            "A one-event reserve transition is not a prediction that the same wallet or sell size can be identified before entry.",
            "This is a descriptive audit of exits selected by an existing policy, not an entry rule or a causal profitability test.",
        ],
    }


def audit(chains_path, replay_path, policy_name="adaptive_combined_v6_launch_creator_aware"):
    chains_by_line = {}
    chains = {}
    with Path(chains_path).open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            component = json.loads(line)
            if component.get("status") != "linear":
                continue
            events = component.get("events") or []
            chain_id = component["component_id"]
            chains[chain_id] = events
            for position, event in enumerate(events):
                chains_by_line[int(event["input_line"])] = (chain_id, position, events)

    replay = json.loads(Path(replay_path).read_text(encoding="utf-8"))
    policies = replay.get("policies") or {}
    if policy_name not in policies:
        raise ValueError(f"policy missing from replay: {policy_name}")

    output_rows = []
    trades = policies[policy_name].get("trades") or []
    for trade in trades:
        reason = str(trade.get("reason") or "")
        if trade.get("status") != "resolved" or "hard_loss_cap" not in reason:
            continue
        entry_line = int(trade["entry_source_line"])
        if entry_line not in chains_by_line:
            raise ValueError(f"entry source line {entry_line} is absent from linear chains")
        chain_id, entry_position, chain = chains_by_line[entry_line]
        if trade.get("chain_id") != chain_id:
            raise ValueError(f"chain mismatch for {trade.get('mint')}: {trade.get('chain_id')} != {chain_id}")
        trigger = trade.get("trigger") or {}
        trigger_index = int(trigger["trigger_index"])
        if trigger_index <= entry_position or trigger_index >= len(chain):
            raise ValueError(f"invalid trigger index for {trade.get('mint')}")
        trigger_event = chain[trigger_index]
        executable = final_transaction_event_indices(chain)
        previous_indices = [index for index in executable if entry_position < index < trigger_index]
        previous_index = max(previous_indices) if previous_indices else entry_position
        previous_event = chain[previous_index]
        intervening = chain[previous_index + 1:trigger_index + 1]
        if not intervening or intervening[-1] is not trigger_event:
            raise ValueError("trigger event is not the final event in the audited interval")
        if trigger_event.get("signature") is None:
            raise ValueError(f"trigger signature missing for {trade.get('mint')}")
        if not trigger_event.get("is_buy") is False:
            raise ValueError(f"hard-loss trigger is not a sell for {trade.get('mint')}")

        pre_state = trigger_event.get("pre_state") or []
        if len(pre_state) != 2 or int(pre_state[0]) <= 0 or int(pre_state[1]) <= 0:
            raise ValueError(f"invalid trigger pre-state for {trade.get('mint')}")
        sol_amount = int(trigger_event.get("sol_amount") or 0)
        token_amount = int(trigger_event.get("token_amount") or 0)
        reserve_sol = int(pre_state[0])
        reserve_tokens = int(pre_state[1])
        signature_events = [
            event for event in chain
            if event.get("signature") == trigger_event.get("signature")
        ]
        signature_sol_sells = sum(
            int(event.get("sol_amount") or 0) for event in signature_events
            if event.get("is_buy") is False
        )
        signature_sol_buys = sum(
            int(event.get("sol_amount") or 0) for event in signature_events
            if event.get("is_buy") is True
        )
        recorded_previous_slot = trigger.get("previous_observed_slot")
        recorded_previous_ms = trigger.get("previous_observed_ms")
        if int(previous_event["slot"]) != int(recorded_previous_slot):
            raise ValueError(f"previous slot mismatch for {trade.get('mint')}")
        if int(previous_event["elapsed_ms"]) != int(recorded_previous_ms):
            raise ValueError(f"previous elapsed_ms mismatch for {trade.get('mint')}")
        if len(intervening) != 1:
            interval_kind = "contains_non_executable_or_intermediate_events"
        else:
            interval_kind = "single_reserve_event_transition"

        output_rows.append({
            "mint": trade["mint"],
            "chain_id": chain_id,
            "entry_source_line": entry_line,
            "entry_slot": trade.get("entry_slot"),
            "entry_ms": trade.get("entry_ms"),
            "previous_mark_slot": previous_event.get("slot"),
            "previous_mark_ms": previous_event.get("elapsed_ms"),
            "previous_mark_signature": previous_event.get("signature"),
            "trigger_slot": trigger_event.get("slot"),
            "trigger_ms": trigger_event.get("elapsed_ms"),
            "trigger_signature": trigger_event.get("signature"),
            "trigger_instruction_index": trigger_event.get("instruction_index"),
            "trigger_inner_instruction_index": trigger_event.get("inner_instruction_index"),
            "trigger_side": "sell",
            "trigger_wallet": trigger_event.get("user"),
            "trigger_sell_sol": sol_amount / 1_000_000_000,
            "trigger_sell_tokens": token_amount,
            "pre_trade_virtual_sol_reserve": reserve_sol / 1_000_000_000,
            "pre_trade_virtual_token_reserve": reserve_tokens,
            "sell_sol_share_pre_reserve_pct": sol_amount / reserve_sol * 100,
            "sell_token_share_pre_reserve_pct": token_amount / reserve_tokens * 100,
            "same_mint_events_in_trigger_transaction": len(signature_events),
            "same_mint_transaction_sell_sol": signature_sol_sells / 1_000_000_000,
            "same_mint_transaction_buy_sol": signature_sol_buys / 1_000_000_000,
            "reserve_events_between_previous_mark_and_trigger": len(intervening),
            "interval_kind": interval_kind,
            "slot_gap": int(trigger_event["slot"]) - int(previous_event["slot"]),
            "ms_gap": int(trigger_event["elapsed_ms"]) - int(previous_event["elapsed_ms"]),
            "previous_to_trigger_net_pct_points": float(trigger["gap_from_previous_observed_net_pct_points"]),
            "previous_mark_net_pct": float(trigger["previous_observed_net_pct"]),
            "trigger_net_pct": float(trigger["trigger_net_pct"]),
            "trigger_to_fill_net_pct_points": float(trade["trigger_to_fill_gap_pct_points"]),
            "final_exit_net_pct": float(trade["exit_net_pct"]),
        })

    output_rows.sort(key=lambda row: (row["trigger_ms"], row["mint"]))
    return {
        "research_only": True,
        "policy": policy_name,
        "slippage_bps_each_side": replay.get("metadata", {}).get("slippage_bps_each_side"),
        "cohort_matched_entries": replay.get("coverage", {}).get("matched_entries"),
        "hard_loss_cap_exits": summarize(output_rows),
        "rows": output_rows,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reserve-chains", required=True)
    parser.add_argument("--replay", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = audit(args.reserve_chains, args.replay)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["hard_loss_cap_exits"], indent=2))


if __name__ == "__main__":
    main()
