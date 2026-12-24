import unittest
from analysis.dynamic_regime_experts import (
    score_regimes, infer_regimes, RegimeOutcomeLedger, policy_decision
)

class DynamicExpertTests(unittest.TestCase):
    def test_missing_features_are_neutral_and_coverage_is_reported(self):
        logits, coverage = score_regimes({"sell_depth": 1.0})
        self.assertEqual(logits["organic_expansion"], -0.7)
        self.assertGreater(coverage["distribution"], 0.0)
        self.assertLess(coverage["distribution"], 1.0)

    def test_low_feature_coverage_forces_unknown(self):
        result = infer_regimes({"sell_depth": 0.1}, min_coverage=0.8)
        self.assertEqual(result["state"], "unknown")

    def test_unresolved_does_not_change_tp_or_sl_probability(self):
        ledger = RegimeOutcomeLedger(min_resolved=2)
        before = ledger.estimate("organic_expansion", .12, .08)
        ledger.record("organic_expansion", "unresolved")
        after = ledger.estimate("organic_expansion", .12, .08)
        self.assertEqual(before["p_tp"], after["p_tp"])
        self.assertEqual(after["unresolved"], 1)
        self.assertFalse(after["calibrated"])

    def test_unresolved_path_penalty_reduces_expected_utility(self):
        ledger = RegimeOutcomeLedger(min_resolved=1)
        for _ in range(20): ledger.record("organic_expansion", "tp")
        clean = ledger.estimate("organic_expansion", .08, .05)
        for _ in range(40): ledger.record("organic_expansion", "unresolved")
        gappy = ledger.estimate("organic_expansion", .08, .05)
        self.assertGreater(gappy["p_unresolved_path"], 0.5)
        self.assertLess(gappy["mean"], clean["mean"])
        self.assertEqual(gappy["p_tp"], clean["p_tp"])

    def test_time_exit_is_not_relabelled_as_tp_or_sl(self):
        ledger = RegimeOutcomeLedger(min_resolved=1)
        ledger.record("second_wave", "time")
        x = ledger.estimate("second_wave", .12, .08)
        self.assertEqual(x["resolved"], 0)
        self.assertEqual(x["time_exits"], 1)

    def test_expert_needs_minimum_resolved_sample_before_positive_edge(self):
        ledger = RegimeOutcomeLedger(min_resolved=3)
        for _ in range(2): ledger.record("organic_expansion", "tp")
        est = ledger.estimate("organic_expansion", .12, .08)
        self.assertFalse(est["calibrated"])
        self.assertLessEqual(est["mean"], 0.0)

    def test_unknown_regime_abstains(self):
        ledger = RegimeOutcomeLedger(min_resolved=1)
        result = policy_decision({"state":"unknown","probabilities":{"x":1.0}},
                                 ledger, .12, .08)
        self.assertEqual(result["decision"], "abstain")

if __name__ == "__main__":
    unittest.main()
