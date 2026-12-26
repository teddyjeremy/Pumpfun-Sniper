import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "test-prior-wallet-sell-behaviour.py"
spec = importlib.util.spec_from_file_location("prior_wallet_sell_behaviour", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class PriorWalletSellBehaviourTests(unittest.TestCase):
    def test_average_ranks_handles_ties(self):
        self.assertEqual(mod.average_ranks([10, 10, 20, 30]), [1.5, 1.5, 3.0, 4.0])

    def test_spearman_detects_monotonic_inverse(self):
        self.assertAlmostEqual(mod.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)

    def test_partial_spearman_controls_common_flow_factor(self):
        x = [1, 2, 3, 4, 5, 6]
        z = [1, 3, 2, 5, 4, 6]
        y = [6, 5, 4, 3, 2, 1]
        result = mod.partial_spearman(x, y, z)
        self.assertIsNotNone(result)
        self.assertLess(result, -0.9)

    def test_insufficient_observations_return_none(self):
        self.assertIsNone(mod.spearman([1, 2], [2, 1]))

if __name__ == "__main__":
    unittest.main()
