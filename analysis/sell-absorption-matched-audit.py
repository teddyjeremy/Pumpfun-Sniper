#!/usr/bin/env python3
"""Reproduce first-10s sell-absorption matched controls from price_movement_profile.json."""
import json, math, statistics, sys

path = sys.argv[1] if len(sys.argv) > 1 else "price_movement_profile.json"
min_sell_age_ms = int(sys.argv[2]) if len(sys.argv) > 2 else 500
profile = json.load(open(path, encoding="utf-8"))
rows = []
all_age_first_sells = 0
pre_cutoff_first_sells = 0
qualifying_first_sells = 0
with_any_future_trade = 0
with_500ms_mark = 0
with_1000ms_mark = 0

for launch in profile["per_launch"]:
    trades = [
        e for e in launch.get("trades", [])
        if e.get("mayhem_mode") is False
        and e.get("is_creator_trade") is False
        and e.get("elapsed_ms") is not None
        and 0 <= e["elapsed_ms"] <= 10_000
    ]
    trades.sort(key=lambda e: e["elapsed_ms"])
    for i, sell in enumerate(trades):
        if sell["is_buy"]:
            continue
        sol, token = float(sell["sol_amount"]), float(sell["token_amount"])
        post_vs = float(sell["virtual_sol_reserves_sol"])
        post_vt = float(sell["virtual_token_reserves"])
        pre_vs, pre_vt = post_vs + sol, post_vt - token
        if min(pre_vs, pre_vt, post_vs, post_vt) <= 0:
            continue
        pressure = 100 * sol / pre_vs
        impact = 100 * ((post_vs / post_vt) / (pre_vs / pre_vt) - 1)
        if pressure < 1 or impact > -1:
            continue
        all_age_first_sells += 1
        # Keep the earliest qualifying sell per mint. If it is too early,
        # exclude that mint rather than substituting a later sell.
        if float(sell["elapsed_ms"]) < min_sell_age_ms:
            pre_cutoff_first_sells += 1
            break
        qualifying_first_sells += 1

        future = [e for e in trades[i + 1:] if e["elapsed_ms"] > sell["elapsed_ms"]]
        if future:
            with_any_future_trade += 1
        flow = [e for e in future if e["elapsed_ms"] <= sell["elapsed_ms"] + 500]
        m500 = next((e for e in future if e["elapsed_ms"] >= sell["elapsed_ms"] + 500), None)
        m1000 = next((e for e in future if e["elapsed_ms"] >= sell["elapsed_ms"] + 1000), None)
        if m500 is not None:
            with_500ms_mark += 1
        if m1000 is not None and m1000["elapsed_ms"] <= 10_000:
            with_1000ms_mark += 1
        if m500 is None or m1000 is None or m1000["elapsed_ms"] > 10_000:
            break

        buyers = {e.get("trader_wallet") for e in flow if e["is_buy"] and e.get("trader_wallet")}
        buy_sol = sum(float(e["sol_amount"]) for e in flow if e["is_buy"])
        sell_sol = sum(float(e["sol_amount"]) for e in flow if not e["is_buy"])
        p_sell, p500, p1000 = (
            float(sell["spot_price_sol"]),
            float(m500["spot_price_sol"]),
            float(m1000["spot_price_sol"]),
        )
        interval = [
            e for e in future
            if m500["elapsed_ms"] <= e["elapsed_ms"] <= m1000["elapsed_ms"]
        ]
        hold = bool(interval) and min(float(e["spot_price_sol"]) for e in interval) > p_sell
        row = {
            "mint": launch["mint"], "age": float(sell["elapsed_ms"]),
            "impact": impact, "depth": pre_vs, "buyers": len(buyers),
            "net": buy_sol - sell_sol, "hold": hold,
            "rebound": 100 * (p500 / p_sell - 1),
            "lag": 100 * (p1000 / p500 - 1),
        }
        for h in (2000, 3000, 5000):
            mark = next((e for e in future if e["elapsed_ms"] >= sell["elapsed_ms"] + h), None)
            row[f"r{h}"] = (
                100 * (float(mark["spot_price_sol"]) / p1000 - 1)
                if mark is not None and mark["elapsed_ms"] <= 10_000 else None
            )
        rows.append(row)
        break

high = [r for r in rows if r["buyers"] >= 2 and r["net"] > 0]
controls = [r for r in rows if r["buyers"] == 0]

def match(age_limit, impact_limit, depth_limit):
    candidates = []
    for a in high:
        for b in controls:
            da = abs(a["age"] - b["age"])
            di = abs(a["impact"] - b["impact"])
            dd = abs(a["depth"] / b["depth"] - 1)
            if da <= age_limit and di <= impact_limit and dd <= depth_limit:
                score = da / age_limit + di / impact_limit + dd / depth_limit
                candidates.append((score, a, b))
    used_a, used_b, pairs = set(), set(), []
    for _, a, b in sorted(candidates, key=lambda x: x[0]):
        if a["mint"] in used_a or b["mint"] in used_b:
            continue
        used_a.add(a["mint"]); used_b.add(b["mint"])
        pairs.append((a, b))
    return pairs

def stats(vals):
    vals = [v for v in vals if v is not None and math.isfinite(v)]
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals), "mean": statistics.mean(vals),
        "median": statistics.median(vals),
        "positive": sum(v > 0 for v in vals),
    }

out = {
    "minimum_sell_age_ms": min_sell_age_ms,
    "all_age_first_qualifying_sells": all_age_first_sells,
    "pre_cutoff_first_sells_excluded": pre_cutoff_first_sells,
    "age_eligible_first_qualifying_sells": qualifying_first_sells,
    "with_any_future_trade": with_any_future_trade,
    "with_500ms_mark": with_500ms_mark,
    "with_1000ms_mark": with_1000ms_mark,
    "with_both_later_marks": len(rows),
    "flow_groups": {
        "multi_buyer_positive_net": len(high),
        "no_followup_buyers": len(controls),
        "any_buyer_positive_net": sum(r["buyers"] >= 1 and r["net"] > 0 for r in rows),
        "buyers_nonpositive_net": sum(r["buyers"] >= 1 and r["net"] <= 0 for r in rows),
    },
    "groups": {},
    "matching_sensitivity": {},
}
groups = {
    "multi_buyer_positive_net": high,
    "no_followup_buyers": controls,
}
for name, group in groups.items():
    out["groups"][name] = {
        "n": len(group),
        "median_impact_pct": statistics.median(r["impact"] for r in group),
        "price_hold_count": sum(r["hold"] for r in group),
        "price_hold_pct": 100 * sum(r["hold"] for r in group) / len(group),
        "sell_to_500ms": stats([r["rebound"] for r in group]),
        "500_to_1000ms": stats([r["lag"] for r in group]),
        "1000_to_2000ms": stats([r["r2000"] for r in group]),
        "1000_to_3000ms": stats([r["r3000"] for r in group]),
        "1000_to_5000ms": stats([r["r5000"] for r in group]),
    }

for limits in ((250, 1.5, .10), (500, 3, .20), (750, 5, .25), (1000, 5, .30)):
    age_limit, impact_limit, depth_limit = limits
    pairs = match(*limits)
    result = {
        "pairs": len(pairs),
        "price_hold_high": sum(a["hold"] for a, b in pairs),
        "price_hold_control": sum(b["hold"] for a, b in pairs),
        "high_only_hold": sum(a["hold"] and not b["hold"] for a, b in pairs),
        "control_only_hold": sum(b["hold"] and not a["hold"] for a, b in pairs),
        "forward_returns": {},
    }
    for field in ("lag", "r2000", "r3000", "r5000"):
        diffs, av, bv = [], [], []
        for a, b in pairs:
            if a[field] is None or b[field] is None:
                continue
            av.append(a[field]); bv.append(b[field]); diffs.append(a[field] - b[field])
        result["forward_returns"][field] = {
            "n": len(diffs),
            "high": stats(av), "control": stats(bv),
            "paired_difference": stats(diffs),
            "high_wins": sum(d > 0 for d in diffs),
        }
    out["matching_sensitivity"][f"age{age_limit}_impact{impact_limit}_depth{depth_limit}"] = result

print(json.dumps(out, indent=2))
