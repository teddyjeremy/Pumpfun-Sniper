#!/usr/bin/env python3
"""Five-session point-in-time feature audit against strict-chain replay outcomes."""
from __future__ import annotations
import argparse, csv, json, math, random, statistics, zipfile
from collections import Counter, defaultdict
from pathlib import Path

FEATURES = [
    "net_buy_depth", "buy_depth", "sell_depth", "unique_buyer_rate",
    "effective_buyers", "top_buyer_share", "largest_buy_depth",
    "buy_acceleration", "late_net_flow", "sell_acceleration",
    "buy_flow_decay", "negative_net_flow", "creator_net_sell",
    "price_impact", "price_reclaim", "same_slot_buyer_breadth",
    "wallet_recurrence",
]

def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out, i = [0.0] * len(values), 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = (i + 1 + j) / 2
        for k in order[i:j]:
            out[k] = rank
        i = j
    return out

def pearson(x, y):
    if len(x) < 3 or len(x) != len(y):
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    den = math.sqrt(sum(v*v for v in dx) * sum(v*v for v in dy))
    return sum(a*b for a, b in zip(dx, dy)) / den if den else None

def spearman(x, y):
    return pearson(ranks(x), ranks(y)) if len(x) >= 3 else None

def bh_adjust(p_values):
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted, running, m = [1.0] * len(p_values), 1.0, len(p_values)
    for pos in range(m - 1, -1, -1):
        idx = order[pos]
        running = min(running, p_values[idx] * m / (pos + 1))
        adjusted[idx] = min(1.0, running)
    return adjusted

def latest_prior(snapshots, entry_ms):
    eligible = [r for r in snapshots if r.get("feature_basis") == "receipt_time_causal"
                and isinstance(r.get("snapshot_ms"), (int, float))
                and r["snapshot_ms"] < entry_ms]
    return max(eligible, key=lambda r: r["snapshot_ms"]) if eligible else None

def load_session(archive, session):
    names = archive.namelist()
    ff = [n for n in names if f"/s{session}/" in f"/{n}" and n.endswith("/dynamic_features.jsonl")]
    rf = [n for n in names if f"/s{session}/" in f"/{n}" and n.endswith("/strict-chain-replay/all-event-slippage-100bps.json")]
    if len(ff) != 1 or len(rf) != 1:
        raise ValueError(f"session {session}: expected one feature and replay file; found {len(ff)}, {len(rf)}")
    snapshots = defaultdict(list)
    for line in archive.read(ff[0]).decode("utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            snapshots[row["mint"]].append(row)
    return snapshots, json.loads(archive.read(rf[0]))

def stratified_test(rows, feature, permutations, rng):
    blocks, session_rho = [], {}
    for session in range(1, 6):
        group = [r for r in rows if r["session"] == session
                 and isinstance(r.get(feature), (int, float)) and math.isfinite(r[feature])]
        if len(group) < 3:
            continue
        xr, yr = ranks([r[feature] for r in group]), ranks([r["exit_net_pct"] for r in group])
        blocks.append((xr, yr))
        session_rho[str(session)] = spearman([r[feature] for r in group],
                                             [r["exit_net_pct"] for r in group])
    n = sum(len(x) for x, _ in blocks)
    if n < 8:
        return {"n": n, "rho": None, "p_value": None, "session_rho": session_rho}
    x, y = [v for a, _ in blocks for v in a], [v for _, b in blocks for v in b]
    observed, extreme = pearson(x, y), 0
    for _ in range(permutations):
        py = []
        for _, block_y in blocks:
            shuffled = block_y[:]
            rng.shuffle(shuffled)
            py.extend(shuffled)
        value = pearson(x, py)
        if value is not None and abs(value) >= abs(observed) - 1e-15:
            extreme += 1
    return {"n": n, "rho": observed, "p_value": (extreme + 1)/(permutations + 1),
            "session_rho": session_rho}

def analyse_archive(artifact_zip, permutations=3000, seed=20261227):
    rows, coverage = [], {}
    with zipfile.ZipFile(artifact_zip) as archive:
        for session in range(1, 6):
            snapshots, replay = load_session(archive, session)
            statuses, reasons, joined = Counter(), Counter(), 0
            for trade in replay.get("trades", []):
                statuses[trade.get("status", "unknown")] += 1
                if trade.get("status") == "unresolved":
                    reasons[trade.get("reason", "unspecified")] += 1
                if trade.get("status") != "resolved" or not isinstance(trade.get("exit_net_pct"), (int, float)):
                    continue
                entry_ms = trade.get("entry_ms")
                if not isinstance(entry_ms, (int, float)):
                    continue
                snap = latest_prior(snapshots.get(trade.get("mint"), []), entry_ms)
                if snap is None:
                    continue
                row = {"session": session, "mint": trade.get("mint"), "entry_ms": entry_ms,
                       "feature_snapshot_ms": snap["snapshot_ms"],
                       "snapshot_age_ms": entry_ms - snap["snapshot_ms"],
                       "exit": trade.get("exit"), "exit_net_pct": float(trade["exit_net_pct"])}
                features = snap.get("features") or {}
                for f in FEATURES:
                    v = features.get(f)
                    row[f] = float(v) if isinstance(v, (int, float)) else None
                rows.append(row)
                joined += 1
            coverage[str(session)] = {
                "candidate_rows": sum(statuses.values()), "resolved_entries": statuses["resolved"],
                "unresolved_rows": statuses["unresolved"],
                "no_entry_after_two_slot_wait": reasons["no_external_buy_after_two_slot_wait"],
                "entered_without_continuous_exit": reasons["no_continuous_later_slot_TP_or_SL"],
                "resolved_joined": joined,
                "resolved_without_prior_snapshot": statuses["resolved"] - joined,
            }
    if not rows:
        raise ValueError("no resolved entries have a strictly prior causal feature snapshot")
    rng, results = random.Random(seed), []
    for f in FEATURES:
        result = stratified_test(rows, f, permutations, rng)
        result["feature"] = f
        results.append(result)
    qs = bh_adjust([r["p_value"] if r["p_value"] is not None else 1.0 for r in results])
    for result, q in zip(results, qs):
        result["q_value_bh"] = q
    results.sort(key=lambda r: r["p_value"] if r["p_value"] is not None else 1.0)
    values = [r["exit_net_pct"] for r in rows]
    for session, item in coverage.items():
        cohort = [r for r in rows if r["session"] == int(session)]
        item["wins_joined"] = sum(r["exit_net_pct"] > 0 for r in cohort)
        item["losses_joined"] = sum(r["exit_net_pct"] <= 0 for r in cohort)
    return {
        "method": {
            "sessions": "sessions 1-5 only; session 6 not read",
            "entry_universe": "all-event strict-chain replay candidate rows; resolved rows represent entries, event-specific fees and 100 bps adverse slippage per side",
            "feature_join": "latest receipt_time_causal snapshot strictly earlier than actual entry_ms",
            "outcome": "same replay's exact reserve-chain TP/SL exit_net_pct",
            "pooling": "feature and outcome ranks within each session; outcome ranks permuted within session",
            "multiple_testing": f"Benjamini-Hochberg across {len(FEATURES)} features",
            "permutations": permutations, "seed": seed,
            "timestamp_limit": "receipt time is not exact execution time; same-slot ordering is not inferred",
        },
        "coverage": {
            "candidate_rows": sum(v["candidate_rows"] for v in coverage.values()),
            "resolved_entries": sum(v["resolved_entries"] for v in coverage.values()),
            "unresolved_rows": sum(v["unresolved_rows"] for v in coverage.values()),
            "no_entry_after_two_slot_wait": sum(v["no_entry_after_two_slot_wait"] for v in coverage.values()),
            "entered_without_continuous_exit": sum(v["entered_without_continuous_exit"] for v in coverage.values()),
            "resolved_joined": len(rows),
            "resolved_without_prior_snapshot": sum(v["resolved_without_prior_snapshot"] for v in coverage.values()),
            "wins_joined": sum(r["exit_net_pct"] > 0 for r in rows),
            "losses_joined": sum(r["exit_net_pct"] <= 0 for r in rows),
            "median_snapshot_age_ms": statistics.median(r["snapshot_age_ms"] for r in rows),
            "sessions": coverage,
        },
        "joined_outcomes": {"mean_net_pct": statistics.mean(values),
                            "median_net_pct": statistics.median(values),
                            "win_rate_pct": 100 * sum(v > 0 for v in values)/len(values)},
        "feature_results": results, "rows": rows,
        "warnings": [
            "Unresolved attempts are counted but are not assigned win/loss outcomes.",
            "Only resolved entries enter feature tests; this is a selected subset of the launch universe.",
            "Sessions 1-4 have very few resolved outcomes and little or no win/loss class balance.",
            "Nominal associations are exploratory; no entry, exit, sizing or trailing rule is approved.",
            "Wallet recurrence is not proof of common ownership, wallet skill or profitability.",
        ],
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact-zip", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--permutations", type=int, default=3000)
    args = ap.parse_args()
    result = analyse_archive(args.artifact_zip, args.permutations)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = result.pop("rows")
    with (out / "five_session_entry_context_rows.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out / "five_session_entry_context_summary.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
