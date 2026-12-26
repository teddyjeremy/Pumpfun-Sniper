#!/usr/bin/env python3
"""Audit abstention/filter selectivity against archived exact-chain replay outcomes.

This is a diagnostic of the existing five binary first-2s checks, not threshold
optimization. It reports rejected launches, matched entries, resolved outcomes,
unresolved outcomes and net paper PnL separately.
"""
import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

LAMPORTS = 1_000_000_000
INITIAL_VIRTUAL_SOL = 30 * LAMPORTS
CHECKS = (
    "buyers_ge_2",
    "net_buy_depth_ge_2pct",
    "sell_depth_le_2pct",
    "largest_buyer_share_le_90pct",
    "late_500ms_net_depth_ge_0_5pct",
)


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def early_checks(raw_path):
    by_mint = defaultdict(list)
    for row in read_jsonl(raw_path):
        if row.get("status") != "successful" or row.get("mayhem_mode") is not False:
            continue
        try:
            ms = int(row["elapsed_ms"])
            slot = int(row["slot"])
            sol, tokens = int(row["sol_amount"]), int(row["token_amount"])
            x, y = int(row["virtual_sol_reserves"]), int(row["virtual_token_reserves"])
        except (KeyError, TypeError, ValueError):
            continue
        is_buy = bool(row.get("is_buy"))
        pre_x, pre_y = (x - sol, y + tokens) if is_buy else (x + sol, y - tokens)
        # Match strict-chain-curve-replay.load_raw eligibility exactly.
        if (ms >= 0 and sol > 0 and tokens > 0 and min(x, y, pre_x, pre_y) > 0
                and ms <= 2000 and row.get("mint")):
            by_mint[row["mint"]].append((row, ms, sol))

    output = {}
    for mint, rows in by_mint.items():
        external = [(r, ms, sol) for r, ms, sol in rows
                    if r.get("user") and r.get("user") != r.get("creator")]
        buys = [(r, ms, sol) for r, ms, sol in external if r.get("is_buy") is True]
        sells = [(r, ms, sol) for r, ms, sol in external if r.get("is_buy") is False]
        buyer_sol = Counter()
        for row, _, sol in buys:
            buyer_sol[row["user"]] += sol
        total_buy = sum(buyer_sol.values())
        net = sum(sol if row.get("is_buy") else -sol for row, _, sol in external)
        late = [(r, ms, sol) for r, ms, sol in external if 1500 <= ms <= 2000]
        late_net = sum(sol if row.get("is_buy") else -sol for row, _, sol in late)
        sell_sol = sum(sol for _, _, sol in sells)
        output[mint] = {
            "buyers_ge_2": len(buyer_sol) >= 2,
            "net_buy_depth_ge_2pct": net / INITIAL_VIRTUAL_SOL >= 0.02,
            "sell_depth_le_2pct": sell_sol / INITIAL_VIRTUAL_SOL <= 0.02,
            "largest_buyer_share_le_90pct":
                (max(buyer_sol.values(), default=0) / total_buy if total_buy else 1) <= 0.90,
            "late_500ms_net_depth_ge_0_5pct": late_net / INITIAL_VIRTUAL_SOL >= 0.005,
            "early_buyers": len(buyer_sol),
            "early_net_sol": net / LAMPORTS,
            "early_sell_sol": sell_sol / LAMPORTS,
            "late_net_sol": late_net / LAMPORTS,
            "top_buyer_share": max(buyer_sol.values(), default=0) / total_buy if total_buy else None,
        }
    return output


def summarize(selected, metrics, trades, sol_usd):
    matched = [trades[m] for m in selected if m in trades]
    resolved = [t for t in matched if t.get("status") == "resolved"]
    returns = [float(t["exit_net_pct"]) for t in resolved]
    pnl_usd = sum(float(t["exit_net_pct"]) / 100 *
                  (int(t["stake_lamports"]) / LAMPORTS * sol_usd) for t in resolved)
    return {
        "mints_selected": len(selected),
        "matched_entries": len(matched),
        "resolved": len(resolved),
        "unresolved": len(matched) - len(resolved),
        "positive_resolved": sum(v > 0 for v in returns),
        "negative_resolved": sum(v <= 0 for v in returns),
        "mean_resolved_net_pct": statistics.mean(returns) if returns else None,
        "median_resolved_net_pct": statistics.median(returns) if returns else None,
        "realized_paper_pnl_usd": pnl_usd,
        "unresolved_reasons": dict(Counter(t.get("reason", "unknown")
                                           for t in matched if t.get("status") != "resolved")),
    }


def run(raw_path, result_path, sol_usd=58.0):
    metrics = early_checks(raw_path)
    with open(result_path, encoding="utf-8") as handle:
        result = json.load(handle)
    policy = result["policies"]["fixed_8_5"]
    trades = {t["mint"]: t for t in policy["trades"]}
    universe = set(metrics)
    cohorts = {"no_filter_all_observed": universe}
    for check in CHECKS:
        cohorts[check] = {mint for mint, values in metrics.items() if values[check]}
    for minimum in (5, 4, 3, 2, 1):
        cohorts[f"at_least_{minimum}_of_5"] = {
            mint for mint, values in metrics.items()
            if sum(bool(values[k]) for k in CHECKS) >= minimum
        }
    summaries = {name: summarize(selected, metrics, trades, sol_usd)
                 for name, selected in cohorts.items()}
    return {
        "session": result.get("metadata", {}).get("session", Path(raw_path).parent.name),
        "screen_universe_mints": len(universe),
        "matched_replay_entries": len(trades),
        "checks": list(CHECKS),
        "cohorts": summaries,
        "limitations": [
            "The five existing binary checks are audited as-is; no thresholds were fitted.",
            "Only first-2-second external TradeEvents are features.",
            "Outcomes come from the supplied exact-linear-chain dynamic replay; unresolved paths remain unresolved.",
            "Resolved-only return summaries are conditional and must be read with coverage.",
            "Only sessions 4 and 5 are included in the current report; no independent holdout claim.",
            "The paper replay still has execution, latency, network-cost and fee-model limitations.",
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trade-events", required=True)
    parser.add_argument("--replay-json", required=True)
    parser.add_argument("--sol-usd", type=float, default=58.0)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    summary = run(args.trade_events, args.replay_json, args.sol_usd)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "selectivity_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    rows = []
    for name, values in summary["cohorts"].items():
        rows.append({"cohort": name, **values})
    with (out / "selectivity_cohorts.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
