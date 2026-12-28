"""Strict-slot point-in-time wallet intelligence for paired chain decisions.

Only historical observations from slots strictly lower than the decision slot
are eligible. Same-slot activity is excluded because archived transaction_index
is unavailable. No wallet skill, profitability or beneficial ownership is inferred.
"""
import argparse
import bisect
import json
import statistics
from collections import defaultdict
from pathlib import Path

SOL_QUOTE_MINT = "11111111111111111111111111111111"
SCHEMA_VERSION = "pumpfun-wallet-asof-context-v1"


def as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                yield line_no, json.loads(line)


def build_wallet_history(trade_paths, launch_paths):
    wallet_events = defaultdict(list)
    wallet_mints = defaultdict(dict)
    creator_launches = defaultdict(list)
    seen = set()
    counts = {
        "successful_rows_seen": 0, "eligible_sol_trade_rows": 0,
        "excluded_non_sol_rows": 0, "excluded_non_normal_rows": 0,
        "duplicate_rows": 0, "missing_slot_or_wallet": 0,
        "launch_records": 0,
    }
    for path in trade_paths:
        for _, row in read_jsonl(path):
            if row.get("status") != "successful":
                continue
            counts["successful_rows_seen"] += 1
            if row.get("mayhem_mode") is not False:
                counts["excluded_non_normal_rows"] += 1
                continue
            if row.get("quote_mint") != SOL_QUOTE_MINT:
                counts["excluded_non_sol_rows"] += 1
                continue
            slot = as_int(row.get("slot"))
            wallet = row.get("user")
            mint = row.get("mint")
            if slot is None or not wallet or not mint:
                counts["missing_slot_or_wallet"] += 1
                continue
            counts["eligible_sol_trade_rows"] += 1
            key = (mint, row.get("signature"), row.get("instruction_index"),
                   row.get("inner_instruction_index"))
            if key in seen:
                counts["duplicate_rows"] += 1
                continue
            seen.add(key)
            amount = as_int(row.get("sol_amount"))
            if amount is None or amount < 0:
                amount = 0
            creator = row.get("trade_event_creator") or row.get("creator")
            wallet_events[wallet].append({
                "slot": slot, "mint": mint, "is_buy": bool(row.get("is_buy")),
                "amount_lamports": amount,
                "is_trade_event_creator_role": bool(creator and wallet == creator),
            })
            prior = wallet_mints[wallet].get(mint)
            if prior is None or slot < prior:
                wallet_mints[wallet][mint] = slot

    for path in launch_paths:
        for _, row in read_jsonl(path):
            counts["launch_records"] += 1
            if row.get("mayhem_mode") is not False:
                continue
            creator = row.get("creator_arg") or row.get("creator")
            slot = as_int(row.get("slot"))
            mint = row.get("mint")
            if creator and slot is not None and mint:
                creator_launches[creator].append((slot, mint))

    indexes = {}
    for wallet, events in wallet_events.items():
        events.sort(key=lambda item: item["slot"])
        slots = [item["slot"] for item in events]
        prefix = {
            "buy_count": [0], "sell_count": [0],
            "buy_lamports": [0], "sell_lamports": [0],
            "creator_role_count": [0],
        }
        for item in events:
            is_buy = item["is_buy"]
            prefix["buy_count"].append(prefix["buy_count"][-1] + int(is_buy))
            prefix["sell_count"].append(prefix["sell_count"][-1] + int(not is_buy))
            prefix["buy_lamports"].append(
                prefix["buy_lamports"][-1] + (item["amount_lamports"] if is_buy else 0))
            prefix["sell_lamports"].append(
                prefix["sell_lamports"][-1] + (item["amount_lamports"] if not is_buy else 0))
            prefix["creator_role_count"].append(
                prefix["creator_role_count"][-1] + int(item["is_trade_event_creator_role"]))
        first_mint_slots = sorted(wallet_mints[wallet].values())
        indexes[wallet] = {
            "slots": slots, "prefix": prefix,
            "first_mint_slots": first_mint_slots,
            "events": events,
        }
    creator_indexes = {}
    for creator, rows in creator_launches.items():
        rows.sort(key=lambda item: item[0])
        creator_indexes[creator] = {
            "slots": [slot for slot, _ in rows],
            "mints": rows,
        }
    return indexes, creator_indexes, counts


def wallet_stats(index, decision_slot):
    slots = index["slots"]
    # bisect_left excludes every event in the decision slot; no same-slot
    # transaction order is assumed.
    count = bisect.bisect_left(slots, decision_slot)
    prefix = index["prefix"]
    buy_count = prefix["buy_count"][count]
    sell_count = prefix["sell_count"][count]
    buy_lamports = prefix["buy_lamports"][count]
    sell_lamports = prefix["sell_lamports"][count]
    distinct_mints = bisect.bisect_left(index["first_mint_slots"], decision_slot)
    return {
        "prior_trade_events": count,
        "prior_buy_events": buy_count,
        "prior_sell_events": sell_count,
        "prior_buy_lamports": buy_lamports,
        "prior_sell_lamports": sell_lamports,
        "prior_net_lamports": buy_lamports - sell_lamports,
        "prior_distinct_mints": distinct_mints,
        "prior_trade_event_creator_role_count": prefix["creator_role_count"][count],
        "first_observed_slot": slots[0] if count else None,
        "last_prior_slot": slots[count - 1] if count else None,
    }


def creator_stats(index, creator, decision_slot, current_mint):
    if not creator or creator not in index:
        return {"prior_launch_count": None, "prior_launch_mints": None}
    rows = index[creator]["mints"]
    count = bisect.bisect_left(index[creator]["slots"], decision_slot)
    prior_other_mints = {mint for _, mint in rows[:count] if mint != current_mint}
    return {
        "prior_launch_count": len(prior_other_mints),
        "prior_launch_mints": len(prior_other_mints),
    }


def build_context(decision, wallet_index, creator_index):
    decision_slot = as_int(decision.get("as_of_slot"))
    if decision_slot is None:
        return {
            "schema_version": SCHEMA_VERSION,
            "decision_id": decision.get("decision_id"),
            "status": "abstain",
            "reason": "decision_slot_missing",
            "history_basis": "strictly_lower_slot_only",
        }
    wallets = sorted(set(decision.get("external_wallets") or []))
    profiles = [wallet_stats(wallet_index[w], decision_slot)
                for w in wallets if w in wallet_index]
    known = [profile for profile in profiles if profile["prior_trade_events"] > 0]
    no_prior = len(wallets) - len(known)
    known_count = len(known)
    volumes = [p["prior_buy_lamports"] + p["prior_sell_lamports"] for p in known]
    volume_total = sum(volumes)
    prior_trade_counts = [p["prior_trade_events"] for p in profiles]
    prior_mint_counts = [p["prior_distinct_mints"] for p in profiles]
    creator = creator_stats(
        creator_index, decision.get("launch_creator"), decision_slot,
        decision.get("mint"))
    creator_wallet_profile = (
        wallet_stats(wallet_index[decision["launch_creator"]], decision_slot)
        if decision.get("launch_creator") in wallet_index else None)
    return {
        "schema_version": SCHEMA_VERSION,
        "decision_id": decision.get("decision_id"),
        "mint": decision.get("mint"),
        "as_of_slot": decision_slot,
        "as_of_chain_component_id": decision.get("as_of_chain_component_id"),
        "as_of_chain_position": decision.get("as_of_chain_position"),
        "status": "pass",
        "history_basis": "strictly_lower_slot_only",
        "same_slot_activity": "excluded_order_ambiguous",
        "external_wallet_count": len(wallets),
        "wallets_with_prior_archive_history": known_count,
        "wallets_without_prior_archive_history": no_prior,
        "wallet_prior_history_coverage": known_count / len(wallets) if wallets else None,
        "mean_prior_trade_events_per_external_wallet": (
            statistics.mean(prior_trade_counts) if prior_trade_counts else None),
        "median_prior_trade_events_per_external_wallet": (
            statistics.median(prior_trade_counts) if prior_trade_counts else None),
        "mean_prior_distinct_mints_per_external_wallet": (
            statistics.mean(prior_mint_counts) if prior_mint_counts else None),
        "share_prior_multi_mint_wallets": (
            sum(value >= 2 for value in prior_mint_counts) / len(prior_mint_counts)
            if prior_mint_counts else None),
        "share_prior_sell_heavy_wallets": (
            sum(p["prior_sell_events"] > p["prior_buy_events"] for p in known) / known_count
            if known_count else None),
        "share_prior_trade_event_creator_role": (
            sum(p["prior_trade_event_creator_role_count"] > 0 for p in known) / known_count
            if known_count else None),
        "top_wallet_prior_volume_share": (
            max(volumes, default=0) / volume_total if volume_total else None),
        "launch_creator_prior_launch_count": creator["prior_launch_count"],
        "launch_creator_prior_launch_mints": creator["prior_launch_mints"],
        "launch_creator_prior_archive_trade_events": (
            creator_wallet_profile["prior_trade_events"] if creator_wallet_profile else None),
        "limitations": [
            "No prior archive observation does not mean a wallet is new.",
            "Same-slot events are excluded because transaction_index is unavailable.",
            "Prior gross SOL flow is not PnL or wallet skill.",
            "TradeEvent creator-role observations do not prove beneficial ownership.",
            "No wallet is classified as good, bad, insider or bot by this context alone.",
        ],
    }


def build_dataset(decisions_path, trade_paths, launch_paths, output_path):
    wallet_index, creator_index, coverage = build_wallet_history(trade_paths, launch_paths)
    count = 0
    no_history = 0
    with open(output_path, "w", encoding="utf-8") as out:
        for _, decision in read_jsonl(decisions_path):
            context = build_context(decision, wallet_index, creator_index)
            if (context["status"] == "pass"
                    and context["external_wallet_count"] > 0
                    and context["wallets_with_prior_archive_history"] == 0):
                no_history += 1
            out.write(json.dumps(context, separators=(",", ":")) + "\n")
            count += 1
    summary = {
        "schema_version": SCHEMA_VERSION,
        "decisions_processed": count,
        "decisions_without_any_prior_wallet_history": no_history,
        "wallets_indexed": len(wallet_index),
        "creator_addresses_indexed": len(creator_index),
        "input_coverage": coverage,
        "history_basis": "strictly_lower_slot_only",
        "output_path": str(output_path),
    }
    summary_path = Path(output_path).with_name("wallet_intelligence_summary.json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--decisions", required=True, type=Path)
    parser.add_argument("--trade-events", required=True, action="append", type=Path)
    parser.add_argument("--launches", required=True, action="append", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    summary = build_dataset(args.decisions, args.trade_events, args.launches, args.output)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
