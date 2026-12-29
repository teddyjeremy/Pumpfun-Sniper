"""Build causal, receipt-time microstructure features from exact reserve chains.

All event windows use local confirmed-notification receipt times and exact
within-component reserve-chain position. Z baselines use strictly lower slots;
same-slot observations never update one another's baseline. Research only.
"""
from __future__ import annotations

import argparse
import json
from bisect import bisect_right
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import median

SCHEMA = "pumpfun-causal-microstructure-v1"
LAMPORTS = Decimal("1000000000")
FEATURES = ("net_buy_depth", "buy_acceleration", "unique_buyer_rate",
            "effective_buyers", "price_impact", "sell_depth")


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"{path}:{line_no}: expected object")
                yield line_no, row


def as_ms(value):
    from datetime import datetime, timezone
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return int(parsed.astimezone(timezone.utc).timestamp() * 1000)


def as_decimal(value):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return result if result.is_finite() else None


def index_unique(path, fields):
    result = {}
    for line_no, row in read_jsonl(path):
        key = tuple(row.get(name) for name in fields)
        if any(value is None for value in key):
            raise ValueError(f"{path}:{line_no}: missing key {fields}")
        if key in result:
            raise ValueError(f"{path}:{line_no}: duplicate key {key}")
        result[key] = (line_no, row)
    return result


def build_histories(chain_states_path, trade_index):
    histories = defaultdict(list)
    for state_line, state in read_jsonl(chain_states_path):
        key = (state.get("mint"), state.get("signature"),
               state.get("instruction_index"), state.get("inner_instruction_index"))
        trade_pair = trade_index.get(key)
        if trade_pair is None:
            continue
        trade_line, trade = trade_pair
        observed_ms = as_ms(trade.get("received_at"))
        sol_reserve = state.get("post_virtual_sol_reserves")
        token_reserve = state.get("post_virtual_token_reserves")
        amount = as_decimal(trade.get("sol_amount"))
        user = trade.get("user")
        if (observed_ms is None or not isinstance(sol_reserve, int)
                or not isinstance(token_reserve, int) or sol_reserve <= 0
                or token_reserve <= 0 or amount is None or amount < 0 or not user):
            continue
        histories[(state["mint"], state["chain_component_id"])].append({
            "position": state["chain_position"], "time_ms": observed_ms,
            "reserve_sol": sol_reserve, "reserve_token": token_reserve,
            "price": Decimal(sol_reserve) / Decimal(token_reserve),
            "amount_lamports": amount, "user": user,
            "is_buy": bool(trade.get("is_buy")),
            "launch_creator": trade.get("launch_creator"),
            "event_creator": trade.get("trade_event_creator") or trade.get("creator"),
            "state_line": state_line, "trade_line": trade_line,
        })
    for values in histories.values():
        values.sort(key=lambda row: row["position"])
        times = [row["time_ms"] for row in values]
        # Exact reserve-chain order must not run backwards on the receipt clock.
        if any(times[i] < times[i-1] for i in range(1, len(times))):
            raise ValueError("receipt-time inversion inside a linear reserve component")
    return histories


def _external(row, launch_creator):
    user = row["user"]
    return user != launch_creator and user != row["event_creator"]


def compute_raw_features(decision, history):
    component = (decision.get("mint"), decision.get("as_of_chain_component_id"))
    events = history.get(component, [])
    position = decision.get("as_of_chain_position")
    if not isinstance(position, int):
        return {name: None for name in FEATURES}, {"reason": "chain_position_missing"}
    positions = [row["position"] for row in events]
    end = bisect_right(positions, position)
    prefix = events[:end]
    current = prefix[-1] if prefix and prefix[-1]["position"] == position else None
    if current is None:
        return {name: None for name in FEATURES}, {"reason": "current_chain_state_missing"}
    as_of_ms = current["time_ms"]
    reserve = Decimal(current["reserve_sol"])
    creator = decision.get("launch_creator")
    external = [row for row in prefix
                if row["time_ms"] <= as_of_ms and _external(row, creator)]
    five = [row for row in external if as_of_ms - 5000 < row["time_ms"] <= as_of_ms]
    two = [row for row in external if as_of_ms - 2000 < row["time_ms"] <= as_of_ms]
    prior_two = [row for row in external
                 if as_of_ms - 4000 < row["time_ms"] <= as_of_ms - 2000]

    def flow(rows, is_buy):
        return sum((r["amount_lamports"] for r in rows if r["is_buy"] == is_buy),
                   Decimal(0))
    buy5, sell5 = flow(five, True), flow(five, False)
    buy2, buy_prev2 = flow(two, True), flow(prior_two, True)
    wallet_buys = defaultdict(Decimal)
    for row in five:
        if row["is_buy"]:
            wallet_buys[row["user"]] += row["amount_lamports"]
    total_buy = sum(wallet_buys.values(), Decimal(0))
    effective = (float(total_buy * total_buy /
                       sum((amount * amount for amount in wallet_buys.values()), Decimal(0)))
                 if total_buy > 0 else None)
    price_rows = [row for row in prefix
                  if as_of_ms - 5000 < row["time_ms"] <= as_of_ms
                  and row["position"] < current["position"]]
    current_price = as_decimal(current["price"])
    baseline_price = as_decimal(price_rows[0]["price"]) if price_rows else None
    price_impact = (float(current_price / baseline_price - Decimal(1))
                    if current_price is not None and baseline_price is not None
                    and baseline_price > 0 else None)
    values = {
        "net_buy_depth": float((buy5 - sell5) / reserve),
        "buy_acceleration": float((buy2 - buy_prev2) / reserve / Decimal(2)),
        "unique_buyer_rate": len({r["user"] for r in five if r["is_buy"]}) / 5.0,
        "effective_buyers": effective,
        "price_impact": price_impact,
        "sell_depth": float(sell5 / reserve),
    }
    return values, {
        "as_of_ms": as_of_ms, "timestamp_basis": "local_confirmed_notification_receipt",
        "window_2s_external_events": len(two),
        "window_5s_external_events": len(five),
        "window_5s_unique_buyers": len(wallet_buys),
        "reserve_lamports": current["reserve_sol"],
        "price_impact_baseline_position": price_rows[0]["position"] if price_rows else None,
    }


def _robust_z(value, prior, min_prior=20, max_prior=200, clip=4.0):
    if value is None:
        return None, len(prior), "raw_feature_unknown"
    xs = [float(x) for x in prior[-max_prior:] if x is not None]
    if len(xs) < min_prior:
        return None, len(xs), "insufficient_strictly_prior_slots"
    center = median(xs)
    deviations = [abs(x - center) for x in xs]
    mad = median(deviations)
    scale = 1.4826 * mad
    if scale <= 1e-12:
        ordered = sorted(xs)
        q1 = ordered[int(0.25 * (len(ordered)-1))]
        q3 = ordered[int(0.75 * (len(ordered)-1))]
        scale = (q3 - q1) / 1.349
    if scale <= 1e-12:
        return None, len(xs), "prior_scale_zero"
    z = (float(value) - center) / scale
    return max(-clip, min(clip, z)), len(xs), "complete"


def causal_z_by_slot(rows, min_prior=20, max_prior=200):
    """Transform each slot from lower-slot samples, then update after the slot."""
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.get("as_of_slot")].append(row)
    prior = {name: [] for name in FEATURES}
    output = {}
    for slot in sorted(k for k in grouped if isinstance(k, int)):
        slot_rows = grouped[slot]
        pending = {name: [] for name in FEATURES}
        for row in slot_rows:
            z_features, coverage = {}, {}
            raw = row["raw_features"]
            for name in FEATURES:
                z, n, status = _robust_z(raw.get(name), prior[name],
                                         min_prior=min_prior, max_prior=max_prior)
                z_features[name] = z
                coverage[name] = {"status": status, "prior_sample_count": n}
                if raw.get(name) is not None:
                    pending[name].append(raw[name])
            output[row["decision_id"]] = {
                "schema_version": SCHEMA, "decision_id": row["decision_id"],
                "mint": row.get("mint"), "as_of_slot": slot,
                "as_of_chain_component_id": row.get("as_of_chain_component_id"),
                "as_of_chain_position": row.get("as_of_chain_position"),
                "causal_z_features": z_features, "coverage": coverage,
                "baseline_rule": "strictly_lower_slots_only",
                "timestamp_basis": "local_confirmed_notification_receipt",
            }
        for name in FEATURES:
            prior[name].extend(pending[name])
            prior[name] = prior[name][-max_prior:]
    return output


def build(decisions_path, chain_states_path, trade_events_path, output_path, summary_path,
          min_prior=20, max_prior=200):
    trades = index_unique(trade_events_path, ("mint", "signature",
                                              "instruction_index", "inner_instruction_index"))
    histories = build_histories(chain_states_path, trades)
    rows = []
    joins = Counter()
    for line, decision in read_jsonl(decisions_path):
        raw, diagnostics = compute_raw_features(decision, histories)
        rows.append({
            "decision_id": decision.get("decision_id"), "mint": decision.get("mint"),
            "as_of_slot": decision.get("as_of_slot"),
            "as_of_chain_component_id": decision.get("as_of_chain_component_id"),
            "as_of_chain_position": decision.get("as_of_chain_position"),
            "raw_features": raw, "diagnostics": diagnostics,
        })
        joins["current_state_joined"] += int(diagnostics.get("reason") is None)
    transformed = causal_z_by_slot(rows, min_prior=min_prior, max_prior=max_prior)
    counts = Counter()
    with Path(output_path).open("w", encoding="utf-8") as output:
        for row in rows:
            result = transformed[row["decision_id"]]
            output_row = {
                **result, "raw_features": row["raw_features"],
                "diagnostics": row["diagnostics"],
            }
            output.write(json.dumps(output_row, sort_keys=True, separators=(",", ":")) + "\n")
            for name, value in result["causal_z_features"].items():
                counts[name + "_z_available"] += int(value is not None)
    summary = {
        "schema_version": SCHEMA + "-summary", "decision_count": len(rows),
        "current_state_joined_count": joins["current_state_joined"],
        "z_feature_available_counts": dict(sorted(counts.items())),
        "min_prior_samples": min_prior, "max_prior_samples": max_prior,
        "baseline_rule": "strictly_lower_slots_only",
        "timestamp_basis": "local_confirmed_notification_receipt",
        "historical_policy_decisions_performed": 0, "live_execution_enabled": False,
        "interpretation": "causal feature diagnostics only; no strategy authorization or profitability claim",
    }
    Path(summary_path).write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--chain-states", required=True)
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--min-prior", type=int, default=20)
    parser.add_argument("--max-prior", type=int, default=200)
    args = parser.parse_args()
    print(json.dumps(build(args.decisions, args.chain_states, args.trade_events,
                           args.output, args.summary, args.min_prior, args.max_prior),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
