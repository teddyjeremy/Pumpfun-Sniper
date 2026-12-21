#!/usr/bin/env python3
"""Latency stress test for baseline 500ms candidates and sell-pressure filters.

Usage:
  python analysis/baseline-sell-pressure-latency.py coin_windows_10s.jsonl price_movement_profile.json

Delays are added to local confirmed-notification receipt time. They are stress
scenarios, not measured transaction latency or exact chain-time replay.
"""
import collections
import json
import statistics
import sys

WINDOWS, PROFILE = sys.argv[1:3]
profiles = json.load(open(PROFILE, encoding="utf-8"))["per_launch"]
price_by_mint = {
    p["mint"]: sorted(
        (float(t["elapsed_ms"]), float(t["spot_price_sol"]))
        for t in p.get("trades", [])
        if 0 <= float(t.get("elapsed_ms", -1)) <= 10000 and float(t.get("spot_price_sol", 0)) > 0
    )
    for p in profiles if p.get("trades") and p["trades"][0].get("mayhem_mode") is False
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
            if a.get("mint") != mint or not a.get("user") or is_create or a.get("mayhem_mode") is not False:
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
            events.append({"t": float(t), "buy": a.get("is_buy") is True, "wallet": a["user"], "sol": sol, "vs": vs})
    events.sort(key=lambda e: e["t"])
    early = [e for e in events if e["t"] <= 500]
    buys, sells = [e for e in early if e["buy"]], [e for e in early if not e["buy"]]
    if len(buys) < 5 or len({e["wallet"] for e in buys}) < 4 or len(sells) > 1:
        continue
    later_buys = [e for e in events if e["t"] > 500 and e["buy"]]
    path = price_by_mint.get(mint)
    if not later_buys or not path:
        continue
    entry_t = later_buys[0]["t"]
    pre_sells = [e for e in events if e["t"] < entry_t and not e["buy"]]
    first_pre_vs = pre_sells[0]["vs"] + pre_sells[0]["sol"] if pre_sells else 0
    pressure = 100 * sum(e["sol"] for e in pre_sells) / first_pre_vs if first_pre_vs else 0
    rows.append({
        "mint": mint, "date": launch.get("launch_received_at", ""),
        "entry_t": entry_t, "sell_count": len(pre_sells), "pressure": pressure, "path": path,
    })
rows.sort(key=lambda r: r["date"])
cut = int(len(rows) * .70)

def simulate(group, delay):
    outcomes = []
    for row in group:
        marks = [(t, p) for t, p in row["path"] if t >= row["entry_t"] + delay]
        if not marks:
            continue
        entry_t, entry = marks[0]
        future = [(t, p) for t, p in row["path"] if t > entry_t]
        exit_price, reason = (future[-1][1] if future else entry), "time"
        for _, price in future:
            move = (price / entry - 1) * 100
            if move >= 15:
                exit_price, reason = price, "tp"
                break
            if move <= -8:
                exit_price, reason = price, "sl"
                break
        net = ((exit_price / entry) * (1 - .0125) ** 2 - 1) * 100
        outcomes.append((net, reason))
    vals = [x[0] for x in outcomes]
    return {
        "n": len(vals),
        "mean_net_pct": round(statistics.mean(vals), 3) if vals else None,
        "median_net_pct": round(statistics.median(vals), 3) if vals else None,
        "positive_pct": round(100 * sum(x > 0 for x in vals) / len(vals), 1) if vals else None,
        "fixed_1usd_total": round(sum(vals) / 100, 3) if vals else None,
        "exits": dict(collections.Counter(x[1] for x in outcomes)),
    }

filters = {
    "baseline": lambda r: True,
    "no_pre_entry_sells": lambda r: r["sell_count"] == 0,
    "cumulative_pressure_below_2pct": lambda r: r["pressure"] < 2,
}
for split, group in (("all", rows), ("earlier_70pct", rows[:cut]), ("later_30pct", rows[cut:])):
    print(json.dumps({
        "split": split,
        "candidate_count": len(group),
        "results": {
            name: {str(delay): simulate([r for r in group if pred(r)], delay) for delay in (0, 100, 250, 500)}
            for name, pred in filters.items()
        },
    }, indent=2))
