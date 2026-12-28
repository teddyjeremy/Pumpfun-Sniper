import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "run13_dynamic_exit_attribution.py"
spec = importlib.util.spec_from_file_location("run13_dynamic_exit_attribution", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class Run13DynamicExitAttributionTests(unittest.TestCase):

    def test_reason_level_trigger_to_fill_attribution(self):
        trades = [
            {
                "status": "resolved",
                "reason": "hard_loss_cap",
                "exit_net_pct": -12.0,
                "trigger_to_fill_gap_pct_points": 2.0,
                "trigger": {
                    "previous_observed_net_pct": -5.0,
                    "trigger_net_pct": -14.0,
                    "gap_from_previous_observed_net_pct_points": -9.0,
                },
            },
            {
                "status": "resolved",
                "reason": "hard_loss_cap",
                "exit_net_pct": -13.0,
                "trigger_to_fill_gap_pct_points": -3.0,
                "trigger": {
                    "previous_observed_net_pct": -4.0,
                    "trigger_net_pct": -10.0,
                    "gap_from_previous_observed_net_pct_points": -6.0,
                },
            },
            {"status": "unresolved", "reason": "no_exit_trigger_observed"},
        ]
        result = mod.v6_trigger_fill_attribution(trades)
        self.assertEqual(result["entries"], 3)
        self.assertEqual(result["resolved"], 2)
        self.assertEqual(result["unresolved"], 1)
        self.assertEqual(result["unresolved_reasons"], {"no_exit_trigger_observed": 1})
        reason = result["by_exit_reason"]["hard_loss_cap"]
        self.assertEqual(reason["count"], 2)
        self.assertAlmostEqual(reason["mean_previous_observed_net_pct"], -4.5)
        self.assertAlmostEqual(reason["mean_trigger_net_pct"], -12.0)
        self.assertAlmostEqual(reason["mean_previous_mark_to_trigger_change_pct_points"], -7.5)
        self.assertAlmostEqual(reason["mean_trigger_to_fill_change_pct_points"], -0.5)
        self.assertAlmostEqual(reason["mean_exit_net_pct"], -12.5)
        self.assertAlmostEqual(reason["median_exit_net_pct"], -12.5)


if __name__ == "__main__":
    unittest.main()
