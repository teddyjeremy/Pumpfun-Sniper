import unittest

from analysis.dynamic_strategy_walkforward_adapter import evaluate_snapshot_entry


class DynamicStrategyWalkforwardAdapterTests(unittest.TestCase):
    def test_legacy_snapshot_abstains_without_security_or_cost_context(self):
        result = evaluate_snapshot_entry(
            {"snapshot_ms": 2000, "features": {"net_buy_depth": 1.0}},
            "organic_expansion",
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("security_not_eligible_or_unknown", result["reason_codes"])
        self.assertIn("sellability_not_verified", result["reason_codes"])

    def test_legacy_expert_utility_is_not_promoted_to_entry_utility(self):
        result = evaluate_snapshot_entry(
            {"lower_confidence_utility": 99.0},
            "organic_expansion",
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("entry_utility_bound_missing", result["reason_codes"])

    def test_complete_explicit_context_can_pass_contract(self):
        row = {"strategy_context": {
            "security_decision": "eligible_for_strategy_screen",
            "sellability_status": "pass",
            "entry_utility_lcb": 0.01,
            "execution_cost_status": "pass",
            "capacity_available": True,
        }}
        result = evaluate_snapshot_entry(row, "organic_expansion")
        self.assertEqual(result["action"], "enter")

    def test_missing_capacity_or_unknown_regime_abstains(self):
        context = {
            "security_decision": "eligible_for_strategy_screen",
            "sellability_status": "pass",
            "entry_utility_lcb": 0.01,
            "execution_cost_status": "pass",
        }
        self.assertEqual(evaluate_snapshot_entry(
            {"strategy_context": context}, "organic_expansion"
        )["action"], "abstain")
        context["capacity_available"] = True
        self.assertEqual(evaluate_snapshot_entry(
            {"strategy_context": context}, "unknown"
        )["action"], "abstain")


if __name__ == "__main__":
    unittest.main()
