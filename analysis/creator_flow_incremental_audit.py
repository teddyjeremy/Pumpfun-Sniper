#!/usr/bin/env python3
"""Audit whether first-10s creator net flow adds rank information beyond external flow."""
import argparse
import csv
import json
import math
from pathlib import Path


def rank(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        avg = (i + 1 + j) / 2.0
        for k in range(i, j):
            out[order[k]] = avg
        i = j
    return out


def corr(a, b):
    if len(a) != len(b) or len(a) < 3:
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    da = [x - ma for x in a]
    db = [x - mb for x in b]
    den = math.sqrt(sum(x*x for x in da) * sum(x*x for x in db))
    return sum(x*y for x, y in zip(da, db)) / den if den else None


def spearman(a, b):
    return corr(rank(a), rank(b))


def residualize(y, x):
    """Residualize ranked y against intercept + ranked x using OLS."""
    mx, my = sum(x) / len(x), sum(y) / len(y)
    vx = sum((v-mx)**2 for v in x)
    slope = sum((a-mx)*(b-my) for a, b in zip(x, y)) / vx if vx else 0.0
    intercept = my - slope * mx
    return [v - (intercept + slope*u) for v, u in zip(y, x)]


def load_snapshot(path):
    found = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            if int(row.get("snapshot_ms", -1)) != 10000:
                continue
            mint = row["mint"]
            if mint in found:
                raise ValueError(f"duplicate 10000ms feature row for {mint}")
            features = row.get("features") or {}
            found[mint] = {
                "creator_net_sell": float(features.get("creator_net_sell", 0.0)),
                "unique_buyer_rate": float(features.get("unique_buyer_rate", 0.0)),
                "effective_buyers": float(features.get("effective_buyers", 0.0)),
                "price_impact": float(features.get("price_impact", 0.0)),
                "wallet_recurrence": float(features.get("wallet_recurrence", 0.0)),
            }
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features-csv", required=True)
    ap.add_argument("--dynamic-features", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    snapshots = load_snapshot(args.dynamic_features)
    rows = []
    with open(args.features_csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            mint = row.get("mint")
            if mint in snapshots:
                merged = dict(row)
                merged.update(snapshots[mint])
                rows.append(merged)
    if len(rows) < 10:
        raise ValueError(f"only {len(rows)} joined mints; refusing thin audit")

    outcome = [float(r["return_pct"]) for r in rows]
    flow = [float(r["early_net_sol"]) for r in rows]
    creator = [float(r["creator_net_sell"]) for r in rows]
    creator_rank, flow_rank, outcome_rank = rank(creator), rank(flow), rank(outcome)
    partial = corr(residualize(creator_rank, flow_rank),
                   residualize(outcome_rank, flow_rank))

    correlations = {}
    for field in ("creator_net_sell", "early_net_sol", "unique_buyer_rate",
                  "effective_buyers", "price_impact", "wallet_recurrence",
                  "prior_sell_fraction"):
        valid = [r for r in rows if r.get(field) not in (None, "") and
                 str(r.get(field)).lower() != "nan"]
        if len(valid) >= 3:
            correlations[field] = {
                "n": len(valid),
                "spearman": spearman([float(r[field]) for r in valid],
                                     [float(r["return_pct"]) for r in valid]),
            }

    groups = {}
    for label, selected in (
        ("net_selling", [r for r in rows if float(r["creator_net_sell"]) > 0]),
        ("net_buying", [r for r in rows if float(r["creator_net_sell"]) < 0]),
        ("no_net_flow", [r for r in rows if float(r["creator_net_sell"]) == 0]),
    ):
        vals = sorted(float(r["return_pct"]) for r in selected)
        median = None if not vals else (
            vals[len(vals)//2] if len(vals) % 2 else
            (vals[len(vals)//2-1] + vals[len(vals)//2]) / 2
        )
        groups[label] = {"n": len(vals), "median_return_pct": median}

    result = {
        "n_joined": len(rows),
        "n_feature_snapshots": len(snapshots),
        "partial_spearman_creator_net_sell_controlling_early_net_sol": partial,
        "correlations": correlations,
        "creator_flow_groups": groups,
        "definition": "creator_net_sell=(creator sells SOL - creator buys SOL)/30 SOL; positive means net selling",
        "warnings": [
            "single-session exploratory reserve-mark outcome, not executable PnL",
            "creator identity uses TradeEvent.creator and is not canonical",
            "receipt-time ordering is not exact block-time ordering",
            "no independent holdout; no rule promotion",
        ],
    }
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
