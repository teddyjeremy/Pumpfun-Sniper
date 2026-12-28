import unittest

from analysis.dynamic_strategy_continuation_value import EmpiricalNeighborModel


class ContinuationValueTests(unittest.TestCase):
    def test_prior_only_neighbor_distribution_requires_distinct_mints(self):
        rows = [
            {"mint": f"mint-{i}", "features": {"x": float(i)},
             "target_increment_bps": 100.0 + i}
            for i in range(30)
        ]
        model = EmpiricalNeighborModel(("x",), k=30, min_neighbors=30).fit(rows)
        prediction = model.predict({"x": 10.0})
        self.assertEqual(prediction["status"], "supported")
        self.assertEqual(prediction["neighbors"], 30)
        self.assertEqual(prediction["independent_training_mints"], 30)
        self.assertGreater(prediction["continuation_lower_quartile_bps"], 0)

    def test_repeated_states_from_one_mint_do_not_fake_sample_size(self):
        rows = [
            {"mint": "one-long-chain", "features": {"x": float(i)},
             "target_increment_bps": 500.0}
            for i in range(50)
        ]
        rows.extend(
            {"mint": f"other-{i}", "features": {"x": float(i)},
             "target_increment_bps": 10.0}
            for i in range(28)
        )
        model = EmpiricalNeighborModel(("x",), k=40, min_neighbors=30).fit(rows)
        prediction = model.predict({"x": 1.0})
        self.assertEqual(prediction["status"], "insufficient_support")
        self.assertEqual(prediction["neighbors"], 29)

    def test_paired_dataset_market_feature_schema_is_accepted(self):
        rows = [
            {"mint": f"mint-{i}", "market_features": {"x": float(i)},
             "wallet_features": {}, "target_increment_bps": 20.0}
            for i in range(30)
        ]
        model = EmpiricalNeighborModel(("x",), k=30, min_neighbors=30).fit(rows)
        prediction = model.predict({"x": 1.0})
        self.assertEqual(prediction["status"], "supported")
        self.assertEqual(prediction["neighbors"], 30)

    def test_missing_causal_feature_fails_closed(self):
        rows = [
            {"mint": f"mint-{i}", "features": {"x": float(i)},
             "target_increment_bps": 20.0}
            for i in range(40)
        ]
        model = EmpiricalNeighborModel(("x",), k=40, min_neighbors=30).fit(rows)
        prediction = model.predict({"x": None})
        self.assertEqual(prediction["status"], "insufficient_support")

    def test_non_finite_training_values_are_excluded(self):
        rows = [
            {"mint": f"mint-{i}", "features": {"x": float(i)},
             "target_increment_bps": 20.0}
            for i in range(29)
        ]
        rows.append({"mint": "bad", "features": {"x": float("nan")},
                     "target_increment_bps": 20.0})
        model = EmpiricalNeighborModel(("x",), k=40, min_neighbors=30).fit(rows)
        prediction = model.predict({"x": 1.0})
        self.assertEqual(prediction["status"], "insufficient_support")


if __name__ == "__main__":
    unittest.main()
