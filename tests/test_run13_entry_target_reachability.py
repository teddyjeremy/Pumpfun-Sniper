import unittest
from unittest.mock import patch

from analysis.run13_entry_target_reachability import (
    STAKE_LAMPORTS, target_path,
)


class Run13EntryTargetReachabilityTests(unittest.TestCase):
    def setUp(self):
        self.entry = {"elapsed_ms": 2000, "slot": 10, "post": (100, 100),
                      "fee_basis_points": 0, "creator_fee_basis_points": 0,
                      "transaction_fee_lamports": 0}

    @patch("analysis.run13_entry_target_reachability.fee_bps", return_value=0)
    @patch("analysis.run13_entry_target_reachability.tx_fee", return_value=0)
    @patch("analysis.run13_entry_target_reachability.buy_quote", return_value=100)
    @patch("analysis.run13_entry_target_reachability.sell_quote")
    def test_confirms_1_7x_touch_before_deadline(self, sell_quote, *_):
        sell_quote.side_effect = lambda tokens, row: int(
            STAKE_LAMPORTS * (1.8 if row["elapsed_ms"] == 20_000 else
                              0.9 if row["elapsed_ms"] == 40_000 else 1.2)
        )
        chain = [
            {"elapsed_ms": 20_000, "slot": 11, "post": (100, 100)},
            {"elapsed_ms": 40_000, "slot": 12, "post": (100, 100)},
            {"elapsed_ms": 63_000, "slot": 13, "post": (100, 100)},
        ]
        result = target_path(chain, self.entry, 60_000)
        self.assertEqual(result["status"], "reached_1_7x")
        self.assertGreaterEqual(result["max_net_multiple"], 1.7)
        self.assertTrue(result["deadline_mark"])
        self.assertEqual(result["target_order"], "target_before_stop")

    @patch("analysis.run13_entry_target_reachability.fee_bps", return_value=0)
    @patch("analysis.run13_entry_target_reachability.tx_fee", return_value=0)
    @patch("analysis.run13_entry_target_reachability.buy_quote", return_value=100)
    @patch("analysis.run13_entry_target_reachability.sell_quote")
    def test_stop_before_target_is_not_a_valid_1_7x_entry(self, sell_quote, *_):
        sell_quote.side_effect = lambda tokens, row: int(
            STAKE_LAMPORTS * (0.9 if row["elapsed_ms"] == 20_000 else
                              1.8 if row["elapsed_ms"] == 40_000 else 1.2)
        )
        chain = [
            {"elapsed_ms": 20_000, "slot": 11, "post": (100, 100)},
            {"elapsed_ms": 40_000, "slot": 12, "post": (100, 100)},
            {"elapsed_ms": 63_000, "slot": 13, "post": (100, 100)},
        ]
        result = target_path(chain, self.entry, 60_000)
        self.assertEqual(result["status"], "reached_1_7x")
        self.assertEqual(result["target_order"], "stop_before_target")
        self.assertEqual(result["first_stop_ms"], 20_000)
        self.assertEqual(result["first_target_ms"], 40_000)

    @patch("analysis.run13_entry_target_reachability.fee_bps", return_value=0)
    @patch("analysis.run13_entry_target_reachability.tx_fee", return_value=0)
    @patch("analysis.run13_entry_target_reachability.buy_quote", return_value=100)
    @patch("analysis.run13_entry_target_reachability.sell_quote", return_value=None)
    def test_missing_valid_deadline_quote_is_unknown(self, *_):
        chain = [{"elapsed_ms": 62_000, "slot": 12, "post": (100, 100)}]
        result = target_path(chain, self.entry, 60_000)
        self.assertEqual(result["status"], "unknown_incomplete_chain")
        self.assertFalse(result["deadline_mark"])

    @patch("analysis.run13_entry_target_reachability.fee_bps", return_value=0)
    @patch("analysis.run13_entry_target_reachability.tx_fee", return_value=0)
    @patch("analysis.run13_entry_target_reachability.buy_quote", return_value=100)
    @patch("analysis.run13_entry_target_reachability.sell_quote", return_value=int(STAKE_LAMPORTS * 1.8))
    def test_target_touch_exactly_at_deadline_counts(self, *_):
        chain = [{"elapsed_ms": 62_000, "slot": 12, "post": (100, 100)}]
        result = target_path(chain, self.entry, 60_000)
        self.assertEqual(result["status"], "reached_1_7x")
        self.assertEqual(result["max_mark_ms"], 62_000)
        self.assertEqual(result["target_order"], "target_without_prior_stop")

    @patch("analysis.run13_entry_target_reachability.fee_bps", return_value=0)
    @patch("analysis.run13_entry_target_reachability.tx_fee", return_value=0)
    @patch("analysis.run13_entry_target_reachability.buy_quote", return_value=100)
    @patch("analysis.run13_entry_target_reachability.sell_quote")
    def test_non_touch_requires_valid_deadline_mark(self, sell_quote, *_):
        sell_quote.side_effect = lambda tokens, row: int(STAKE_LAMPORTS * 1.2)
        chain = [{"elapsed_ms": 62_000, "slot": 12, "post": (100, 100)}]
        result = target_path(chain, self.entry, 60_000)
        self.assertEqual(result["status"], "not_reached_with_full_deadline_mark")
        self.assertTrue(result["deadline_mark"])
        self.assertAlmostEqual(result["max_net_multiple"], 1.2, places=6)
        self.assertAlmostEqual(result["deadline_mark_net_multiple"], 1.2, places=6)


if __name__ == "__main__":
    unittest.main()
