"""Fail-closed adapter from causal walk-forward snapshots to entry contract."""
from analysis.dynamic_strategy_contract import evaluate_entry
from analysis.dynamic_strategy_utility import estimate_entry_net_utility


def evaluate_snapshot_entry(row, regime_state):
    context = row.get("strategy_context")
    if not isinstance(context, dict):
        context = {}
    utility = None
    utility_result = None
    utility_inputs = context.get("utility_inputs")
    if isinstance(utility_inputs, dict):
        utility_result = estimate_entry_net_utility(
            utility_inputs,
            confidence_multiplier=context.get("confidence_multiplier", 1.645),
        )
        if utility_result.get("status") == "pass":
            utility = utility_result["net_utility_lcb_return"]
    # An externally supplied LCB is accepted only as a separately versioned
    # upstream estimate; it is never copied from the legacy expert ledger.
    elif "entry_utility_lcb" in context:
        utility = context.get("entry_utility_lcb")
    decision = evaluate_entry(
        security_decision=context.get("security_decision", "unknown"),
        sellability_status=context.get("sellability_status", "unknown"),
        regime_state=regime_state,
        entry_utility_lcb=utility,
        execution_cost_status=context.get("execution_cost_status", "unknown"),
        capacity_available=context.get("capacity_available"),
    )
    return {"action": decision["action"], "reason_codes": decision["reason_codes"],
            "details": decision.get("details"), "utility": utility_result}
