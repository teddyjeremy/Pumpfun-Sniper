"""Run a transparent Run16 sensitivity grid without changing the frozen baseline.

Each cell reruns the same causal reserve-chain replay with a different entry
pressure threshold and minimum sell count in the five-event exit window.
Outputs include per-trade ledgers and win/loss counts. These are exploratory
reserve-quote proxies, not executable fills or independent validation.
"""
import argparse
import json
import tempfile
from pathlib import Path

from analysis.dynamic_strategy_selective_replay import build_replay


def read_rows(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def summarize(path, threshold, min_sells):
    rows = list(read_rows(path))
    values = [r["dynamic_exit_net_bps"] for r in rows
              if r.get("dynamic_exit_status") == "resolved"
              and isinstance(r.get("dynamic_exit_net_bps"), (int, float))]
    wins = sum(v > 0 for v in values)
    losses = sum(v <= 0 for v in values)
    return {
        "flow_threshold": threshold,
        "minimum_recent_external_sells": min_sells,
        "candidate_entries": len(rows),
        "resolved": len(values),
        "unresolved": len(rows) - len(values),
        "wins": wins,
        "losses": losses,
        "win_loss_ratio": wins / losses if losses else None,
        "win_rate": wins / len(values) if values else None,
        "mean_net_bps": sum(values) / len(values) if values else None,
        "median_net_bps": sorted(values)[len(values) // 2] if values else None,
        "positive_50pct_trades": sum(v >= 5000 for v in values),
        "negative_20pct_trades": sum(v <= -2000 for v in values),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--decisions", type=Path, required=True)
    p.add_argument("--chain-states", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--thresholds", default="0.02,0.03,0.04,0.05,0.06,0.08,0.10")
    p.add_argument("--minimum-sells", default="0,1,2,3")
    p.add_argument("--network-fee-lamports", type=int, default=65000)
    args = p.parse_args()
    thresholds = [float(x) for x in args.thresholds.split(",")]
    sell_counts = [int(x) for x in args.minimum_sells.split(",")]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        for threshold in thresholds:
            for min_sells in sell_counts:
                ledger = Path(tmp) / f"t{threshold:.4f}-s{min_sells}.jsonl"
                build_replay(args.decisions, args.chain_states, ledger,
                             threshold, args.network_fee_lamports, min_sells)
                result = summarize(ledger, threshold, min_sells)
                results.append(result)
                target = args.output_dir / f"trades_t{threshold:.4f}_s{min_sells}.jsonl"
                target.write_bytes(ledger.read_bytes())
    results.sort(key=lambda r: (
        r["win_loss_ratio"] if r["win_loss_ratio"] is not None else -1,
        r["mean_net_bps"] if r["mean_net_bps"] is not None else -1
    ), reverse=True)
    report = {
        "schema_version": "run16-selective-pressure-sensitivity-v1",
        "warning": "All outcomes are constant-product reserve quote proxies; no slippage, priority fee, delay/adverse selection, or signed fill evidence. Grid is exploratory and selected on Run16, not independent validation.",
        "best_cell": results[0] if results else None,
        "grid": results,
    }
    (args.output_dir / "sensitivity_summary.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
