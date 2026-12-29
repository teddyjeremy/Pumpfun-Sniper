import unittest

from analysis.cross_session_creator_sell_matched_state_audit import (
    external_sequence_label,
    fee_adjusted_successor_bps,
    first_creator_net_sell_crossing,
)


class MatchedCreatorSellAuditTests(unittest.TestCase):
    def test_crossing_requires_observed_nonpositive_predecessor(self):
        rows = [
            {"features": {"launch_creator_net_sell_sol": -0.2}},
            {"features": {"launch_creator_net_sell_sol": 0.0}},
            {"features": {"launch_creator_net_sell_sol": 0.03}},
        ]
        self.assertEqual(first_creator_net_sell_crossing(rows), 2)

    def test_initial_positive_value_is_not_assumed_to_be_a_crossing(self):
        rows = [
            {"features": {"launch_creator_net_sell_sol": 0.03}},
            {"features": {"launch_creator_net_sell_sol": 0.04}},
        ]
        self.assertIsNone(first_creator_net_sell_crossing(rows))

    def test_creator_net_sell_crossing_after_recovery(self):
        rows = [
            {"features": {"launch_creator_net_sell_sol": -0.1}},
            {"features": {"launch_creator_net_sell_sol": 0.02}},
            {"features": {"launch_creator_net_sell_sol": -0.01}},
            {"features": {"launch_creator_net_sell_sol": 0.01}},
        ]
        self.assertEqual(first_creator_net_sell_crossing(rows), 1)

    def test_external_sequence_labels(self):
        self.assertEqual(external_sequence_label(0.1, 0.2), "buy_then_buy")
        self.assertEqual(external_sequence_label(0.1, -0.2), "buy_then_sell")
        self.assertEqual(external_sequence_label(-0.1, 0.2), "sell_then_buy")
        self.assertEqual(external_sequence_label(-0.1, -0.2), "sell_then_sell")

    def test_fee_adjusted_successor_quote(self):
        decision = {
            "fee_adjusted_entry_token_quote": 100_000_000,
            "stake_lamports": 10_000_000,
        }
        successor = {
            "fee_bps": 100,
            "post_virtual_sol_reserves": 100_000_000_000,
            "post_virtual_token_reserves": 1_000_000_000_000,
        }
        self.assertIsNotNone(fee_adjusted_successor_bps(decision, successor))
        self.assertIsNone(fee_adjusted_successor_bps(decision, None))


if __name__ == "__main__":
    unittest.main()
