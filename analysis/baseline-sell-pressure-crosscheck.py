#!/usr/bin/env python3
"""Cross-check the 500ms baseline against strictly pre-entry sell pressure.

Usage:
  python analysis/baseline-sell-pressure-crosscheck.py coin_windows_10s.jsonl price_movement_profile.json

Uses only normal-mode launches, excludes create and creator trades, and uses
receipt-time ordering. The 15/8 TP/SL result is a diagnostic comparison only.
"""
import collections
import json
import math
import statistics
import sys

WINDOWS, PROFILE = sys.argv[1:3]
profiles = json.load(open(PROFILE, encoding="utf-8"))["per_launch"]
price_by_mint = {
    p["mint"]: p for p in profiles
    if p.get("trades") and p["trades"][0].get("mayhem_mode") is False
}
rows = []
passed_500 = 0
with open(WINDOWS, encoding="utf-8") as fh:
    for line in fh:
        launch = json.loads(line)
        mint = launch["mint"]
        profile = price_by_mint.get(mint)
        creator = launch.get("creator")
        events = []
        for tx in launch.get("events", []):
            t = tx.get("elapsed_ms")
            if t is None or not 0 <= t <= 10000 or tx.get("status") != "successful":
                continue
            is_create = tx.get("is_create_transaction") is True or "create" in (tx.get("classification") or [])
            for ix in tx.get("trade_instructions", []):
                if ix.get("instructionName") != "TradeEvent":
                    continue
                a = (ix.get("decoded") or {}).get("args") or {}
                if a.get("mint") != mint or not a.get("user") or is_create or a.get("mayhem_mode") is not False:
                    continue
                if creator is None:
                    creator = a.get("creator")
                if a.get("user") == creator:
                    continue
                try:
                    sol = int(a.get("sol_amount") or 0) / 1e9
                    tok = int(a.get("token_amount") or 0) / 1e6
                    vs = int(a.get("virtual_sol_reserves") or a.get("virtual_quote_reserves") or 0) / 1e9
                    vt = int(a.get("virtual_token_reserves") or 0) / 1e6
                except (TypeError, ValueError):
                    continue
                if min(sol, tok, vs, vt) <= 0:
                    continue
                events.append({
                    "t": float(t), "buy": a.get("is_buy") is True,
                    "wallet": a["user"], "sol": sol, "vs": vs, "vt": vt,
                    "sig": tx.get("signature"),
                })
        events.sort(key=lambda e: e["t"])
        early = [e for e in events if e["t"] <= 500]
        early_buys = [e for e in early if e["buy"]]
        early_sells = [e for e in early if not e["buy"]]
        if (len(early_buys) < 5 or len({e["wallet"] for e in early_buys}) < 4
                or len(early_sells) > 1):
            continue
        passed_500 += 1
        later_buys = [e for e in events if e["t"] > 500 and e["buy"]]
        if not later_buys or profile is None:
            continue
        entry_event = later_buys[0]
        entry_time = entry_event["t"]
        trades = [
            x for x in profile["trades"]
            if 0 <= float(x["elapsed_ms"]) <= 10000 and float(x["spot_price_sol"]) > 0
        ]
        entry_trade = next((x for x in trades if x.get("signature") == entry_event["sig"]), None)
        if entry_trade is None:
            entry_trade = next((x for x in trades if float(x["elapsed_ms"]) >= entry_time), None)
        if entry_trade is None:
            continue
        entry_price = float(entry_trade["spot_price_sol"])
        entry_price_time = float(entry_trade["elapsed_ms"])
        if entry_price <= 0:
            continue

        # Strictly earlier receipt times only. Same-time events are ambiguous.
        pre_entry = [e for e in events if e["t"] < entry_time]
        pre_sells = [e for e in pre_entry if not e["buy"]]
        sell_sol = sum(e["sol"] for e in pre_sells)
        first_sell_pre_vs = pre_sells[0]["vs"] + pre_sells[0]["sol"] if pre_sells else 0
        cumulative_pressure = 100 * sell_sol / first_sell_pre_vs if first_sell_pre_vs > 0 else 0
        max_single_pressure = max(
            (100 * e["sol"] / (e["vs"] + e["sol"]) for e in pre_sells),
            default=0,
        )

        path = [(entry_price_time, entry_price)] + [
            (float(x["elapsed_ms"]), float(x["spot_price_sol"]))
            for x in trades if float(x["elapsed_ms"]) > entry_price_time
        ]
        outcomes = {}
        for tp, sl in ((5, 3), (10, 5), (15, 8), (20, 10)):
            exit_price, reason = path[-1][1], "time"
            for _, price in path[1:]:
                move = (price / entry_price - 1) * 100
                if move >= tp:
                    exit_price, reason = price, "tp"
                    break
                if move <= -sl:
                    exit_price, reason = price, "sl"
                    break
            net = ((exit_price / entry_price) * (1 - .0125) ** 2 - 1) * 100
            outcomes[f"{tp}/{sl}"] = {"net_pct": net, "exit": reason}

        rows.append({
            "mint": mint,
            "launch_received_at": launch.get("launch_received_at"),
            "entry_time_ms": entry_time,
            "early_external_buys": len(early_buys),
            "early_distinct_buyers": len({e["wallet"] for e in early_buys}),
            "early_external_sells": len(early_sells),
            "pre_entry_sell_count": len(pre_sells),
            "pre_entry_sell_sol": sell_sol,
            "pre_entry_cumulative_sell_pressure_pct": cumulative_pressure,
            "pre_entry_max_single_sell_pressure_pct": max_single_pressure,
            "entry_price_time_ms": entry_price_time,
            "outcomes": outcomes,
        })

rows.sort(key=lambda r: r["launch_received_at"] or "")
def summarize(group):
    result = {"n": len(group)}
    for key in ("5/3", "10/5", "15/8", "20/10"):
        vals = [r["outcomes"][key]["net_pct"] for r in group]
        result[key] = {
            "mean_net_pct": round(statistics.mean(vals), 3) if vals else None,
            "median_net_pct": round(statistics.median(vals), 3) if vals else None,
            "positive_pct": round(100 * sum(x > 0 for x in vals) / len(vals), 1) if vals else None,
            "fixed_1usd_total": round(sum(vals) / 100, 3) if vals else None,
            "exits": dict(collections.Counter(r["outcomes"][key]["exit"] for r in group)),
        }
    return result

n = len(rows)
cut = int(n * .70)
groups = {
    "all": rows,
    "chronological_earlier_70pct": rows[:cut],
    "chronological_later_30pct": rows[cut:],
}
filters = {
    "all": lambda r: True,
    "no_external_sells_before_entry": lambda r: r["pre_entry_sell_count"] == 0,
    "cumulative_sell_pressure_below_1pct": lambda r: r["pre_entry_cumulative_sell_pressure_pct"] < 1,
    "cumulative_sell_pressure_below_2pct": lambda r: r["pre_entry_cumulative_sell_pressure_pct"] < 2,
    "cumulative_sell_pressure_below_4pct": lambda r: r["pre_entry_cumulative_sell_pressure_pct"] < 4,
    "max_single_sell_pressure_below_2pct": lambda r: r["pre_entry_max_single_sell_pressure_pct"] < 2,
}
report = {
    "baseline_rule": "At 500ms: >=5 successful external buys, >=4 distinct external buyers, <=1 successful external sell; enter on first later external buy.",
    "launches_passing_500ms_rule_with_later_external_buy": passed_500,
    "price_simulatable_candidates": n,
    "passed_but_not_price_simulatable": passed_500 - n,
    "timing_basis": "local confirmed-notification receipt time; same-time order ambiguous",
    "fee_proxy_each_side_pct": 1.25,
    "chronological_split": "first 70% versus last 30% of price-simulatable candidates in launch time order; same collection session",
    "results": {},
    "candidate_rows": rows,
}
for split, group in groups.items():
    report["results"][split] = {}
    for name, predicate in filters.items():
        report["results"][split][name] = summarize([r for r in group if predicate(r)])
print(json.dumps(report, indent=2))
