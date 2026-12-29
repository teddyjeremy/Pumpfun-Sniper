import unittest

from analysis.dynamic_strategy_utility import estimate_entry_net_utility


class DynamicStrategyUtilityTests(unittest.TestCase):
    def inputs(self):
        return {
            "expected_gross_edge_bps": 250.0,
            "protocol_fee_bps": 100.0,
            "creator_fee_bps": 0.0,
            "entry_impact_bps": 20.0,
            "exit_impact_bps": 30.0,
            "entry_slippage_bps": 10.0,
            "exit_slippage_bps": 10.0,
            "delay_adverse_bps": 15.0,
            "uncertainty_sd_bps": 20.0,
            "network_fee_entry_lamports": 5000,
            "network_fee_exit_lamports": 5000,
            "stake_lamports": 1_000_000,
        }

    def test_costs_and_uncertainty_reduce_gross_edge(self):
        result = estimate_entry_net_utility(self.inputs())
        self.assertEqual(result["status"], "pass")
        self.assertAlmostEqual(result["total_cost_bps"], 285.0)
        self.assertAlmostEqual(result["net_mean_bps"], -35.0)
        self.assertAlmostEqual(result["uncertainty_penalty_bps"], 32.9)
        self.assertAlmostEqual(result["net_utility_lcb_bps"], -67.9)

    def test_missing_fields_abstain_instead_of_defaulting(self):
        values = self.inputs()
        del values["exit_impact_bps"]
        result = estimate_entry_net_utility(values)
        self.assertEqual(result["status"], "abstain")
        self.assertIn("exit_impact_bps", result["missing_fields"])

    def test_invalid_negative_costs_and_zero_stake_abstain(self):
        values = self.inputs()
        values["exit_slippage_bps"] = -1
        self.assertEqual(estimate_entry_net_utility(values)["status"], "abstain")
        values = self.inputs()
        values["stake_lamports"] = 0
        self.assertEqual(estimate_entry_net_utility(values)["status"], "abstain")

    def test_non_finite_values_abstain(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            values = self.inputs()
            values["expected_gross_edge_bps"] = bad
            self.assertEqual(estimate_entry_net_utility(values)["status"], "abstain")

    def test_positive_gross_edge_can_have_negative_conservative_net_edge(self):
        values = self.inputs()
        values["expected_gross_edge_bps"] = 300
        result = estimate_entry_net_utility(values)
        self.assertGreater(result["expected_gross_edge_bps"], 0)
        self.assertLess(result["net_utility_lcb_bps"], 0)

    def test_lamport_fields_require_exact_u64_integers(self):
        invalid_cases = (
            ("network_fee_entry_lamports", 1.5),
            ("network_fee_entry_lamports", True),
            ("network_fee_exit_lamports", "5000"),
            ("network_fee_exit_lamports", -1),
            ("stake_lamports", 1.5),
            ("stake_lamports", False),
            ("stake_lamports", 0),
            ("stake_lamports", 1 << 64),
        )
        for field, value in invalid_cases:
            with self.subTest(field=field, value=value):
                inputs = self.inputs()
                inputs[field] = value
                result = estimate_entry_net_utility(inputs)
                self.assertEqual(result["status"], "abstain")
                self.assertIn(field, result["invalid_fields"])

    def test_zero_integer_network_fees_are_valid(self):
        inputs = self.inputs()
        inputs["network_fee_entry_lamports"] = 0
        inputs["network_fee_exit_lamports"] = 0
        self.assertEqual(estimate_entry_net_utility(inputs)["status"], "pass")

    def test_extremely_large_numeric_input_abstains_without_overflow(self):
        inputs = self.inputs()
        inputs["expected_gross_edge_bps"] = 10 ** 10000
        self.assertEqual(estimate_entry_net_utility(inputs)["status"], "abstain")


if __name__ == "__main__":
    unittest.main()
