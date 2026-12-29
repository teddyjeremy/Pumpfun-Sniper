import unittest

from analysis.dynamic_strategy_forecast import (
    SCHEMA_VERSION, fit_prior_strata, forecast_one, validate_example,
    walk_forward_evaluate,
)


def example(i, session=0, value=None, status="resolved", available=1, stratum="flow_up"):
    return {
        "schema_version": SCHEMA_VERSION,
        "session_id": "S" + str(session),
        "session_index": session,
        "mint": "mint-" + str(i),
        "decision_id": "decision-" + str(i),
        "as_of_ms": 2500,
        "chain_component_id": "component-" + str(i),
        "chain_position": 3,
        "feature_schema_version": 2,
        "stratum": stratum,
        "label_status": status,
        "label_available_session_index": available,
        "gross_edge_bps": value if status == "resolved" else None,
    }


class DynamicStrategyForecastTests(unittest.TestCase):
    def test_prior_only_excludes_current_and_future_labels(self):
        rows = [example(i, 0, float(i), available=1) for i in range(30)]
        rows += [example(100+i, 1, 9999.0, available=2) for i in range(30)]
        fitted = fit_prior_strata(rows, 1, min_samples=20)
        self.assertEqual(fitted["strata"]["flow_up"]["sample_count"], 30)
        self.assertAlmostEqual(fitted["strata"]["flow_up"]["mean_gross_edge_bps"], 14.5)

    def test_unresolved_never_becomes_zero_or_training_sample(self):
        rows = [example(i, 0, float(i), available=1) for i in range(20)]
        rows += [example(100+i, 0, None, status="unresolved", available=0)
                 for i in range(50)]
        fitted = fit_prior_strata(rows, 1, min_samples=20)
        self.assertEqual(fitted["strata"]["flow_up"]["sample_count"], 20)
        self.assertEqual(fitted["coverage"]["prior_unresolved_labels"], 50)

    def test_sparse_stratum_abstains_without_global_fallback(self):
        rows = [example(i, 0, float(i), available=1, stratum="other")
                for i in range(29)]
        fitted = fit_prior_strata(rows, 1, min_samples=30)
        self.assertEqual(fitted["status"], "abstain")
        row = example(100, 1, None, status="unresolved", available=1)
        self.assertEqual(forecast_one(row, fitted)["reason"], "prior_stratum_insufficient")

    def test_resolved_prediction_row_cannot_enter_prediction_path(self):
        rows = [example(i, 0, float(i), available=1) for i in range(30)]
        fitted = fit_prior_strata(rows, 1)
        self.assertEqual(
            forecast_one(example(99, 1, 4.0, available=2), fitted)["reason"],
            "prediction_row_contains_outcome_label")

    def test_rejects_label_available_before_or_at_decision_session(self):
        row = example(1, 1, 5.0, available=1)
        self.assertIn("label_not_available_after_decision_session",
                      validate_example(row))

    def test_walkforward_keeps_unresolved_separate(self):
        rows = [example(i, 0, float(i), available=1) for i in range(30)]
        rows += [example(100+i, 1, float(i), available=2) for i in range(5)]
        rows += [example(200+i, 1, None, status="unresolved", available=1)
                 for i in range(3)]
        result = walk_forward_evaluate(rows, min_samples=20)
        later = result["sessions"][1]
        self.assertEqual(later["resolved_evaluated"], 5)
        self.assertEqual(later["unresolved_kept_separate"], 3)
        self.assertIsNotNone(later["mae_bps"])


if __name__ == "__main__":
    unittest.main()
