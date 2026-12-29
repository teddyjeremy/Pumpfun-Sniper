"""Session-separated audit of early demand breadth/concentration.

Research-only screen comparison. Uses the paired dataset's earliest linear
chain-position-1 decision per mint and its first observed successor. The
concentration cutoff is learned only from the training session's pressure
candidates; no threshold is fitted on the evaluation session.
"""
import argparse
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

# Direct execution sets sys.path[0] to analysis/, not the repository root.
# Add the root so sibling analysis modules resolve in GitHub Actions and locally.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.dynamic_strategy_selective_replay import _net_bps, _int, _number, read_jsonl


def _median(values):
    return statistics.median(values) if values else None


def _metrics(rows, extra_cost_bps=0.0):
    values = [row["net_bps"] - extra_cost_bps for row in rows
              if row.get("net_bps") is not None]
    unresolved = sum(row.get("net_bps") is None for row in rows)
    ordered = sorted(values)
    if ordered:
        tail_n = max(1, math.ceil(len(ordered) * 0.10))
        p10 = ordered[max(0, math.ceil(len(ordered) * 0.10) - 1)]
        cvar10 = statistics.mean(ordered[:tail_n])
    else:
        p10 = cvar10 = None
    return {
        "selected": len(rows),
        "resolved": len(values),
        "unresolved": unresolved,
        "mean_net_bps": statistics.mean(values) if values else None,
        "median_net_bps": _median(values),
        "positive_rate": (sum(v > 0 for v in values) / len(values)) if values else None,
        "p10_net_bps": p10,
        "worst_net_bps": ordered[0] if ordered else None,
        "cvar10_net_bps": cvar10,
        "additional_cost_stress_bps": extra_cost_bps,
    }


def _load_earliest_position_one(decisions_path, states_path, network_fee_lamports):
    states = defaultdict(dict)
    for row in read_jsonl(states_path):
        component = row.get("chain_component_id")
        position = _int(row.get("chain_position"))
        if component and position is not None:
            states[component][position] = row

    earliest = {}
    for row in read_jsonl(decisions_path):
        component = row.get("as_of_chain_component_id")
        position = _int(row.get("as_of_chain_position"))
        mint = row.get("mint")
        if not component or position != 1 or not mint:
            continue
        component_states = states.get(component, {})
        first_state = component_states.get(0)
        if first_state is None:
            continue
        first_slot = _int(first_state.get("slot"))
        order_key = (first_slot if first_slot is not None else 2**63 - 1, component)
        prior = earliest.get(mint)
        if prior is not None and prior[0] <= order_key:
            continue
        successor = component_states.get(2)
        net_bps = None
        if successor is not None:
            net_bps, _ = _net_bps(row, successor, network_fee_lamports)
        features = row.get("features") or {}
        reserves = row.get("entry_state_post_reserves") or []
        net_flow = _number(features.get("external_net_sol"))
        reserve_sol = (_number(reserves[0]) / 1_000_000_000
                       if len(reserves) == 2 and _number(reserves[0]) is not None
                       else None)
        pressure = (net_flow / reserve_sol
                    if net_flow is not None and reserve_sol is not None and reserve_sol > 0
                    else None)
        buyer_count = _int(features.get("unique_external_buyers"))
        concentration = _number(features.get("top_buyer_share"))
        earliest[mint] = (order_key, {
            "mint": mint,
            "component": component,
            "pressure": pressure,
            "unique_external_buyers": buyer_count,
            "top_buyer_share": concentration,
            "net_bps": net_bps,
        })
    return [item[1] for item in earliest.values()]


def run_audit(train_decisions, train_states, test_decisions, test_states,
              *, flow_threshold=0.02, minimum_train_support=20,
              network_fee_lamports=65_000):
    if not math.isfinite(flow_threshold):
        raise ValueError("flow_threshold must be finite")
    if type(minimum_train_support) is not int or minimum_train_support < 1:
        raise ValueError("minimum_train_support must be a positive integer")
    if type(network_fee_lamports) is not int or network_fee_lamports < 0:
        raise ValueError("network_fee_lamports must be a non-negative integer")

    train = _load_earliest_position_one(train_decisions, train_states, network_fee_lamports)
    test = _load_earliest_position_one(test_decisions, test_states, network_fee_lamports)
    train_pressure = [r for r in train if r["pressure"] is not None
                      and r["pressure"] > flow_threshold and r["top_buyer_share"] is not None]
    concentration_cutoff = _median([r["top_buyer_share"] for r in train_pressure])
    support_ok = len(train_pressure) >= minimum_train_support

    def cohorts(rows):
        pressure = [r for r in rows if r["pressure"] is not None
                    and r["pressure"] > flow_threshold]
        breadth_concentration = [
            r for r in pressure
            if support_ok and r["unique_external_buyers"] is not None
            and r["unique_external_buyers"] >= 2
            and r["top_buyer_share"] is not None
            and r["top_buyer_share"] <= concentration_cutoff
        ]
        return {
            "all": rows,
            "pressure_only": pressure,
            "pressure_plus_breadth_and_low_concentration": breadth_concentration,
        }

    test_cohorts = cohorts(test)
    result = {
        "schema_version": "pumpfun-breadth-concentration-audit-v1",
        "status": "research_only",
        "train": {
            "unique_mints": len(train),
            "pressure_candidates_with_concentration": len(train_pressure),
            "minimum_support": minimum_train_support,
            "support_satisfied": support_ok,
            "training_median_top_buyer_share": concentration_cutoff,
            "flow_threshold": flow_threshold,
        },
        "evaluation": {
            "unique_mints": len(test),
            "decision_point": "earliest linear reserve component, chain position 1 per mint",
            "outcome": "first observed successor in the same exact reserve component",
            "quote_basis": "fee-adjusted constant-product reserve quote proxy",
            "network_fee_lamports_per_side": network_fee_lamports,
            "cohorts": {},
        },
        "limitations": [
            "Evaluation archive is not an untouched holdout if previously inspected.",
            "First-successor reserve marks are not official SDK quotes or executable fills.",
            "Network fee is a fixed proxy; priority fees, impact, slippage, delay and failed exits are not measured.",
            "A missing successor remains unresolved and is never assigned zero return.",
            "Buyer count and concentration are descriptive wallet participation features, not identity, skill, bot or ownership evidence.",
            "This audit does not apply security, sellability, execution-provider or portfolio authorization gates.",
            "No result from this audit authorizes paper or live entry; it only compares market-screen hypotheses.",
        ],
    }
    for name, rows in test_cohorts.items():
        result["evaluation"]["cohorts"][name] = {
            "coverage_share": len(rows) / len(test) if test else None,
            "base": _metrics(rows),
            "additional_50bps_stress": _metrics(rows, 50.0),
            "additional_100bps_stress": _metrics(rows, 100.0),
        }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-decisions", required=True)
    parser.add_argument("--train-states", required=True)
    parser.add_argument("--test-decisions", required=True)
    parser.add_argument("--test-states", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--flow-threshold", type=float, default=0.02)
    parser.add_argument("--minimum-train-support", type=int, default=20)
    parser.add_argument("--network-fee-lamports", type=int, default=65_000)
    args = parser.parse_args()
    result = run_audit(
        args.train_decisions, args.train_states, args.test_decisions, args.test_states,
        flow_threshold=args.flow_threshold,
        minimum_train_support=args.minimum_train_support,
        network_fee_lamports=args.network_fee_lamports,
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "train": result["train"],
        "evaluation": result["evaluation"],
        "output": str(output),
    }, indent=2))


if __name__ == "__main__":
    main()
