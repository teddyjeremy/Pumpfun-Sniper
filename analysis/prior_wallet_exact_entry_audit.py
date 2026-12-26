#!/usr/bin/env python3
"""Prior-session wallet behaviour joined to exact-chain session-5 entry outcomes."""
from __future__ import annotations
import argparse
import csv
import json
import math
import statistics
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

SOL_MINT = "11111111111111111111111111111111"
HORIZON_MS = 10_000


def integer(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def read_trade_events(archive_path):
    with zipfile.ZipFile(archive_path) as archive:
        names = [n for n in archive.namelist() if n.endswith("trade_events.jsonl")]
        if len(names) != 1:
            raise ValueError(f"expected one trade_events.jsonl in {archive_path}, found {len(names)}")
        rows = []
        for line in archive.read(names[0]).decode("utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


def valid_event(row):
    return (
        row.get("status") in (None, "successful", "success")
        and row.get("mayhem_mode") is not True
        and row.get("quote_mint") in (None, SOL_MINT)
        and bool(row.get("user") and row.get("mint"))
        and row.get("is_buy") in (True, False)
    )


def build_profiles(prior_rows):
    wallet_totals = defaultdict(lambda: {
        "buys": 0, "sells": 0, "buy_tokens": 0, "sell_tokens": 0,
        "buy_sol": 0, "sell_sol": 0, "mints": set()
    })
    wallet_mint_events = defaultdict(list)
    for row in prior_rows:
        elapsed = row.get("elapsed_ms")
        if not valid_event(row) or elapsed is None or integer(elapsed) > HORIZON_MS:
            continue
        wallet = row["user"]
        agg = wallet_totals[wallet]
        agg["mints"].add(row["mint"])
        wallet_mint_events[(wallet, row["mint"])].append(row)
        if row["is_buy"]:
            agg["buys"] += 1
            agg["buy_tokens"] += integer(row.get("token_amount"))
            agg["buy_sol"] += integer(row.get("sol_amount"))
        else:
            agg["sells"] += 1
            agg["sell_tokens"] += integer(row.get("token_amount"))
            agg["sell_sol"] += integer(row.get("sol_amount"))

    profiles = {}
    for wallet, agg in wallet_totals.items():
        total_tokens = agg["buy_tokens"] + agg["sell_tokens"]
        if agg["buys"] < 1 or agg["buys"] + agg["sells"] < 2 or total_tokens <= 0:
            continue
        first_sell_times = []
        for (candidate, _mint), events in wallet_mint_events.items():
            if candidate != wallet:
                continue
            sells = [e for e in events if e.get("is_buy") is False]
            if sells:
                first_sell_times.append(min(integer(e.get("elapsed_ms")) for e in sells))
        profiles[wallet] = {
            "prior_events": agg["buys"] + agg["sells"],
            "prior_mints": len(agg["mints"]),
            "prior_sell_fraction": agg["sell_tokens"] / total_tokens,
            "prior_buy_sol": agg["buy_sol"],
            "prior_sell_sol": agg["sell_sol"],
            "median_first_sell_elapsed_ms": statistics.median(first_sell_times) if first_sell_times else None,
        }
    return profiles


def average_ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = (i + 1 + j) / 2.0
        for k in order[i:j]:
            ranks[k] = rank
        i = j
    return ranks


def pearson(x, y):
    if len(x) < 3 or len(x) != len(y):
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    denom = math.sqrt(sum(v*v for v in dx) * sum(v*v for v in dy))
    return sum(a*b for a, b in zip(dx, dy)) / denom if denom else None


def spearman(x, y):
    if len(x) < 3:
        return None
    return pearson(average_ranks(x), average_ranks(y))


def solve_linear(matrix, vector):
    n = len(vector)
    a = [list(matrix[i]) + [vector[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        scale = a[col][col]
        a[col] = [v / scale for v in a[col]]
        for row in range(n):
            if row == col:
                continue
            factor = a[row][col]
            a[row] = [u - factor*v for u, v in zip(a[row], a[col])]
    return [a[i][-1] for i in range(n)]


def partial_spearman(rows, feature, target, controls):
    clean = [r for r in rows if all(r.get(k) is not None for k in [feature, target, *controls])]
    if len(clean) < max(8, len(controls) + 4):
        return {"n": len(clean), "rho": None}
    keys = [feature, target, *controls]
    ranked = {k: average_ranks([float(r[k]) for r in clean]) for k in keys}
    X = [[1.0] + [ranked[k][i] for k in controls] for i in range(len(clean))]
    p = len(X[0])
    gram = [[sum(row[j]*row[k] for row in X) for k in range(p)] for j in range(p)]

    def residual(key):
        y = ranked[key]
        rhs = [sum(X[i][j]*y[i] for i in range(len(X))) for j in range(p)]
        beta = solve_linear(gram, rhs)
        if beta is None:
            return None
        return [y[i] - sum(X[i][j]*beta[j] for j in range(p)) for i in range(len(X))]

    rx, ry = residual(feature), residual(target)
    return {"n": len(clean), "rho": pearson(rx, ry) if rx and ry else None}


def analyse(prior_rows, current_rows, replay):
    profiles = build_profiles(prior_rows)
    events_by_mint = defaultdict(list)
    for row in current_rows:
        if valid_event(row) and row.get("elapsed_ms") is not None:
            events_by_mint[row["mint"]].append(row)

    policy = replay["policies"]["adaptive_combined_v3"]
    trades = policy["trades"]
    output = []
    for trade in trades:
        mint, entry_ms = trade["mint"], integer(trade.get("entry_ms"))
        # Strict receipt-time cutoff: the entry-time event and all later events are excluded.
        prior = [e for e in events_by_mint.get(mint, []) if integer(e.get("elapsed_ms")) < entry_ms]
        buys = [e for e in prior if e["is_buy"]]
        sells = [e for e in prior if not e["is_buy"]]
        buy_sol = sum(integer(e.get("sol_amount")) for e in buys)
        sell_sol = sum(integer(e.get("sol_amount")) for e in sells)
        known_buys = [e for e in buys if e["user"] in profiles]
        known_wallets = {e["user"] for e in known_buys}
        known_buy_sol = sum(integer(e.get("sol_amount")) for e in known_buys)
        weighted_prior_sell = sum(
            profiles[e["user"]]["prior_sell_fraction"] * integer(e.get("sol_amount"))
            for e in known_buys
        )
        high_prior_sell_buy_sol = sum(
            integer(e.get("sol_amount")) for e in known_buys
            if profiles[e["user"]]["prior_sell_fraction"] >= 0.5
        )
        known_wallet_sell_sol = sum(
            integer(e.get("sol_amount")) for e in sells if e["user"] in profiles
        )
        buyer_sol = Counter()
        for e in buys:
            buyer_sol[e["user"]] += integer(e.get("sol_amount"))
        buy_sizes = sorted(buyer_sol.values(), reverse=True)
        total_flow = buy_sol + sell_sol
        output.append({
            "mint": mint,
            "status": trade.get("status"),
            "entry_ms": entry_ms,
            "exit_net_pct": trade.get("exit_net_pct"),
            "peak_net_pct": trade.get("peak_net_pct"),
            "prior_events_before_entry": len(prior),
            "pre_entry_buy_sol": buy_sol / 1e9,
            "pre_entry_sell_sol": sell_sol / 1e9,
            "pre_entry_net_buy_sol": (buy_sol - sell_sol) / 1e9,
            "pre_entry_sell_share": sell_sol / total_flow if total_flow else None,
            "pre_entry_unique_buyers": len(buyer_sol),
            "pre_entry_top_buyer_share": buy_sizes[0] / buy_sol if buy_sizes and buy_sol else None,
            "known_wallet_buy_sol_share": known_buy_sol / buy_sol if buy_sol else 0.0,
            "known_wallet_buyer_count": len(known_wallets),
            "known_wallet_profile_coverage": len(known_wallets) / len(buyer_sol) if buyer_sol else 0.0,
            "prior_sell_fraction_buyweighted": weighted_prior_sell / known_buy_sol if known_buy_sol else None,
            "high_prior_seller_buy_share": high_prior_sell_buy_sol / buy_sol if buy_sol else 0.0,
            "known_prior_wallet_sell_share_of_sells": known_wallet_sell_sol / sell_sol if sell_sol else None,
        })

    resolved = [r for r in output if r["status"] == "resolved" and r["exit_net_pct"] is not None]

    def correlation(feature, target="exit_net_pct"):
        clean = [r for r in resolved if r.get(feature) is not None and r.get(target) is not None]
        return {"n": len(clean), "spearman_rho": spearman(
            [r[feature] for r in clean], [r[target] for r in clean])}

    def group_stats(predicate):
        group = [r for r in resolved if predicate(r)]
        vals = [r["exit_net_pct"] for r in group]
        return {
            "n": len(group),
            "wins": sum(v > 0 for v in vals),
            "losses": sum(v <= 0 for v in vals),
            "mean_net_pct": statistics.mean(vals) if vals else None,
            "median_net_pct": statistics.median(vals) if vals else None,
        }

    metrics = {
        feature: correlation(feature) for feature in [
            "prior_sell_fraction_buyweighted", "high_prior_seller_buy_share",
            "known_wallet_buy_sol_share", "known_prior_wallet_sell_share_of_sells",
            "pre_entry_net_buy_sol", "pre_entry_sell_share",
            "pre_entry_unique_buyers", "pre_entry_top_buyer_share",
        ]
    }
    for feature in ["prior_sell_fraction_buyweighted", "known_wallet_buy_sol_share",
                    "high_prior_seller_buy_share", "known_prior_wallet_sell_share_of_sells"]:
        metrics[feature]["partial_control_net_buy_and_buyer_count"] = partial_spearman(
            resolved, feature, "exit_net_pct",
            ["pre_entry_net_buy_sol", "pre_entry_unique_buyers"]
        )

    return {
        "method": {
            "prior_profile": "session-4 successful SOL-quoted, non-Mayhem TradeEvents in each mint's first 10 seconds; wallet needs >=1 buy, >=2 events and nonzero observed token volume",
            "current_features": "session-5 successful SOL-quoted, non-Mayhem events strictly earlier by local receipt elapsed_ms than actual adaptive-v3 entry_ms",
            "outcome": "same entry's exact reserve-chain adaptive_combined_v3 exit_net_pct and peak_net_pct",
            "unknown_wallets": "kept unknown; no prior profile is not assigned a low-risk score",
            "same_slot": "transaction_index is unavailable; receipt-time order is not asserted as chain execution order",
            "selection": "only actual adaptive-v3 entry attempts; no capacity-abstained candidates are assigned outcomes",
        },
        "coverage": {
            "prior_session_events": len(prior_rows),
            "current_session_events": len(current_rows),
            "prior_wallet_profiles": len(profiles),
            "prior_wallets_with_sell_fraction_ge_0_5": sum(
                p["prior_sell_fraction"] >= 0.5 for p in profiles.values()
            ),
            "entry_attempts": len(output),
            "resolved": len(resolved),
            "unresolved": len(output) - len(resolved),
            "resolved_with_prior_profiled_wallet_buys": sum(
                r["prior_sell_fraction_buyweighted"] is not None for r in resolved
            ),
        },
        "overall_resolved_outcomes": {
            "wins": sum(r["exit_net_pct"] > 0 for r in resolved),
            "losses": sum(r["exit_net_pct"] <= 0 for r in resolved),
            "mean_net_pct": statistics.mean(r["exit_net_pct"] for r in resolved) if resolved else None,
            "median_net_pct": statistics.median(r["exit_net_pct"] for r in resolved) if resolved else None,
        },
        "feature_associations": metrics,
        "descriptive_groups": {
            "any_high_prior_seller_buy_before_entry": group_stats(
                lambda r: (r["high_prior_seller_buy_share"] or 0) > 0
            ),
            "no_high_prior_seller_buy_before_entry": group_stats(
                lambda r: (r["high_prior_seller_buy_share"] or 0) == 0
            ),
            "any_prior_profiled_wallet_buy_before_entry": group_stats(
                lambda r: r["prior_sell_fraction_buyweighted"] is not None
            ),
            "no_prior_profiled_wallet_buy_before_entry": group_stats(
                lambda r: r["prior_sell_fraction_buyweighted"] is None
            ),
        },
        "rows": output,
        "warnings": [
            "This is a single chronological prior/current session pair, not independent multi-session confirmation.",
            "Only 53 resolved entries; wallet-profile buy coverage is sparse.",
            "Prior sell fraction is observed token volume sold divided by observed bought plus sold volume, not wallet profitability or intent.",
            "The 50% subgroup display is exploratory and is not an approved cutoff.",
            "Resolved-only associations are subject to selection bias; unresolved entries remain unresolved.",
            "No feature is promoted to entry, exit, sizing or dynamic stop logic.",
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prior-events-zip", required=True)
    ap.add_argument("--current-events-zip", required=True)
    ap.add_argument("--replay-zip", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    prior_rows = read_trade_events(args.prior_events_zip)
    current_rows = read_trade_events(args.current_events_zip)
    with zipfile.ZipFile(args.replay_zip) as archive:
        replay = json.loads(archive.read("session5-adaptive-v3-delay-0.json"))
    result = analyse(prior_rows, current_rows, replay)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = result.pop("rows")
    with (out / "prior_wallet_exact_entry_rows.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out / "prior_wallet_exact_entry_summary.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
