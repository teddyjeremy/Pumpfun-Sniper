#!/usr/bin/env python3
"""First-10s Pump.fun sell pressure vs virtual SOL depth.

Input: coin_windows_10s.jsonl from replay-audit.
Only successful normal-mode decoded TradeEvents are included.
All times are local confirmed-notification receipt times, not chain execution times.
"""
import json, math, statistics, sys
from collections import defaultdict

INPUT = sys.argv[1] if len(sys.argv) > 1 else "coin_windows_10s.jsonl"

def stats(values):
    values = [v for v in values if v is not None and math.isfinite(v)]
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "median": round(statistics.median(values), 3),
        "mean": round(statistics.mean(values), 3),
        "positive_pct": round(100 * sum(v > 0 for v in values) / len(values), 1),
    }

def depth_band(x):
    if x < .5: return "<0.5%"
    if x < 1: return "0.5-1%"
    if x < 2: return "1-2%"
    if x < 4: return "2-4%"
    return ">=4%"

def age_band(t):
    if t < 1000: return "0-1s"
    if t < 2000: return "1-2s"
    if t < 5000: return "2-5s"
    return "5-10s"

coins = []
with open(INPUT) as fh:
    for line in fh:
        launch = json.loads(line)
        events = []
        for tx in launch.get("events", []):
            if tx.get("status") != "successful":
                continue
            elapsed = tx.get("elapsed_ms")
            if elapsed is None or not 0 <= elapsed <= 10000:
                continue
            for ix in tx.get("trade_instructions", []):
                args = (ix.get("decoded") or {}).get("args") or {}
                if args.get("mint") != launch.get("mint") or args.get("mayhem_mode") is not False:
                    continue
                try:
                    sol = int(args.get("sol_amount") or args.get("quote_amount") or 0) / 1e9
                    token = int(args.get("token_amount") or 0) / 1e6
                    vs = int(args.get("virtual_sol_reserves") or 0) / 1e9
                    vt = int(args.get("virtual_token_reserves") or 0) / 1e6
                except (TypeError, ValueError):
                    continue
                if min(sol, token, vs, vt) <= 0:
                    continue
                events.append({"t": float(elapsed), "buy": bool(args.get("is_buy")),
                               "sol": sol, "token": token, "vs": vs, "vt": vt})
        events.sort(key=lambda x: x["t"])
        if events:
            coins.append((launch["mint"], events))

sell_rows, bursts = [], []
for mint, events in coins:
    for i, e in enumerate(events):
        if e["buy"]:
            continue
        pre_vs, pre_vt = e["vs"] + e["sol"], e["vt"] - e["token"]
        if pre_vs <= 0 or pre_vt <= 0:
            continue
        impact = ((e["vs"] / e["vt"]) / (pre_vs / pre_vt) - 1) * 100
        sell_rows.append({"mint": mint, "t": e["t"], "depth": e["sol"] / pre_vs * 100,
                          "impact": impact})

    sells = [e for e in events if not e["buy"]]
    j = 0
    while j < len(sells):
        start = sells[j]["t"]
        group = []
        while j < len(sells) and sells[j]["t"] <= start + 250:
            group.append(sells[j]); j += 1
        first, last = group[0], group[-1]
        pre_vs, pre_vt = first["vs"] + first["sol"], first["vt"] - first["token"]
        if pre_vs <= 0 or pre_vt <= 0:
            continue
        total_sol = sum(x["sol"] for x in group)
        depth = total_sol / pre_vs * 100
        impact = ((last["vs"] / last["vt"]) / (pre_vs / pre_vt) - 1) * 100
        end = last["t"]
        future = [x for x in events if x["t"] > end and x["t"] <= min(10000, end + 500)]
        buys = sum(x["sol"] for x in future if x["buy"])
        sells_sol = sum(x["sol"] for x in future if not x["buy"])
        price_change = None
        if future:
            base = last["vs"] / last["vt"]
            price_change = ((future[-1]["vs"] / future[-1]["vt"]) / base - 1) * 100
        bursts.append({"mint": mint, "t": start, "depth": depth, "impact": impact,
                       "n_sells": len(group), "future_500ms": price_change,
                       "positive_flow": buys > sells_sol, "has_future": bool(future)})

report = {
    "normal_launches_with_trades": len(coins),
    "sell_events": len(sell_rows),
    "sell_bursts_250ms": len(bursts),
    "single_sell_impact": stats([x["impact"] for x in sell_rows]),
    "full_burst_impact": stats([x["impact"] for x in bursts]),
    "single_sell_depth_bands": {},
    "burst_depth_bands": {},
    "burst_depth_by_launch_age": {},
}
for band in ["<0.5%", "0.5-1%", "1-2%", "2-4%", ">=4%"]:
    ss = [x for x in sell_rows if depth_band(x["depth"]) == band]
    bb = [x for x in bursts if depth_band(x["depth"]) == band]
    report["single_sell_depth_bands"][band] = {
        "n": len(ss), "median_impact": stats([x["impact"] for x in ss])}
    report["burst_depth_bands"][band] = {
        "n": len(bb), "median_sells": statistics.median([x["n_sells"] for x in bb]) if bb else None,
        "impact": stats([x["impact"] for x in bb]),
        "forward_500ms": stats([x["future_500ms"] for x in bb])}
    report["burst_depth_by_launch_age"][band] = {}
    for age in ["0-1s", "1-2s", "2-5s", "5-10s"]:
        subset = [x for x in bb if age_band(x["t"]) == age]
        observed = [x for x in subset if x["has_future"]]
        report["burst_depth_by_launch_age"][band][age] = {
            "n": len(subset),
            "forward_500ms": stats([x["future_500ms"] for x in observed]),
            "positive_net_flow_pct": round(100 * sum(x["positive_flow"] for x in observed) / len(observed), 1) if observed else None,
        }

print(json.dumps(report, indent=2))
