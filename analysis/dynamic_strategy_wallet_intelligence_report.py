"""Per-launch pressure + prior-wallet-intelligence report.

This is a descriptive strategy research report, not a fitted model. It joins the
frozen >2% reserve-normalized pressure cohort to strictly-prior-slot wallet
context and the existing event-driven replay. It does not invent a wallet
quality score or promote an unvalidated wallet feature into a hard gate.
"""
import argparse
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from analysis.dynamic_strategy_wallet_source_adapter import (
    classify_source_wallet_intelligence,
)


def rows(path):
    with Path(path).open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if line.strip():
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError(f"{path}:{line_no}: expected object")
                yield row


def number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def summary(values):
    values = [v for v in values if v is not None and math.isfinite(v)]
    if not values:
        return {"n": 0, "mean_bps": None, "median_bps": None,
                "positive_rate": None, "worst_bps": None}
    return {"n": len(values), "mean_bps": statistics.mean(values),
            "median_bps": statistics.median(values),
            "positive_rate": sum(v > 0 for v in values) / len(values),
            "worst_bps": min(values)}


def group_label(wallet, field):
    value = number(wallet.get(field))
    if value is None:
        return "unknown"
    if value <= 0:
        return "zero"
    return "positive"


def build_report(decisions_path, wallets_path, replay_path, output_path):
    wallet_by_id = {}
    for row in rows(wallets_path):
        key = row.get("decision_id")
        if not key or key in wallet_by_id:
            raise ValueError("wallet decision_id missing or duplicated")
        wallet_by_id[key] = row

    replay_by_mint = {}
    for row in rows(replay_path):
        mint = row.get("mint")
        if mint:
            replay_by_mint[mint] = row

    earliest = {}
    for decision in rows(decisions_path):
        mint = decision.get("mint")
        pos = decision.get("as_of_chain_position")
        if not mint or pos != 1:
            continue
        prior = earliest.get(mint)
        slot = decision.get("as_of_slot")
        key = (slot if isinstance(slot, int) else 2**63 - 1,
               decision.get("as_of_chain_component_id") or "")
        if prior is None or key < prior[0]:
            earliest[mint] = (key, decision)

    all_rows = []
    for mint, (_, decision) in earliest.items():
        features = decision.get("features") or {}
        reserves = decision.get("entry_state_post_reserves") or []
        net_flow = number(features.get("external_net_sol"))
        reserve_sol = number(reserves[0]) / 1e9 if len(reserves) == 2 else None
        ratio = (net_flow / reserve_sol if net_flow is not None
                 and reserve_sol is not None and reserve_sol > 0 else None)
        wallet = wallet_by_id.get(decision.get("decision_id"), {})
        replay = replay_by_mint.get(mint, {})
        candidate = ratio is not None and ratio > 0.02
        wallet_diagnostics = (
            classify_source_wallet_intelligence(
                wallet, decision_id=decision.get("decision_id"),
                mint=mint, decision_slot=decision.get("as_of_slot"))
            if wallet else {
                "status": "unknown",
                "reason_codes": ["wallet_source_context_missing"],
            }
        )
        all_rows.append({
            "mint": mint, "decision_id": decision.get("decision_id"),
            "session_id": decision.get("session_id"),
            "as_of_slot": decision.get("as_of_slot"),
            "normalized_external_net_flow": ratio,
            "candidate_pressure_gt_0_02": candidate,
            "external_net_sol": net_flow,
            "recent_5_event_external_net_sol": features.get("recent_5_event_external_net_sol"),
            "recent_5_event_external_buy_count": features.get("recent_5_event_external_buy_count"),
            "recent_5_event_external_sell_count": features.get("recent_5_event_external_sell_count"),
            "unique_external_buyers": features.get("unique_external_buyers"),
            "top_buyer_share": features.get("top_buyer_share"),
            "reserve_spot_price_change": features.get("reserve_spot_price_change"),
            "wallet_history_status": wallet.get("status", "missing"),
            "wallet_source_diagnostics": wallet_diagnostics,
            "wallet_prior_history_coverage": wallet.get("wallet_prior_history_coverage"),
            "wallet_prior_other_mint_history_coverage": wallet.get("wallet_prior_other_mint_history_coverage"),
            "share_prior_multi_other_mint_among_history_wallets": wallet.get("share_prior_multi_other_mint_among_history_wallets"),
            "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets": wallet.get("share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets"),
            "top_indexed_wallet_prior_other_mint_volume_share": wallet.get("top_indexed_wallet_prior_other_mint_volume_share"),
            "launch_creator_prior_launch_count": wallet.get("launch_creator_prior_launch_count"),
            "launch_creator_prior_other_mint_trade_events": wallet.get("launch_creator_prior_other_mint_trade_events"),
            "dynamic_exit_status": replay.get("dynamic_exit_status", "not_selected"),
            "dynamic_exit_net_bps": replay.get("dynamic_exit_net_bps"),
            "first_successor_net_bps": replay.get("first_successor_net_bps"),
            "states_to_exit": replay.get("states_to_exit"),
        })

    candidates = [r for r in all_rows if r["candidate_pressure_gt_0_02"]]
    groups = defaultdict(list)
    for row in candidates:
        wallet_coverage = number(row["wallet_prior_history_coverage"])
        groups["wallet_history_" + ("unknown" if wallet_coverage is None else
                                     "none" if wallet_coverage == 0 else "some")].append(row)
        creator_count = number(row["launch_creator_prior_launch_count"])
        groups["creator_history_" + ("unknown" if creator_count is None else
                                      "none" if creator_count == 0 else "prior_launches")].append(row)
        seller_share = number(row["share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets"])
        groups["cross_mint_seller_history_" + ("unknown" if seller_share is None else
                                                 "none" if seller_share == 0 else "present")].append(row)

    cohort_reports = {}
    for label, members in sorted(groups.items()):
        cohort_reports[label] = {
            "candidate_count": len(members),
            "dynamic_exit_resolved": sum(r["dynamic_exit_status"] == "resolved" for r in members),
            "dynamic_exit_unresolved": sum(r["dynamic_exit_status"] != "resolved" for r in members),
            "dynamic_exit_net_bps": summary([number(r["dynamic_exit_net_bps"]) for r in members]),
            "first_successor_net_bps": summary([number(r["first_successor_net_bps"]) for r in members]),
        }

    report = {
        "schema_version": "pumpfun-pressure-wallet-intelligence-report-v1",
        "rule_under_review": {
            "entry": "earliest linear reserve component, chain position 1, cumulative external net SOL / post-entry virtual SOL reserves > 0.02",
            "exit": "first later state with exactly five recent external events and non-positive net SOL flow",
            "maximum_hold": None,
            "wallet_features": "strictly-lower-slot-only; descriptive diagnostics, not hard gates",
        },
        "coverage": {
            "unique_mints_with_position_1": len(all_rows),
            "pressure_candidates": len(candidates),
            "pressure_candidate_rate": len(candidates) / len(all_rows) if all_rows else None,
            "wallet_context_matched": sum(r["wallet_history_status"] == "pass" for r in all_rows),
            "wallet_source_diagnostics_available": sum(
                r["wallet_source_diagnostics"]["status"] == "available" for r in all_rows),
            "wallet_source_diagnostics_unknown": sum(
                r["wallet_source_diagnostics"]["status"] != "available" for r in all_rows),
            "candidate_exit_resolved": sum(r["dynamic_exit_status"] == "resolved" for r in candidates),
            "candidate_exit_unresolved": sum(r["dynamic_exit_status"] != "resolved" for r in candidates),
        },
        "candidate_outcomes": {
            "dynamic_exit_net_bps": summary([number(r["dynamic_exit_net_bps"]) for r in candidates]),
            "first_successor_net_bps": summary([number(r["first_successor_net_bps"]) for r in candidates]),
        },
        "wallet_intelligence_cohorts": cohort_reports,
        "interpretation": [
            "The 0.02 pressure threshold is an exploratory threshold previously inspected on Run13, not a validated independent edge.",
            "Wallet context is strictly prior-slot and incomplete archive coverage is not proof of a new wallet.",
            "No wallet cohort is promoted to an entry gate from this report; subgroup sizes and unresolved exits must be reviewed.",
            "Outcomes are constant-product reserve quote proxies with the replay's assumed network fee, not executable fills.",
        ],
        "per_launch": sorted(all_rows, key=lambda r: (r["session_id"] or "", r["mint"])),
    }
    Path(output_path).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                 encoding="utf-8")
    return {k: v for k, v in report.items() if k != "per_launch"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", required=True)
    parser.add_argument("--wallets", required=True)
    parser.add_argument("--replay", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(build_report(args.decisions, args.wallets, args.replay, args.output),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
