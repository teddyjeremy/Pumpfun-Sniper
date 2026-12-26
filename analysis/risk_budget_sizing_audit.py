#!/usr/bin/env python3
"""Audit portfolio stress budgets, realized losses, abstentions and concurrent exposure."""
import argparse
import json
import statistics
import zipfile
from pathlib import Path


def audit_document(document, sol_usd=58.0, policy_name="adaptive_trailing_stop_v2"):
    if policy_name not in document.get("policies", {}):
        raise ValueError(f"policy not found in replay: {policy_name}")
    block = document["policies"][policy_name]
    trades = block["trades"]
    resolved = [t for t in trades if t.get("status") == "resolved"]
    unresolved = [t for t in trades if t.get("status") not in ("resolved", "abstained")]
    abstained = [t for t in trades if t.get("status") == "abstained"]
    observed_losses = []
    budget_breaches = []
    unmarked_unresolved_stake = 0.0
    planned_budget_sum = 0.0
    stake_values = []
    realized_pnl = 0.0
    for trade in trades:
        if trade.get("status") == "abstained":
            continue
        stake = float(trade.get("stake_lamports", 0)) / 1_000_000_000 * sol_usd
        stake_values.append(stake)
        planned = trade.get("planned_stress_loss_usd")
        if planned is not None:
            planned_budget_sum += float(planned)
        if trade.get("status") == "resolved":
            net_pct = float(trade["exit_net_pct"])
            loss = max(0.0, -net_pct / 100.0 * stake)
            realized_pnl += net_pct / 100.0 * stake
        else:
            mark = trade.get("last_mark_net_pct")
            if mark is None:
                unmarked_unresolved_stake += stake
                continue
            loss = max(0.0, -float(mark) / 100.0 * stake)
        observed_losses.append(loss)
        if planned is not None and loss > float(planned) + 1e-8:
            budget_breaches.append({
                "mint": trade.get("mint"),
                "observed_loss_usd": loss,
                "planned_stress_loss_usd": float(planned),
                "multiple": loss / float(planned) if planned else None,
                "status": trade.get("status"),
            })
    exposure = block.get("portfolio_exposure", {})
    resolved_returns = [float(t["exit_net_pct"]) for t in resolved]
    metadata = document.get("metadata", {})
    budget_usd = None
    if metadata.get("account_equity_usd") is not None and metadata.get("portfolio_risk_budget_pct") is not None:
        budget_usd = float(metadata["account_equity_usd"]) * float(metadata["portfolio_risk_budget_pct"]) / 100.0
    realized_plus_open = exposure.get("realized_loss_plus_terminal_reserved_risk_usd")
    return {
        "policy": policy_name,
        "entries": len(trades),
        "resolved": len(resolved),
        "resolved_mean_net_pct": statistics.mean(resolved_returns) if resolved_returns else None,
        "resolved_median_net_pct": statistics.median(resolved_returns) if resolved_returns else None,
        "worst_resolved_net_pct": min(resolved_returns) if resolved_returns else None,
        "unresolved": len(unresolved),
        "abstained": len(abstained),
        "abstention_reasons": {
            key: sum(t.get("reason") == key for t in abstained)
            for key in sorted({t.get("reason") for t in abstained})
        },
        "stake_usd": {
            "min": min(stake_values) if stake_values else None,
            "median": statistics.median(stake_values) if stake_values else None,
            "max": max(stake_values) if stake_values else None,
        },
        "per_trade_planned_stress_budget_sum_usd": planned_budget_sum,
        "max_observed_loss_per_position_usd": max(observed_losses) if observed_losses else None,
        "sum_observed_position_losses_usd": sum(observed_losses),
        "positions_exceeding_planned_stress_budget": len(budget_breaches),
        "largest_budget_breach_multiple": max((x["multiple"] for x in budget_breaches), default=0),
        "budget_breach_examples": sorted(budget_breaches, key=lambda x: x["multiple"], reverse=True)[:5],
        "unresolved_without_post_entry_mark": sum(
            1 for t in unresolved if t.get("last_mark_net_pct") is None),
        "unmarked_unresolved_stake_usd": unmarked_unresolved_stake,
        "realized_net_pnl_usd": realized_pnl,
        "realized_loss_usd": exposure.get("realized_loss_usd"),
        "terminal_reserved_stress_loss_usd": exposure.get("terminal_reserved_stress_loss_usd"),
        "risk_budget_usd": budget_usd,
        "realized_loss_plus_terminal_reserved_risk_usd": realized_plus_open,
        "realized_plus_open_risk_as_budget_multiple": (
            float(realized_plus_open) / budget_usd
            if realized_plus_open is not None and budget_usd else None
        ),
        "session_loss_budget_usage": {
            "max_realized_loss_used_at_entry_usd": max(
                (float(t.get("session_realized_loss_used_usd_at_entry", 0.0))
                 for t in trades if t.get("session_realized_loss_used_usd_at_entry") is not None),
                default=None),
            "min_available_risk_at_entry_usd": min(
                (float(t.get("session_available_risk_usd_at_entry"))
                 for t in trades if t.get("session_available_risk_usd_at_entry") is not None),
                default=None),
            "min_remaining_after_batch_usd": min(
                (float(t.get("session_budget_remaining_after_batch_usd"))
                 for t in trades if t.get("session_budget_remaining_after_batch_usd") is not None),
                default=None),
        },
        "peak_concurrent_positions": exposure.get("peak_concurrent_positions"),
        "peak_committed_stake_usd": exposure.get("peak_committed_stake_usd"),
        "terminal_unresolved_stake_usd": exposure.get("terminal_unresolved_stake_usd"),
        "drawdown_estimate_usd": exposure.get("max_mark_to_market_drawdown_estimate_usd"),
    }


def read_scenarios(source_path, sol_usd=58.0, policy_name="adaptive_trailing_stop_v2"):
    scenarios = {}
    source = Path(source_path)
    if source.is_dir():
        for file_path in sorted(source.rglob("dynamic-exit-*.json")):
            name = file_path.name
            if name.startswith(("dynamic-exit-riskbudget-", "dynamic-exit-sessionrisk-",
                                "dynamic-exit-risk_budget-", "dynamic-exit-session_risk_budget-")) \
                    and name.endswith("-100bps.json"):
                document = json.loads(file_path.read_text(encoding="utf-8"))
                scenarios[name] = audit_document(document, sol_usd, policy_name)
    else:
        with zipfile.ZipFile(source_path) as archive:
            for name in sorted(n for n in archive.namelist()
                               if n.startswith(("dynamic-exit-riskbudget-", "dynamic-exit-sessionrisk-",
                                                 "dynamic-exit-risk_budget-", "dynamic-exit-session_risk_budget-"))
                               and n.endswith("-100bps.json")):
                document = json.loads(archive.read(name))
                scenarios[name] = audit_document(document, sol_usd)
    if not scenarios:
        raise ValueError(f"{source_path}: no risk-budget scenario files found")
    return scenarios

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--session4-zip", required=True)
    parser.add_argument("--session5-zip", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sol-usd", type=float, default=58.0)
    parser.add_argument("--policy", default="adaptive_trailing_stop_v2")
    args = parser.parse_args()
    result = {
        "sol_usd": args.sol_usd,
        "policy": args.policy,
        "risk_budget_scope": {
            "risk_budget": "maximum concurrent open stress budget divided across max_open_positions; realized losses do not reduce future allocations",
            "session_risk_budget": "cumulative session loss budget; realized losses and active open reserves reduce remaining capacity; realized profits do not replenish it",
        },
        "session4": read_scenarios(args.session4_zip, args.sol_usd, args.policy),
        "session5": read_scenarios(args.session5_zip, args.sol_usd, args.policy),
        "interpretation_limits": [
            "resolved losses are executable successor-state outcomes; unresolved last marks are not fills",
            "unresolved positions without a post-entry mark are unpriced, not zero-loss",
            "the concurrent-open budget is divided by max_open_positions and is reused after an observed exit",
            "the cumulative session mode subtracts realized losses and active open reserves before sizing later entries; it is not a guarantee against losses beyond the modeled stress fraction",
            "the replay assumes a constant SOL/USD conversion and excludes some network/priority costs",
            "a 100 percent stress assumption protects only against losing the modeled stake; fees and gaps can still create excess loss",
        ],
    }
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for session in ("session4", "session5"):
        print(session, json.dumps(result[session], indent=2))


if __name__ == "__main__":
    main()
