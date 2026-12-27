import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from adaptive_v5_creator_flow_window_audit import classify_window, component_identity_audit, summarize


class AdaptiveV5CreatorFlowWindowAuditTests(unittest.TestCase):
    def test_creator_external_ambiguous_and_unattributed_sells_are_separated(self):
        events = [{"input_line": i} for i in range(1, 6)]
        raw = {
            1: {"user": "buyer-a", "creator": "creator-a", "sol_amount": 100, "is_buy": True},
            2: {"user": "creator-a", "creator": "creator-a", "sol_amount": 40, "is_buy": False},
            3: {"user": "seller-unknown-creator", "creator": None, "sol_amount": 80, "is_buy": False},
            4: {"user": None, "creator": "creator-a", "sol_amount": 20, "is_buy": False},
            5: {"user": "seller-b", "creator": "creator-a", "sol_amount": 50, "is_buy": False},
        }
        result = classify_window(events, raw)
        self.assertEqual(result["creator_sell_count"], 1)
        self.assertEqual(result["ambiguous_creator_sell_count"], 1)
        self.assertEqual(result["unattributed_sell_count"], 1)
        self.assertEqual(result["confirmed_external_sell_count"], 1)
        self.assertEqual(result["legacy_external_sell_count"], 2)
        self.assertEqual(result["legacy_external_flow_net_lamports"], -30)
        self.assertEqual(result["confirmed_external_flow_net_lamports"], 50)
        self.assertTrue(result["legacy_flow_flag"])
        self.assertFalse(result["confirmed_external_flow_flag"])
        self.assertAlmostEqual(result["ambiguous_creator_sell_event_share_of_all_sell_events"], 0.25)
        self.assertEqual(
            [row["identity_classification"] for row in result["event_rows"]],
            ["confirmed_external", "creator", "ambiguous_creator", "unattributed", "confirmed_external"],
        )


    def test_component_identity_audit_detects_multiple_creator_ids_for_one_mint(self):
        chain = [{"input_line": 1}, {"input_line": 2}, {"input_line": 3}]
        raw = {
            1: {"creator": "creator-a", "user": "wallet-a", "is_buy": True, "mint": "mint-x"},
            2: {"creator": "creator-b", "user": "wallet-b", "is_buy": False, "mint": "mint-x"},
            3: {"creator": "creator-a", "user": "creator-a", "is_buy": False, "mint": "mint-x"},
        }
        result = component_identity_audit(chain, raw)
        self.assertEqual(result["creator_identity_variant_count"], 2)
        self.assertEqual(result["mint_variant_count"], 1)
        self.assertEqual(result["missing_raw_event_count"], 0)
        self.assertEqual(result["creator_sell_counts_by_identity"], {"creator-a": 1})

    def test_summary_counts_windows_that_lose_flow_flag_after_identity_filter(self):
        rows = [
            {"trigger_index": 10, "flow_attribution": {
                "missing_raw_event_count": 0, "legacy_flow_flag": True,
                "confirmed_external_flow_flag": False,
                "ambiguous_creator_buy_count": 0, "ambiguous_creator_sell_count": 1,
                "creator_sell_count": 1, "creator_identity_variant_count": 1,
                "confirmed_external_sell_count": 1,
                "ambiguous_creator_sell_event_share_of_all_sell_events": 0.25,
                "unique_confirmed_external_sellers": 1,
                "repeat_confirmed_external_sellers": 0,
                "top_confirmed_external_seller_share": 1.0,
            }},
            {"trigger_index": None, "flow_attribution": None},
        ]
        result = summarize(rows)
        self.assertEqual(result["triggered_trades"], 1)
        self.assertEqual(result["legacy_flow_flag_count"], 1)
        self.assertEqual(result["confirmed_external_flow_flag_count"], 0)
        self.assertEqual(result["legacy_flag_not_confirmed_after_identity_filter_count"], 1)
        self.assertEqual(result["total_ambiguous_creator_sells"], 1)


if __name__ == "__main__":
    unittest.main()
