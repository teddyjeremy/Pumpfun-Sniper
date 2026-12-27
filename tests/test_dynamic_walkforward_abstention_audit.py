import unittest
from analysis.dynamic_walkforward_abstention_audit import audit, classify


class DynamicWalkforwardAbstentionAuditTests(unittest.TestCase):
    def test_unknown_gate_and_negative_utility_are_separated(self):
        payload = {
            "protocol": "test",
            "expert_ledger": {},
            "predictions": [
                {"session_id": "s1", "regime": "unknown", "decision": "abstain",
                 "probabilities": {"a": 0.4, "b": 0.35, "c": 0.25}, "entropy": 1.08,
                 "max_feature_coverage": 1.0, "lower_confidence_utility": -0.1},
                {"session_id": "s1", "regime": "organic", "decision": "abstain",
                 "probabilities": {"organic": 1.0}, "entropy": 0.0,
                 "max_feature_coverage": 1.0, "lower_confidence_utility": -0.01},
                {"session_id": "s2", "regime": "organic", "decision": "paper_candidate",
                 "probabilities": {"organic": 1.0}, "entropy": 0.0,
                 "max_feature_coverage": 1.0, "lower_confidence_utility": 0.01},
            ],
        }
        result = audit(payload)
        self.assertEqual(result["prediction_count"], 3)
        self.assertEqual(result["abstention_count"], 2)
        self.assertEqual(result["abstention_reasons"]["unknown_low_confidence"], 1)
        self.assertEqual(result["abstention_reasons"]["known_regime_nonpositive_utility"], 1)
        self.assertEqual(result["paper_candidate_count"], 1)

    def test_high_entropy_and_missing_utility_are_explicit(self):
        self.assertEqual(classify({
            "decision": "abstain", "regime": "unknown",
            "probabilities": {"a": 0.46, "b": 0.108, "c": 0.108,
                              "d": 0.108, "e": 0.108, "f": 0.108},
            "entropy": 1.55, "max_feature_coverage": 1.0,
        }), "unknown_high_entropy")
        self.assertEqual(classify({
            "decision": "abstain", "regime": "organic",
            "lower_confidence_utility": None,
        }), "missing_utility")

    def test_coverage_summary_and_ledger_are_preserved(self):
        payload = {
            "expert_ledger": {"organic": {"tp": 1, "sl": 2, "unresolved": 3}},
            "predictions": [
                {"session_id": "s", "regime": "organic", "decision": "abstain",
                 "lower_confidence_utility": -0.1, "max_feature_coverage": 1.0},
            ],
        }
        result = audit(payload)
        self.assertEqual(result["feature_coverage"]["median"], 1.0)
        self.assertEqual(result["source_expert_ledger"]["organic"]["unresolved"], 3)


if __name__ == "__main__":
    unittest.main()
