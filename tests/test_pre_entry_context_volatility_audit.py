import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "pre_entry_context_volatility_audit.py"
spec = importlib.util.spec_from_file_location("pre_entry_context_volatility_audit", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class PreEntryContextVolatilityAuditTests(unittest.TestCase):

    def test_average_ranks_handles_ties(self):
        self.assertEqual(mod.average_ranks([1, 1, 3]), [1.5, 1.5, 3.0])

    def test_spearman_detects_monotonic_relation(self):
        self.assertAlmostEqual(mod.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(mod.spearman([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)

    def test_feature_row_uses_only_four_pre_entry_snapshots(self):
        snapshots = {}
        impacts = [0.0, 0.01, 0.0, 0.02]
        for ms, impact in zip(mod.SNAPSHOTS, impacts):
            snapshots[ms] = {"features": {"price_impact": impact, "net_buy_depth": 0.1}}
        row = mod.feature_row(snapshots)
        self.assertIsNotNone(row)
        self.assertIn("early_volatility_500ms_sd", row)
        self.assertIn("early_max_abs_interval_move", row)
        self.assertAlmostEqual(row["early_range"], 0.02)

    def test_missing_snapshot_returns_no_volatility_feature(self):
        snapshots = {
            500: {"features": {"price_impact": 0.0}},
            1000: {"features": {"price_impact": 0.01}},
            1500: {"features": {"price_impact": 0.02}},
        }
        self.assertIsNone(mod.feature_row(snapshots))

    def test_bh_adjustment_preserves_ordered_monotonicity(self):
        adjusted = mod.bh_adjust([0.01, 0.04, 0.03])
        self.assertEqual(len(adjusted), 3)
        self.assertGreaterEqual(adjusted[0], 0.01)
        self.assertLessEqual(adjusted[0], adjusted[1])


if __name__ == "__main__":
    unittest.main()
