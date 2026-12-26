import unittest

from analysis.creator_concentration_risk_audit import (
    attach_sessionrisk,
    collect_trade,
    group_stats,
)


class CreatorConcentrationRiskAuditTests(unittest.TestCase):
    def setUp(self):
        self.mint = "Mint111"
        self.creator = "Creator111"
        self.chain_id = self.mint + ":0"
        self.events = [
            {"slot": 1, "input_line": 1, "user": self.creator, "is_buy": True,
             "sol_amount": 12_000_000_000, "creator": self.creator,
             "pre_state": [30_000_000_000, 300_000_000_000],
             "post_state": [42_000_000_000, 250_000_000_000]},
            {"slot": 2, "input_line": 2, "user": "Buyer111", "is_buy": True,
             "sol_amount": 1_000_000_000, "creator": "WrongTradeEventCreator",
             "pre_state": [42_000_000_000, 250_000_000_000],
             "post_state": [43_000_000_000, 245_000_000_000]},
            {"slot": 3, "input_line": 3, "user": "Buyer333", "is_buy": True,
             "sol_amount": 500_000_000, "creator": "WrongTradeEventCreator",
             "pre_state": [43_000_000_000, 245_000_000_000],
             "post_state": [43_500_000_000, 240_000_000_000]},
            {"slot": 4, "input_line": 4, "user": self.creator, "is_buy": False,
             "sol_amount": 10_000_000_000, "creator": "WrongTradeEventCreator",
             "pre_state": [43_500_000_000, 240_000_000_000],
             "post_state": [33_500_000_000, 300_000_000_000]},
            {"slot": 5, "input_line": 5, "user": "Buyer222", "is_buy": True,
             "sol_amount": 500_000_000, "creator": "WrongTradeEventCreator",
             "pre_state": [33_500_000_000, 300_000_000_000],
             "post_state": [34_000_000_000, 295_000_000_000]},
        ]
        self.chain = {
            "component_id": self.chain_id,
            "mint": self.mint,
            "status": "linear",
            "events": self.events,
        }
        self.trade = {
            "mint": self.mint,
            "chain_id": self.chain_id,
            "entry_slot": 2,
            "entry_source_line": 2,
            "status": "resolved",
            "exit_net_pct": -20.0,
            "trigger": {"trigger_index": 2},
            "eligible_successors_skipped": 0,
            "missing_fee_states_skipped": 0,
        }

    def test_uses_declared_creator_even_when_trade_event_creator_mismatches(self):
        row = collect_trade(
            self.trade,
            {self.chain_id: self.chain},
            {self.mint: [self.chain]},
            {self.mint: {self.creator}},
            {self.mint: {"WrongTradeEventCreator"}},
        )
        self.assertTrue(row["creator_identity_verified"])
        self.assertFalse(row["entry_trade_event_creator_matches_declared"])
        self.assertEqual(row["creator_prior_buy_sol"], 12.0)
        self.assertAlmostEqual(
            row["creator_net_buy_to_quote_reserve_pct"], 12 / 43 * 100, places=5
        )
        self.assertEqual(row["future_creator_sell_total_sol"], 10.0)
        self.assertEqual(row["default_creator_sell_before_or_at_fill_count"], 1)

    def test_other_component_same_slot_events_are_not_assigned_order(self):
        other = {
            "component_id": self.mint + ":1",
            "mint": self.mint,
            "status": "linear",
            "events": [{
                "slot": 2,
                "user": self.creator,
                "is_buy": True,
                "sol_amount": 99_000_000_000,
            }],
        }
        row = collect_trade(
            self.trade,
            {self.chain_id: self.chain},
            {self.mint: [self.chain, other]},
            {self.mint: {self.creator}},
            {self.mint: set()},
        )
        self.assertEqual(row["creator_prior_buy_sol"], 12.0)
        self.assertEqual(row["future_creator_sell_total_sol"], 10.0)

    def test_sessionrisk_fill_position_is_calculated_separately(self):
        row = collect_trade(
            self.trade,
            {self.chain_id: self.chain},
            {self.mint: [self.chain]},
            {self.mint: {self.creator}},
            {self.mint: set()},
        )
        sessionrisk_trade = dict(self.trade)
        sessionrisk_trade["trigger"] = {"trigger_index": 1}
        attached = attach_sessionrisk(
            [row], [sessionrisk_trade], {self.chain_id: self.chain}
        )[0]
        self.assertEqual(row["default_creator_sell_before_or_at_fill_count"], 1)
        self.assertEqual(attached["sessionrisk_creator_sell_before_or_at_fill_count"], 0)

    def test_threshold_group_stats_only_use_declared_creator_rows(self):
        rows = [
            {
                "creator_identity_verified": True,
                "creator_net_buy_to_quote_reserve_pct": 25,
                "status": "resolved",
                "default_exit_net_pct": -10,
                "future_creator_sell_total_ge_5_sol": True,
                "future_creator_sell_single_ge_5_sol": True,
                "default_creator_sell_before_or_at_fill_count": 1,
            },
            {
                "creator_identity_verified": True,
                "creator_net_buy_to_quote_reserve_pct": 5,
                "status": "resolved",
                "default_exit_net_pct": 2,
                "future_creator_sell_total_ge_5_sol": False,
                "future_creator_sell_single_ge_5_sol": False,
                "default_creator_sell_before_or_at_fill_count": 0,
            },
            {
                "creator_identity_verified": False,
                "creator_net_buy_to_quote_reserve_pct": 99,
                "status": "resolved",
                "default_exit_net_pct": -90,
            },
        ]
        result = group_stats(rows, 20, "default")
        self.assertEqual(result["high"]["entries"], 1)
        self.assertEqual(result["low"]["entries"], 1)
        self.assertEqual(result["high"]["future_creator_sell_single_ge_5_sol"], 1)


if __name__ == "__main__":
    unittest.main()
