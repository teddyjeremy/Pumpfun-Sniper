import argparse
import json
import math
import statistics
from collections import defaultdict

parser = argparse.ArgumentParser(description="Audit reserve-relative sell pressure and post-sell net flow in the first 10 seconds.")
parser.add_argument("tape", help="Path to reconstructed_tape.jsonl")
parser.add_argument("--output", default="sell-pressure-netflow-report.json")
parser.add_argument("--events", default="sell-pressure-netflow-events.jsonl")
args = parser.parse_args()

by_mint = defaultdict(list)
with open(args.tape, encoding="utf-8") as source:
    for line in source:
        row = json.loads(line)
        elapsed = row.get("elapsed_ms")
        if elapsed is None or elapsed < 0 or elapsed > 10_000:
            continue
        for trade in row.get("trade_instructions", []) or []:
            event = (trade or {}).get("decoded", {}).get("args", {})
            if not event or event.get("mayhem_mode") is True:
                continue
            try:
                sol = int(event.get("sol_amount") or 0) / 1e9
                tokens = int(event.get("token_amount") or 0) / 1e6
                virtual_sol = int(event.get("virtual_sol_reserves") or 0) / 1e9
                virtual_tokens = int(event.get("virtual_token_reserves") or 0) / 1e6
            except (TypeError, ValueError):
                continue
            if sol <= 0 or virtual_sol <= 0 or virtual_tokens <= 0:
                continue
            by_mint[row["mint"]].append({
                "t": float(elapsed),
                "seq": len(by_mint[row["mint"]]),
                "buy": bool(event.get("is_buy")),
                "sol": sol,
                "tokens": tokens,
                "virtual_sol": virtual_sol,
                "virtual_tokens": virtual_tokens,
                "user": event.get("user"),
                "price": virtual_sol / virtual_tokens,
            })

def summarize(values):
    values = [x for x in values if x is not None and math.isfinite(x)]
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "mean": round(statistics.mean(values), 3),
        "median": round(statistics.median(values), 3),
        "positive_pct": round(sum(x > 0 for x in values) / len(values) * 100, 1),
    }

observations = []
for mint, events in by_mint.items():
    # Receipt elapsed time is the primary key. Original tape lacks reliable transaction
    # indexes, so seq only preserves file order for equal elapsed values.
    events.sort(key=lambda x: (x["t"], x["seq"]))
    for index, sell in enumerate(events):
        if sell["buy"] or sell["t"] >= 9_000:
            continue
        # Event reserve values are treated as post-sell. Reconstruct pre-sell state.
        pre_sol = sell["virtual_sol"] + sell["sol"]
        pre_tokens = sell["virtual_tokens"] - sell["tokens"]
        if pre_sol <= 0 or pre_tokens <= 0:
            continue
        pressure_pct = sell["sol"] / pre_sol * 100
        pre_price = pre_sol / pre_tokens
        record = {
            "mint": mint,
            "elapsed_ms": sell["t"],
            "sell_pressure_pct": pressure_pct,
            "immediate_impact_pct": (sell["price"] / pre_price - 1) * 100,
        }
        for window in (250, 500, 1_000):
            window_events = [
                event for event in events[index + 1:]
                if sell["t"] < event["t"] <= sell["t"] + window
            ]
            buys = [event for event in window_events if event["buy"]]
            sells = [event for event in window_events if not event["buy"]]
            record[f"net_sol_{window}ms"] = (
                sum(event["sol"] for event in buys) -
                sum(event["sol"] for event in sells)
            )
            record[f"buyer_breadth_{window}ms"] = len({
                event["user"] for event in buys if event["user"]
            })
            if window_events:
                last_window_price = window_events[-1]["price"]
                record[f"same_window_return_{window}ms_pct"] = (
                    last_window_price / sell["price"] - 1
                ) * 100
                later = [
                    event for event in events[index + 1:]
                    if sell["t"] + window < event["t"] <= sell["t"] + 2 * window
                ]
                record[f"forward_return_{window}ms_pct"] = (
                    (later[-1]["price"] / last_window_price - 1) * 100
                    if later else None
                )
            else:
                record[f"same_window_return_{window}ms_pct"] = None
                record[f"forward_return_{window}ms_pct"] = None
        observations.append(record)

pressure_bands = {}
for low, high in ((0, .1), (.1, .5), (.5, 1), (1, 2), (2, 5), (5, 1_000)):
    group = [x for x in observations if low <= x["sell_pressure_pct"] < high]
    pressure_bands[f"{low}-{high}%"] = {
        "n": len(group),
        "immediate_impact": summarize([x["immediate_impact_pct"] for x in group]),
        "post_sell_500ms": summarize([x["same_window_return_500ms_pct"] for x in group]),
        "post_sell_1000ms": summarize([x["same_window_return_1000ms_pct"] for x in group]),
    }

base = [x for x in observations if .1 <= x["sell_pressure_pct"] < 2]
flow_groups = {}
conditions = {
    "positive_net": lambda x: x["net_sol_250ms"] > 0,
    "nonpositive_net": lambda x: x["net_sol_250ms"] <= 0,
    "positive_net_breadth2plus": lambda x: x["net_sol_250ms"] > 0 and x["buyer_breadth_250ms"] >= 2,
    "nonpositive_net_breadth2plus": lambda x: x["net_sol_250ms"] <= 0 and x["buyer_breadth_250ms"] >= 2,
}
for name, condition in conditions.items():
    group = [x for x in base if condition(x)]
    flow_groups[name] = {
        "n": len(group),
        "forward_250ms": summarize([x["forward_return_250ms_pct"] for x in group]),
        "forward_500ms": summarize([x["forward_return_500ms_pct"] for x in group]),
    }

report = {
    "dataset": "single historical replay session; first 10 seconds; normal mode; positive SOL and reserve values",
    "valid_mints": len(by_mint),
    "sell_events": len(observations),
    "pressure_bands": pressure_bands,
    "flow_250ms": flow_groups,
    "limitations": [
        "receipt-relative event time; transaction index and same-slot ordering unavailable",
        "reserve-derived spot marks, not executable $1 fills",
        "multiple sell events per mint are correlated",
        "one short historical collection session",
    ],
}
with open(args.output, "w", encoding="utf-8") as target:
    json.dump(report, target, indent=2)
with open(args.events, "w", encoding="utf-8") as target:
    for item in observations:
        target.write(json.dumps(item) + "\n")
print(f"Wrote {args.output} and {args.events}")
