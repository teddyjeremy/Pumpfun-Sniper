"""Strict-slot wallet intelligence for paired chain decisions.

Only activity from slots strictly lower than the decision slot is prior.
Same-slot activity is excluded. Cross-mint history is separated from activity
on the current mint. This is descriptive context, not a wallet skill score.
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


def _prefix_index(rows):
    rows = sorted(rows, key=lambda row: row["slot"])
    prefix = {
        "buy": [0], "sell": [0], "buy_lamports": [0],
        "sell_lamports": [0], "creator_role": [0],
    }
    for row in rows:
        buy = row["is_buy"]
        prefix["buy"].append(prefix["buy"][-1] + int(buy))
        prefix["sell"].append(prefix["sell"][-1] + int(not buy))
        prefix["buy_lamports"].append(
            prefix["buy_lamports"][-1] + (row["amount_lamports"] if buy else 0))
        prefix["sell_lamports"].append(
            prefix["sell_lamports"][-1] + (row["amount_lamports"] if not buy else 0))
        prefix["creator_role"].append(
            prefix["creator_role"][-1] + int(row["creator_role"]))
    return {"slots": [row["slot"] for row in rows], "prefix": prefix}


def _at(index, slot):
    if index is None:
        return {"events": 0, "buy": 0, "sell": 0, "buy_lamports": 0,
                "sell_lamports": 0, "creator_role": 0}
    n = bisect.bisect_left(index["slots"], slot)
    p = index["prefix"]
    return {
        "events": n, "buy": p["buy"][n], "sell": p["sell"][n],
        "buy_lamports": p["buy_lamports"][n],
        "sell_lamports": p["sell_lamports"][n],
        "creator_role": p["creator_role"][n],
    }


def build_wallet_history(trade_paths, launch_paths):
    wallet_rows = defaultdict(list)
    wallet_mint_rows = defaultdict(lambda: defaultdict(list))
    creator_launches = defaultdict(list)
    seen = set()
    counts = {
        "successful_rows_seen": 0, "eligible_sol_trade_rows": 0,
        "excluded_non_sol_rows": 0, "excluded_non_normal_rows": 0,
        "duplicate_rows": 0, "missing_slot_or_wallet": 0, "launch_records": 0,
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
            wallet, mint = row.get("user"), row.get("mint")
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
            item = {
                "slot": slot, "mint": mint, "is_buy": bool(row.get("is_buy")),
                "amount_lamports": amount,
                "creator_role": bool(creator and wallet == creator),
            }
            wallet_rows[wallet].append(item)
            wallet_mint_rows[wallet][mint].append(item)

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

    wallet_index = {}
    for wallet, rows in wallet_rows.items():
        per_mint = {mint: _prefix_index(items)
                    for mint, items in wallet_mint_rows[wallet].items()}
        wallet_index[wallet] = {
            "all": _prefix_index(rows),
            "per_mint": per_mint,
            "first_mint_slots": sorted(index["slots"][0] for index in per_mint.values()
                                       if index["slots"]),
        }
    creator_index = {}
    for creator, rows in creator_launches.items():
        rows.sort(key=lambda item: item[0])
        creator_index[creator] = {"slots": [slot for slot, _ in rows], "rows": rows}
    return wallet_index, creator_index, counts


def wallet_stats(index, decision_slot, current_mint=None):
    all_stats = _at(index["all"], decision_slot)
    current_stats = _at(index["per_mint"].get(current_mint), decision_slot)
    distinct = bisect.bisect_left(index["first_mint_slots"], decision_slot)
    other_distinct = distinct - int(current_stats["events"] > 0)
    other = {key: all_stats[key] - current_stats[key]
             for key in ("events", "buy", "sell", "buy_lamports",
                         "sell_lamports", "creator_role")}
    return {
        "prior_trade_events": all_stats["events"],
        "prior_buy_events": all_stats["buy"],
        "prior_sell_events": all_stats["sell"],
        "prior_distinct_mints": distinct,
        "prior_same_mint_trade_events": current_stats["events"],
        "prior_other_mint_trade_events": other["events"],
        "prior_distinct_other_mints": other_distinct,
        "prior_other_mint_buy_events": other["buy"],
        "prior_other_mint_sell_events": other["sell"],
        "prior_other_mint_buy_lamports": other["buy_lamports"],
        "prior_other_mint_sell_lamports": other["sell_lamports"],
        "prior_other_mint_creator_role_count": other["creator_role"],
    }


def creator_stats(index, creator, decision_slot, current_mint):
    if not creator or creator not in index:
        return {"prior_launch_count": None, "prior_launch_mints": None}
    rows = index[creator]["rows"]
    n = bisect.bisect_left(index[creator]["slots"], decision_slot)
    mints = {mint for _, mint in rows[:n] if mint != current_mint}
    return {"prior_launch_count": len(mints), "prior_launch_mints": len(mints)}


def build_context(decision, wallet_index, creator_index):
    slot = as_int(decision.get("as_of_slot"))
    if slot is None:
        return {"schema_version": SCHEMA_VERSION, "decision_id": decision.get("decision_id"),
                "status": "abstain", "reason": "decision_slot_missing",
                "history_basis": "strictly_lower_slot_only"}
    mint = decision.get("mint")
    wallets = sorted(set(decision.get("external_wallets") or []))
    profiles = [wallet_stats(wallet_index[w], slot, mint)
                for w in wallets if w in wallet_index]
    any_history = [p for p in profiles if p["prior_trade_events"] > 0]
    other_history = [p for p in profiles if p["prior_other_mint_trade_events"] > 0]
    other_volumes = [p["prior_other_mint_buy_lamports"] +
                     p["prior_other_mint_sell_lamports"] for p in other_history]
    volume_total = sum(other_volumes)
    creator = decision.get("launch_creator")
    creator_profile = (wallet_stats(wallet_index[creator], slot, mint)
                       if creator in wallet_index else None)
    creator_launch = creator_stats(creator_index, creator, slot, mint)
    other_trade_counts = [p["prior_other_mint_trade_events"] for p in profiles]
    other_mint_counts = [p["prior_distinct_other_mints"] for p in profiles]
    return {
        "schema_version": SCHEMA_VERSION,
        "decision_id": decision.get("decision_id"),
        "mint": mint,
        "as_of_slot": slot,
        "as_of_chain_component_id": decision.get("as_of_chain_component_id"),
        "as_of_chain_position": decision.get("as_of_chain_position"),
        "status": "pass",
        "history_basis": "strictly_lower_slot_only",
        "same_slot_activity": "excluded_order_ambiguous",
        "external_wallet_count": len(wallets),
        "indexed_external_wallet_count": len(profiles),
        "wallets_with_prior_archive_history": len(any_history),
        "wallets_without_prior_archive_history": len(wallets) - len(any_history),
        "wallet_prior_history_coverage": len(any_history) / len(wallets) if wallets else None,
        "wallets_with_prior_other_mint_history": len(other_history),
        "wallet_prior_other_mint_history_coverage": len(other_history) / len(wallets) if wallets else None,
        "wallets_with_prior_same_mint_history": sum(
            p["prior_same_mint_trade_events"] > 0 for p in profiles),
        "mean_prior_trade_events_per_indexed_external_wallet": (
            statistics.mean(p["prior_trade_events"] for p in profiles) if profiles else None),
        "mean_prior_distinct_mints_per_indexed_external_wallet": (
            statistics.mean(p["prior_distinct_mints"] for p in profiles) if profiles else None),
        "mean_prior_other_mint_trade_events_per_indexed_external_wallet": (
            statistics.mean(other_trade_counts) if other_trade_counts else None),
        "mean_prior_distinct_other_mints_per_indexed_external_wallet": (
            statistics.mean(other_mint_counts) if other_mint_counts else None),
        "share_prior_multi_other_mint_among_indexed_wallets": (
            sum(value >= 2 for value in other_mint_counts) / len(other_mint_counts)
            if other_mint_counts else None),
        "mean_prior_other_mint_trade_events_per_history_wallet": (
            statistics.mean(p["prior_other_mint_trade_events"] for p in other_history)
            if other_history else None),
        "mean_prior_distinct_other_mints_per_history_wallet": (
            statistics.mean(p["prior_distinct_other_mints"] for p in other_history)
            if other_history else None),
        "share_prior_multi_other_mint_among_history_wallets": (
            sum(p["prior_distinct_other_mints"] >= 2 for p in other_history)
            / len(other_history) if other_history else None),
        "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets": (
            sum(p["prior_other_mint_sell_events"] > p["prior_other_mint_buy_events"]
                for p in other_history) / len(other_history) if other_history else None),
        "share_prior_other_mint_creator_role_among_cross_mint_history_wallets": (
            sum(p["prior_other_mint_creator_role_count"] > 0 for p in other_history)
            / len(other_history) if other_history else None),
        "top_indexed_wallet_prior_other_mint_volume_share": (
            max(other_volumes, default=0) / volume_total if volume_total else None),
        "launch_creator_prior_launch_count": creator_launch["prior_launch_count"],
        "launch_creator_prior_launch_mints": creator_launch["prior_launch_mints"],
        "launch_creator_prior_other_mint_trade_events": (
            creator_profile["prior_other_mint_trade_events"] if creator_profile else None),
        "limitations": [
            "No prior archive observation does not mean a wallet is new.",
            "Same-slot events are excluded because transaction_index is unavailable.",
            "Current-mint history is reported separately from cross-mint wallet history.",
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
            if (context["status"] == "pass" and context["external_wallet_count"] > 0
                    and context["wallets_with_prior_archive_history"] == 0):
                no_history += 1
            out.write(json.dumps(context, separators=(",", ":")) + "\n")
            count += 1
    summary = {
        "schema_version": SCHEMA_VERSION,
        "decisions_processed": count,
        "decisions_with_external_wallets_but_no_prior_archive_history": no_history,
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
