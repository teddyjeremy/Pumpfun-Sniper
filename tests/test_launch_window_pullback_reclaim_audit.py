import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from launch_window_pullback_reclaim_audit import first_pullback_reclaim


class PullbackReclaimTests(unittest.TestCase):
    def test_entry_occurs_only_after_pullback_trough_reclaim(self):
        prices = [1.0, 1.2, 1.08, 1.02, 1.08, 1.10]
        self.assertEqual(first_pullback_reclaim(prices, 1, 0.10, 0.05), 4)

    def test_no_reclaim_means_no_entry(self):
        prices = [1.0, 1.2, 1.08, 1.02, 1.04, 1.03]
        self.assertIsNone(first_pullback_reclaim(prices, 1, 0.10, 0.05))


if __name__ == "__main__":
    unittest.main()
