import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from adaptive_v5_creator_flow_window_audit import build_launch_creator_map, classify_window, component_identity_audit, creator_wallets_observed, summarize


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
        self.assertEqual(result["row_level_external_sell_count"], 1)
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


    def test_first_seen_creator_wallet_reclassifies_later_creator_sells(self):
        events = [{"input_line": i} for i in range(1, 4)]
        raw = {
            1: {"creator": "creator-a", "user": "creator-a", "is_buy": True,
                "sol_amount": 100, "mint": "mint-x"},
            2: {"creator": "creator-b", "user": "creator-a", "is_buy": False,
                "sol_amount": 40, "mint": "mint-x"},
            3: {"creator": "creator-b", "user": "wallet-x", "is_buy": False,
                "sol_amount": 50, "mint": "mint-x"},
        }
        result = classify_window(
            events, raw, {"creator-a", "creator-b"}, canonical_creator_wallet="creator-a")
        self.assertTrue(result["legacy_flow_flag"])
        self.assertTrue(result["confirmed_external_flow_flag"])
        self.assertFalse(result["candidate_filtered_flow_flag"])
        self.assertFalse(result["canonical_flow_flag"])
        self.assertEqual(result["canonical_creator_sell_count"], 1)
        self.assertEqual(result["canonical_external_sell_count"], 1)

    def test_component_creator_wallet_set_can_remove_false_external_sell_flag(self):
        events = [{"input_line": i} for i in range(1, 5)]
        raw = {
            1: {"creator": "creator-a", "user": "creator-b", "is_buy": True,
                "sol_amount": 10, "mint": "mint-x"},
            2: {"creator": "creator-b", "user": "wallet-b", "is_buy": False,
                "sol_amount": 20, "mint": "mint-x"},
            3: {"creator": "creator-a", "user": "creator-a", "is_buy": False,
                "sol_amount": 30, "mint": "mint-x"},
            4: {"creator": "creator-a", "user": "creator-b", "is_buy": False,
                "sol_amount": 40, "mint": "mint-x"},
        }
        result = classify_window(events, raw, {"creator-a", "creator-b"})
        self.assertTrue(result["legacy_flow_flag"])
        self.assertTrue(result["confirmed_external_flow_flag"])
        self.assertFalse(result["candidate_filtered_flow_flag"])
        self.assertEqual(result["creator_identity_variant_sell_count"], 1)
        self.assertEqual(result["candidate_filtered_external_sell_count"], 1)
        self.assertEqual(result["confirmed_external_sell_count"], 1)
        self.assertEqual(result["row_level_external_sell_count"], 2)

    def test_launch_creator_map_uses_earliest_create_event_creator_not_transaction_user(self):
        raw = {
            1: {"mint": "mint-x", "slot": 10, "is_create_transaction": False,
                "classification": ["buy"], "creator": "creator-updated"},
            2: {"mint": "mint-x", "slot": 5, "is_create_transaction": True,
                "classification": ["create", "buy"], "user": "create-transaction-user",
                "creator": "launch-creator"},
            3: {"mint": "mint-x", "slot": 8, "is_create_transaction": True,
                "classification": ["create", "buy"], "creator": "later-create-value"},
            4: {"mint": "mint-y", "slot": 2, "is_create_transaction": False,
                "classification": ["buy"], "creator": "not-a-launch-event"},
        }
        self.assertEqual(
            build_launch_creator_map(raw),
            {"mint-x": "launch-creator"},
        )

    def test_creator_wallet_candidates_exclude_identities_first_seen_after_trigger(self):
        chain = [{"input_line": 1}, {"input_line": 2}, {"input_line": 3}]
        raw = {
            1: {"creator": "creator-a", "user": "wallet-a", "is_buy": True},
            2: {"creator": "creator-a", "user": "wallet-b", "is_buy": False},
            3: {"creator": "creator-b", "user": "creator-b", "is_buy": False},
        }
        observed_at_trigger = creator_wallets_observed(chain[:2], raw)
        self.assertEqual(observed_at_trigger, {"creator-a"})
        self.assertNotIn("creator-b", observed_at_trigger)

    def test_component_identity_audit_detects_creator_wallet_as_external(self):
        chain = [{"input_line": i} for i in range(1, 5)]
        raw = {
            1: {"creator": "creator-a", "user": "creator-b", "is_buy": True,
                "sol_amount": 10, "mint": "mint-x"},
            2: {"creator": "creator-b", "user": "wallet-b", "is_buy": False,
                "sol_amount": 20, "mint": "mint-x"},
            3: {"creator": "creator-a", "user": "creator-a", "is_buy": False,
                "sol_amount": 30, "mint": "mint-x"},
            4: {"creator": "creator-a", "user": "creator-b", "is_buy": False,
                "sol_amount": 40, "mint": "mint-x"},
        }
        result = component_identity_audit(chain, raw)
        self.assertEqual(result["creator_identity_variant_count"], 2)
        self.assertEqual(result["mint_variant_count"], 1)
        self.assertEqual(result["missing_raw_event_count"], 0)
        self.assertEqual(result["creator_sell_counts_by_identity"], {"creator-a": 1})
        self.assertEqual(result["creator_wallet_user_event_count"], 3)
        self.assertEqual(result["creator_wallet_mismatch_external_event_count"], 2)
        self.assertEqual(result["creator_wallet_mismatch_external_sell_count"], 1)
        self.assertEqual(result["majority_creator_field_value"], "creator-a")
        self.assertEqual(len(result["creator_identity_variant_event_rows"]), 1)
        self.assertEqual(result["creator_identity_variant_event_rows"][0]["input_line"], 2)
        self.assertEqual(result["first_creator_field_value"], "creator-a")
        self.assertTrue(result["first_creator_is_majority"])
        self.assertEqual(result["creator_identity_transition_count"], 2)

    def test_summary_counts_windows_that_lose_flow_flag_after_identity_filter(self):
        rows = [
            {"trigger_index": 10, "flow_attribution": {
                "missing_raw_event_count": 0, "legacy_flow_flag": True,
                "confirmed_external_flow_flag": True,
                "candidate_filtered_flow_flag": False,
                "canonical_flow_flag": False,
                "canonical_creator_sell_count": 1,
                "canonical_external_sell_count": 1,
                "canonical_external_seller_stats": {
                    "unique_sellers": 1, "repeat_sellers": 0, "top_seller_share": 1.0
                },
                "ambiguous_creator_buy_count": 0, "ambiguous_creator_sell_count": 1,
                "creator_sell_count": 1, "creator_identity_variant_count": 1,
                "creator_identity_variant_sell_count": 1,
                "confirmed_external_sell_count": 1,
                "row_level_external_sell_count": 2,
                "candidate_filtered_external_sell_count": 1,
                "ambiguous_creator_sell_event_share_of_all_sell_events": 0.25,
                "candidate_filtered_external_seller_stats": {
                    "unique_sellers": 1, "repeat_sellers": 0, "top_seller_share": 1.0
                },
            }},
            {"trigger_index": None, "flow_attribution": None},
        ]
        result = summarize(rows)
        self.assertEqual(result["triggered_trades"], 1)
        self.assertEqual(result["legacy_flow_flag_count"], 1)
        self.assertEqual(result["row_level_confirmed_external_flow_flag_count"], 1)
        self.assertEqual(result["candidate_filtered_external_flow_flag_count"], 0)
        self.assertEqual(result["legacy_flag_not_candidate_filtered_count"], 1)
        self.assertEqual(result["total_ambiguous_creator_sells"], 1)
        self.assertEqual(result["total_creator_identity_variant_sells"], 1)
        self.assertEqual(result["launch_creator_external_flow_flag_count"], 0)
        self.assertEqual(result["total_launch_creator_sells"], 1)


if __name__ == "__main__":
    unittest.main()
