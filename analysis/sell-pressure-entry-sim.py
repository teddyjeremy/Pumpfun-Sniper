#!/usr/bin/env python3
"""One-position-per-mint sell-pressure rebound screen; first 10s only.

Input is coin_windows_10s.jsonl from replay-audit. This is a spot-path proxy:
no live route, $1 impact, priority fee, latency, failed sell or sellability.
"""
import json, statistics, sys

path = sys.argv[1] if len(sys.argv) > 1 else "coin_windows_10s.jsonl"
coins = []
for line in open(path):
    d = json.loads(line)
    events = []
    for tx in d.get("events", []):
        if tx.get("status") != "successful":
            continue
        t = tx.get("elapsed_ms")
        if t is None or not 0 <= t <= 10000:
            continue
        for ix in tx.get("trade_instructions", []):
            a = (ix.get("decoded") or {}).get("args") or {}
            if a.get("mint") != d.get("mint") or a.get("mayhem_mode") is not False:
                continue
            try:
                sol = int(a.get("sol_amount") or a.get("quote_amount") or 0) / 1e9
                tok = int(a.get("token_amount") or 0) / 1e6
                vs = int(a.get("virtual_sol_reserves") or 0) / 1e9
                vt = int(a.get("virtual_token_reserves") or 0) / 1e6
            except (TypeError, ValueError):
                continue
            if min(sol, tok, vs, vt) <= 0:
                continue
            events.append({"t": float(t), "buy": bool(a.get("is_buy")),
                           "sol": sol, "vs": vs, "vt": vt})
    events.sort(key=lambda x: x["t"])
    if events:
        coins.append((d["mint"], events))

def net_return(gross):
    return ((1 + gross / 100) * (1 - .0125) ** 2 - 1) * 100

def stats(values):
    return {
        "n": len(values),
        "win_pct": round(100 * sum(x > 0 for x in values) / len(values), 1) if values else None,
        "mean_net_pct": round(statistics.mean(values), 2) if values else None,
        "median_net_pct": round(statistics.median(values), 2) if values else None,
        "fixed_1usd_total": round(sum(values) / 100, 3) if values else None,
        "worst_net_pct": round(min(values), 2) if values else None,
    }

for min_depth in (2, 4):
    signals = []
    for mint, events in coins:
        sells = [e for e in events if not e["buy"]]
        j, candidates = 0, []
        while j < len(sells):
            start = sells[j]["t"]
            burst = []
            while j < len(sells) and sells[j]["t"] <= start + 250:
                burst.append(sells[j]); j += 1
            first, last = burst[0], burst[-1]
            pre_vs = first["vs"] + first["sol"]
            depth = sum(e["sol"] for e in burst) / pre_vs * 100
            if depth < min_depth:
                continue
            end = last["t"]
            confirm = [e for e in events if end < e["t"] <= min(10000, end + 250)]
            buy_sol = sum(e["sol"] for e in confirm if e["buy"])
            sell_sol = sum(e["sol"] for e in confirm if not e["buy"])
            if buy_sol <= sell_sol:
                continue
            after = [e for e in events if e["t"] > end + 250]
            if len(after) < 2:
                continue
            candidates.append({"mint": mint, "signal_t": start,
                               "entry": after[0]["vs"] / after[0]["vt"],
                               "path": after[1:]})
        if candidates:
            signals.append(min(candidates, key=lambda x: x["signal_t"]))

    print(f"\nMinimum burst depth: {min_depth}% | one earliest signal per mint: {len(signals)}")
    for tp, sl in ((5, 3), (8, 5), (10, 5), (15, 8), (20, 10)):
        returns, outcomes = [], {"tp": 0, "sl": 0, "time": 0}
        for sig in signals:
            entry = sig["entry"]
            exit_price = sig["path"][-1]["vs"] / sig["path"][-1]["vt"]
            outcome = "time"
            for e in sig["path"]:
                price = e["vs"] / e["vt"]
                change = (price / entry - 1) * 100
                if change >= tp:
                    exit_price, outcome = price, "tp"
                    break
                if change <= -sl:
                    exit_price, outcome = price, "sl"
                    break
            gross = (exit_price / entry - 1) * 100
            returns.append(net_return(gross))
            outcomes[outcome] += 1
        print(json.dumps({"tp_pct": tp, "sl_pct": sl, **stats(returns),
                          "exits": outcomes}))
