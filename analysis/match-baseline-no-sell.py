#!/usr/bin/env python3
"""Match baseline candidates with and without pre-entry sells.

Usage:
  python analysis/match-baseline-no-sell.py coin_windows_10s.jsonl price_movement_profile.json

Greedy one-to-one matching: entry times within 250ms and virtual SOL reserve
depth within 20%. Results are exploratory, same-session spot-path proxies.
"""
import json
import math
import statistics
import sys

WINDOWS, PROFILE = sys.argv[1:3]
profiles = {
    p["mint"]: p for p in json.load(open(PROFILE, encoding="utf-8"))["per_launch"]
    if p.get("trades") and p["trades"][0].get("mayhem_mode") is False
}
rows = []
for line in open(WINDOWS, encoding="utf-8"):
    launch = json.loads(line)
    mint, creator = launch["mint"], launch.get("creator")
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
            if (a.get("mint") != mint or not a.get("user") or is_create
                    or a.get("mayhem_mode") is not False):
                continue
            if creator is None:
                creator = a.get("creator")
            if a.get("user") == creator:
                continue
            try:
                sol = int(a.get("sol_amount") or 0) / 1e9
                vs = int(a.get("virtual_sol_reserves") or a.get("virtual_quote_reserves") or 0) / 1e9
            except (TypeError, ValueError):
                continue
            if sol <= 0 or vs <= 0:
                continue
            events.append({"t": float(t), "buy": a.get("is_buy") is True,
                           "wallet": a["user"], "sol": sol, "vs": vs,
                           "signature": tx.get("signature")})
    events.sort(key=lambda x: x["t"])
    early = [e for e in events if e["t"] <= 500]
    buys = [e for e in early if e["buy"]]
    sells = [e for e in early if not e["buy"]]
    if len(buys) < 5 or len({e["wallet"] for e in buys}) < 4 or len(sells) > 1:
        continue
    later_buys = [e for e in events if e["t"] > 500 and e["buy"]]
    profile = profiles.get(mint)
    if not later_buys or not profile:
        continue
    entry_event = later_buys[0]
    entry_time = entry_event["t"]
    entry_trade = next((x for x in profile["trades"]
                        if x.get("signature") == entry_event["signature"]), None)
    if entry_trade is None:
        entry_trade = next((x for x in profile["trades"]
                            if float(x["elapsed_ms"]) >= entry_time), None)
    if entry_trade is None:
        continue
    entry_mark_time = float(entry_trade["elapsed_ms"])
    entry_depth = float(entry_trade.get("virtual_sol_reserves_sol") or 0)
    if entry_depth <= 0:
        continue
    pre_sells = [e for e in events if e["t"] < entry_time and not e["buy"]]
    path = sorted((float(x["elapsed_ms"]), float(x["spot_price_sol"]))
                  for x in profile["trades"]
                  if 0 <= float(x["elapsed_ms"]) <= 10000 and float(x["spot_price_sol"]) > 0)
    rows.append({
        "mint": mint, "date": launch.get("launch_received_at", ""),
        "entry_time": entry_time, "entry_depth": entry_depth,
        "no_pre_entry_sell": len(pre_sells) == 0, "path": path,
    })

rows.sort(key=lambda x: x["date"])
treated = [r for r in rows if r["no_pre_entry_sell"]]
controls = [r for r in rows if not r["no_pre_entry_sell"]]
matches, used = [], set()
for a in sorted(treated, key=lambda x: x["entry_time"]):
    options = []
    for j, b in enumerate(controls):
        if j in used or abs(a["entry_time"] - b["entry_time"]) > 250:
            continue
        if abs(a["entry_depth"] / b["entry_depth"] - 1) > .20:
            continue
        score = (abs(a["entry_time"] - b["entry_time"]) / 250
                 + abs(math.log(a["entry_depth"] / b["entry_depth"])) / .20)
        options.append((score, j, b))
    if options:
        _, j, b = min(options)
        used.add(j)
        matches.append((a, b))

def simulate(row, delay):
    marks = [(t, p) for t, p in row["path"] if t >= row["entry_time"] + delay]
    if not marks:
        return None
    entry_time, entry = marks[0]
    future = [(t, p) for t, p in row["path"] if t > entry_time]
    exit_price = future[-1][1] if future else entry
    reason = "time"
    for _, price in future:
        move = (price / entry - 1) * 100
        if move >= 15:
            exit_price, reason = price, "tp"
            break
        if move <= -8:
            exit_price, reason = price, "sl"
            break
    return {"net_pct": ((exit_price / entry) * (1 - .0125) ** 2 - 1) * 100,
            "exit": reason}

def summary(values):
    vals = [x["net_pct"] for x in values if x is not None]
    return {
        "n": len(vals),
        "mean_net_pct": round(statistics.mean(vals), 3) if vals else None,
        "median_net_pct": round(statistics.median(vals), 3) if vals else None,
        "positive_pct": round(100 * sum(x > 0 for x in vals) / len(vals), 1) if vals else None,
        "fixed_1usd_total": round(sum(vals) / 100, 3) if vals else None,
    }

report = {
    "baseline_price_simulatable_candidates": len(rows),
    "no_pre_entry_sell_candidates": len(treated),
    "with_pre_entry_sells": len(controls),
    "matched_pairs": len(matches),
    "matching": "one-to-one greedy; entry-time difference <=250ms; entry virtual SOL reserve depth difference <=20%",
    "tp_sl": "+15% / -8%",
    "fee_proxy": "1.25% per side",
    "results": {},
}
for delay in (0, 100, 250, 500):
    no_sell = [simulate(a, delay) for a, _ in matches]
    control = [simulate(b, delay) for _, b in matches]
    pairs = [(a, b) for a, b in zip(no_sell, control) if a is not None and b is not None]
    diffs = [{"net_pct": a["net_pct"] - b["net_pct"]} for a, b in pairs]
    report["results"][str(delay)] = {
        "no_sell": summary([a for a, _ in pairs]),
        "matched_control": summary([b for _, b in pairs]),
        "paired_difference": summary(diffs),
        "paired_difference_positive_pct": round(
            100 * sum(x["net_pct"] > 0 for x in diffs) / len(diffs), 1
        ) if diffs else None,
    }
print(json.dumps(report, indent=2))
