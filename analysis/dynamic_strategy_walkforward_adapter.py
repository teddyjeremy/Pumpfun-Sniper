"""Adapter from causal walk-forward snapshots to the canonical entry contract.

Only an explicitly attached strategy_context can satisfy operational gates.
The legacy regime ledger is deliberately not treated as net utility: its TP/SL
payoff assumptions are research diagnostics, not a calibrated executable edge.
"""
from analysis.dynamic_strategy_contract import evaluate_entry


def evaluate_snapshot_entry(row, regime_state):
    context = row.get("strategy_context")
    if not isinstance(context, dict):
        context = {}
    return evaluate_entry(
        security_decision=context.get("security_decision", "unknown"),
        sellability_status=context.get("sellability_status", "unknown"),
        regime_state=regime_state,
        entry_utility_lcb=context.get("entry_utility_lcb"),
        execution_cost_status=context.get("execution_cost_status", "unknown"),
        capacity_available=context.get("capacity_available"),
    )
