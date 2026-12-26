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

    def test_linear_quantile_interpolates(self):
        self.assertAlmostEqual(mod.linear_quantile([0.0, 10.0], 0.75), 7.5)

    def test_prior_only_threshold_separates_flagged_and_unflagged_outcomes(self):
        rows = [
            {"session":"s5","status":"resolved","exit_net_pct":-10.0,
             "features":{"net_buy_depth":0.8}},
            {"session":"s5","status":"resolved","exit_net_pct":5.0,
             "features":{"net_buy_depth":0.2}},
            {"session":"s5","status":"unresolved","exit_net_pct":None,
             "features":{"net_buy_depth":0.9}},
        ]
        result = mod.prior_only_threshold_sensitivity(rows, [0.0, 0.5, 1.0])
        self.assertEqual(result[0]["session5_flagged_entries"], 2)
        self.assertEqual(result[0]["session5_unflagged_entries"], 1)
        self.assertEqual(result[0]["flagged_entered_unresolved"], 1)
        self.assertEqual(result[0]["flagged_outcomes"]["resolved"], 1)
        self.assertEqual(result[0]["unflagged_outcomes"]["wins"], 1)

    def test_expanding_threshold_excludes_current_launch_and_uses_prior_session(self):
        def snapshots(mint, order, net_buy_depth):
            result = {}
            for ms in mod.SNAPSHOTS:
                result[ms] = {
                    "mint": mint,
                    "snapshot_ms": ms,
                    "launch_order": order,
                    "features": {"price_impact": 0.0, "net_buy_depth": net_buy_depth},
                }
            return result
        s4 = {
            "a": snapshots("a", 0, 0.1),
            "b": snapshots("b", 1, 0.2),
            "c": snapshots("c", 2, 0.3),
        }
        s5 = {"d": snapshots("d", 0, 0.15)}
        rows = [
            {"session":"s4","mint":"c","status":"resolved","reason":"hard_loss_cap",
             "exit_net_pct":-10.0,"features":{"net_buy_depth":0.3},"launch_order":2},
            {"session":"s5","mint":"d","status":"resolved","reason":"hard_loss_cap",
             "exit_net_pct":2.0,"features":{"net_buy_depth":0.15},"launch_order":0},
        ]
        result = mod.expanding_prior_threshold_sensitivity(
            rows, s4, s5, quantile=0.5, minimum_prior_launches=1)
        self.assertEqual(result["s4"]["flagged_high_net_buy_depth"]["resolved"], 1)
        self.assertEqual(result["s5"]["passed_low_net_buy_depth"]["resolved"], 1)
        self.assertTrue(result["rule"]["current_launch_excluded_from_its_own_threshold"])

    def test_bh_adjustment_preserves_ordered_monotonicity(self):
        adjusted = mod.bh_adjust([0.01, 0.04, 0.03])
        self.assertEqual(len(adjusted), 3)
        self.assertGreaterEqual(adjusted[0], 0.01)
        self.assertLessEqual(adjusted[0], adjusted[1])


if __name__ == "__main__":
    unittest.main()
