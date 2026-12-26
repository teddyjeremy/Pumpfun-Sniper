import importlib.util
import pathlib
import unittest

MODULE_PATH = pathlib.Path(__file__).parents[1] / "analysis" / "dynamic-exit-replay.py"
SPEC = importlib.util.spec_from_file_location("dynamic_exit_replay", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class AdaptiveTrailingStopTests(unittest.TestCase):
    def test_stop_activates_after_two_percent_peak(self):
        boundary, state = MODULE.adaptive_trailing_boundary(
            1.9, 0.2, 20, 20, 1000, 0, 8, -8)
        self.assertEqual(boundary, -8)
        self.assertFalse(state["active"])

    def test_stop_tightens_with_peak_and_never_widens(self):
        first, state1 = MODULE.adaptive_trailing_boundary(
            10, 0.2, 20, 20, 1000, 0, 8, -8)
        tighter, state2 = MODULE.adaptive_trailing_boundary(
            12, 0.2, 20, 20, 1000, 0, 8, first)
        self.assertTrue(state1["active"])
        self.assertTrue(state2["active"])
        self.assertGreaterEqual(tighter, first)

    def test_negative_flow_and_depth_deterioration_tighten_boundary(self):
        healthy, _ = MODULE.adaptive_trailing_boundary(
            10, 0.2, 20, 20, 1000, 0, 8, -8)
        deteriorating, diagnostics = MODULE.adaptive_trailing_boundary(
            10, 0.2, 50, 20, -100, 3, 8, -8)
        self.assertGreater(deteriorating, healthy)
        self.assertGreaterEqual(diagnostics["depth_deterioration"], 2)

    def test_v2_delays_activation_until_four_percent_peak(self):
        _, inactive = MODULE.adaptive_trailing_boundary(
            3.9, 0.2, 20, 20, 1000, 0, 8, -8,
            activation_pct=4.0, base_giveback_fraction=0.35)
        _, active = MODULE.adaptive_trailing_boundary(
            4.0, 0.2, 20, 20, 1000, 0, 8, -8,
            activation_pct=4.0, base_giveback_fraction=0.35)
        self.assertFalse(inactive["active"])
        self.assertTrue(active["active"])

    def test_hard_loss_floor_is_never_relaxed(self):
        boundary, _ = MODULE.adaptive_trailing_boundary(
            20, 5, 200, 20, -1000, 5, 8, -9)
        self.assertGreaterEqual(boundary, -8)


if __name__ == "__main__":
    unittest.main()
