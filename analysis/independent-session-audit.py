#!/usr/bin/env python3
"""Audit a Pump.fun Parsed Streams session against frozen first-10s hypotheses.

Uses launch metadata, Mayhem exclusion events, and compact TradeEvent rows.
All elapsed_ms values are local confirmed-notification receipt time, not exact
chain execution time. Outputs JSON for reproducible session comparison.
"""
import argparse
import collections
import json
import pathlib
import statistics

LAMPORTS = 1_000_000_000


def read_jsonl(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def reserve_price(trade):
    sol = int(trade.get("virtual_sol_reserves") or 0)
    token = int(trade.get("virtual_token_reserves") or 0)
    return sol / token if sol > 0 and token > 0 else None


def summarize(values):
    values = [value for value in values if value is not None]
    if not values:
        return {"n": 0, "mean": None, "median": None, "positive_pct": None}
    return {
        "n": len(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "positive_pct": 100 * sum(value > 0 for value in values) / len(values),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("session_dir", type=pathlib.Path)
    parser.add_argument("--out", type=pathlib.Path)
    args = parser.parse_args()
    directory = args.session_dir

    status = json.loads((directory / "collector_status.json").read_text(encoding="utf-8"))
    launches = read_jsonl(directory / "launches.jsonl")
    events = read_jsonl(directory / "events.jsonl")
    trade_events = read_jsonl(directory / "trade_events.jsonl")
    launch_by_mint = {item["mint"]: item for item in launches if item.get("mint")}
    normal_mints = {
        mint for mint, launch in launch_by_mint.items()
        if launch.get("mayhem_mode") is False
    }
    unknown_mints = {
        mint for mint, launch in launch_by_mint.items()
        if launch.get("mayhem_mode") is None
    }
    mayhem_mints = {
        event["mint"] for event in events
        if event.get("type") == "mayhem_launch_excluded" and event.get("mint")
    }
    decisions = [event for event in events if event.get("type") == "launch_filter_decision"]
    passing_decisions = [event for event in decisions if event.get("passed") is True]

    by_mint = collections.defaultdict(list)
    for trade in trade_events:
        if trade.get("mayhem_mode") is False and trade.get("status") == "successful":
            by_mint[trade["mint"]].append(trade)
    for mint in by_mint:
        by_mint[mint].sort(key=lambda trade: (
            int(trade.get("elapsed_ms") or 0),
            trade.get("received_at", ""),
            int(trade.get("instruction_index") or 0),
            int(trade.get("inner_instruction_index") or 0),
        ))

    early_rows = []
    for mint in sorted(normal_mints):
        launch = launch_by_mint[mint]
        creator = launch.get("creator") or launch.get("create_user")
        trades = by_mint.get(mint, [])
        early = [
            trade for trade in trades
            if 0 <= int(trade.get("elapsed_ms") or 0) <= 500
        ]
        external = [trade for trade in early if trade.get("user") != creator]
        buys = [trade for trade in external if trade.get("is_buy") is True]
        sells = [trade for trade in external if trade.get("is_buy") is False]

        wallet_volume = collections.defaultdict(float)
        for trade in buys:
            if trade.get("user"):
                wallet_volume[trade["user"]] += int(trade.get("sol_amount") or 0) / LAMPORTS
        volume = sum(int(trade.get("sol_amount") or 0) / LAMPORTS for trade in buys)
        largest = max(wallet_volume.values(), default=0.0)
        creator_buy = sum(
            int(trade.get("sol_amount") or 0) / LAMPORTS
            for trade in early
            if trade.get("user") == creator and trade.get("is_buy") is True
        )
        row = {
            "mint": mint,
            "trade_events_10s": len(trades),
            "early_buy_txs": len(buys),
            "early_buyers": len(wallet_volume),
            "early_sells": len(sells),
            "early_buy_sol": volume,
            "largest_buyer_sol": largest,
            "largest_buyer_share": largest / volume if volume else 0.0,
            "creator_buy_sol": creator_buy,
        }
        row["strict_v03_pass"] = (
            len(buys) >= 5
            and len(wallet_volume) >= 4
            and len(sells) == 0
            and volume >= 8
            and largest >= 4
            and volume > 0
            and largest / volume >= 0.40
            and creator_buy <= 1
        )
        early_rows.append(row)

    component_counts = {
        "at_least_5_external_buys": sum(row["early_buy_txs"] >= 5 for row in early_rows),
        "at_least_4_external_buyers": sum(row["early_buyers"] >= 4 for row in early_rows),
        "zero_external_sells": sum(row["early_sells"] == 0 for row in early_rows),
        "external_buy_volume_at_least_8_sol": sum(row["early_buy_sol"] >= 8 for row in early_rows),
        "largest_external_buyer_at_least_4_sol": sum(row["largest_buyer_sol"] >= 4 for row in early_rows),
        "largest_buyer_share_at_least_40pct": sum(row["largest_buyer_share"] >= 0.40 for row in early_rows),
        "creator_buy_at_most_1_sol": sum(row["creator_buy_sol"] <= 1 for row in early_rows),
    }
    feature_distributions = {}
    for key in (
        "early_buy_txs", "early_buyers", "early_sells", "early_buy_sol",
        "largest_buyer_sol", "largest_buyer_share", "creator_buy_sol",
    ):
        values = [row[key] for row in early_rows]
        feature_distributions[key] = {
            "median": statistics.median(values),
            "max": max(values, default=0),
            "nonzero": sum(value > 0 for value in values),
        }

    shortlist = []
    for decision in passing_decisions:
        mint = decision["mint"]
        launch = launch_by_mint.get(mint, {})
        creator = launch.get("creator") or launch.get("create_user")
        trades = by_mint.get(mint, [])
        entry = next((
            trade for trade in trades
            if int(trade.get("elapsed_ms") or 0) >= 2000
            and trade.get("is_buy") is True
            and trade.get("user") != creator
            and reserve_price(trade)
        ), None)
        row = {
            "mint": mint,
            "screen_buy_txs_2s": decision.get("successful_buy_transactions_2s"),
            "screen_buyers_2s": decision.get("distinct_buyers_2s"),
            "screen_sells_2s": decision.get("successful_sell_transactions_2s"),
            "trade_events_10s": len(trades),
            "entry_found": bool(entry),
        }
        if entry:
            entry_price = reserve_price(entry)
            later = [
                trade for trade in trades
                if int(trade.get("elapsed_ms") or 0) > int(entry["elapsed_ms"])
                and reserve_price(trade)
            ]
            exit_trade = trades[-1] if trades else entry
            outcome = "TIME"
            for trade in later:
                change = (reserve_price(trade) / entry_price - 1) * 100
                if change >= 15:
                    exit_trade, outcome = trade, "TP"
                    break
                if change <= -8:
                    exit_trade, outcome = trade, "SL"
                    break
            gross = (reserve_price(exit_trade) / entry_price - 1) * 100
            row.update({
                "entry_ms": int(entry["elapsed_ms"]),
                "exit_ms": int(exit_trade.get("elapsed_ms") or 0),
                "outcome": outcome,
                "gross_pct": gross,
                "net_proxy_pct": gross - 2.5,
            })
        shortlist.append(row)

    eligible = [row for row in shortlist if row["entry_found"]]
    result = {
        "session_id": status.get("session_id"),
        "collector_status": status,
        "cohort": {
            "launches_total": len(launches),
            "mayhem_excluded": len(mayhem_mints),
            "normal_mode": len(normal_mints),
            "unknown_mode": len(unknown_mints),
            "normal_launches_with_trade_events": sum(bool(by_mint.get(mint)) for mint in normal_mints),
            "normal_launches_without_trade_events": sum(not by_mint.get(mint) for mint in normal_mints),
            "unique_trade_event_mints": len(by_mint),
            "trade_events": len(trade_events),
        },
        "strict_v03": {
            "passes": sum(row["strict_v03_pass"] for row in early_rows),
            "entry_eligible": 0,
            "component_counts": component_counts,
            "early_feature_distributions": feature_distributions,
        },
        "collector_v02_shortlist": {
            "passes": len(passing_decisions),
            "entry_eligible": len(eligible),
            "net_proxy_summary": summarize([row.get("net_proxy_pct") for row in eligible]),
            "wins": sum(row.get("net_proxy_pct", 0) > 0 for row in eligible),
            "rows": shortlist,
        },
        "limitations": [
            "elapsed_ms uses local confirmed-notification receipt time, not exact chain execution time.",
            "transaction_index is null; same-slot transaction order is not known.",
            "Reserve-ratio marks are not executable bonding-curve fills.",
            "The 2.5 percentage-point round-trip cost is a simplified proxy, not a fee/fill reconstruction.",
            "The v0.2 collector shortlist is separate from frozen Strict Early Impulse v0.3.",
            "Unknown-mode launches are excluded from the normal-mode cohort.",
            "No TradeEvent row means no retained compact event coverage, not proof of no chain activity.",
        ],
    }
    output = json.dumps(result, indent=2)
    if args.out:
        args.out.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
