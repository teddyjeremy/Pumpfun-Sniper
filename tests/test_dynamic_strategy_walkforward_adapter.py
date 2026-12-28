import unittest

from analysis.dynamic_strategy_walkforward_adapter import evaluate_snapshot_entry


class DynamicStrategyWalkforwardAdapterTests(unittest.TestCase):
    def context(self):
        return {
            "security_decision": "eligible_for_strategy_screen",
            "sellability_status": "pass",
            "execution_cost_status": "pass",
            "capacity_available": True,
            "utility_inputs": {
                "expected_gross_edge_bps": 300.0,
                "protocol_fee_bps": 100.0, "creator_fee_bps": 0.0,
                "entry_impact_bps": 20.0, "exit_impact_bps": 30.0,
                "entry_slippage_bps": 10.0, "exit_slippage_bps": 10.0,
                "delay_adverse_bps": 15.0, "uncertainty_sd_bps": 10.0,
                "network_fee_entry_lamports": 5000,
                "network_fee_exit_lamports": 5000, "stake_lamports": 1_000_000,
            },
        }

    def test_missing_context_abstains(self):
        result = evaluate_snapshot_entry({"features": {}}, "organic_expansion")
        self.assertEqual(result["action"], "abstain")

    def test_legacy_expert_utility_is_not_promoted(self):
        result = evaluate_snapshot_entry({"lower_confidence_utility": 99.0}, "organic_expansion")
        self.assertEqual(result["action"], "abstain")

    def test_explicit_costed_utility_flows_through_contract(self):
        result = evaluate_snapshot_entry({"strategy_context": self.context()}, "organic_expansion")
        self.assertEqual(result["action"], "enter")
        self.assertEqual(result["utility"]["status"], "pass")
        self.assertGreater(result["utility"]["net_utility_lcb_bps"], 0)

    def test_positive_gross_edge_but_negative_net_bound_does_not_enter(self):
        context = self.context()
        context["utility_inputs"]["expected_gross_edge_bps"] = 250.0
        result = evaluate_snapshot_entry({"strategy_context": context}, "organic_expansion")
        self.assertEqual(result["action"], "monitor")
        self.assertLess(result["utility"]["net_utility_lcb_bps"], 0)

    def test_missing_utility_component_abstains(self):
        context = self.context()
        del context["utility_inputs"]["exit_impact_bps"]
        result = evaluate_snapshot_entry({"strategy_context": context}, "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertEqual(result["utility"]["status"], "abstain")


if __name__ == "__main__":
    unittest.main()
