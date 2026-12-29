import json
import tempfile
import unittest
from pathlib import Path

from analysis.integrated_archive_policy_adapter import build, build_record


class IntegratedArchivePolicyAdapterTests(unittest.TestCase):
    def test_only_exact_fields_are_mapped_and_unknowns_stay_null(self):
        decision = {
            "decision_id": "d1", "mint": "mint1", "session_id": "s",
            "as_of_slot": 10, "as_of_chain_component_id": "c1",
            "as_of_chain_position": 2, "schema_version": "source-v1",
            "features": {
                "unique_external_buyers": 4, "top_buyer_share": 0.4,
                "recent_5_event_external_buy_count": 3,
                "recent_5_event_external_sell_count": 2,
                "external_net_sol": 1.2,
            },
        }
        wallet = {
            "launch_creator_prior_launch_count": 2,
            "wallet_prior_other_mint_history_coverage": 0.5,
        }
        chain = {
            "post_virtual_sol_reserves": 123456,
            "post_virtual_token_reserves": 987654,
        }
        row = build_record(
            decision, 7, (3, wallet), (4, chain),
            {"decisions": "decisions.jsonl", "wallets": "wallets.jsonl",
             "chain_states": "states.jsonl"},
        )
        self.assertEqual(row["market_features"]["recent_5_buy_count"]["value"], 3)
        self.assertEqual(row["market_features"]["quote_reserve_raw"]["value"], "123456")
        self.assertEqual(row["market_features"]["token_reserve_raw"]["value"], "987654")
        self.assertEqual(row["wallet_features"]["creator_prior_launch_count"]["value"], 2)
        self.assertEqual(row["wallet_features"]["cross_mint_history_coverage"]["value"], 0.5)
        self.assertIsNone(row["market_features"]["market_cap_usd"]["value"])
        self.assertIsNone(row["market_features"]["normalized_external_net_sol_flow"]["value"])
        self.assertIsNone(row["wallet_features"]["creator_net_sell_sol"]["value"])
        self.assertIsNone(row["causal_z_features"]["net_buy_depth"]["value"])
        self.assertFalse(row["historical_policy_decision_performed"])

    def test_missing_join_rows_do_not_create_fake_values(self):
        decision = {"decision_id": "d2", "mint": "m", "features": {}}
        row = build_record(
            decision, 1, None, None,
            {"decisions": "d.jsonl", "wallets": "w.jsonl",
             "chain_states": "c.jsonl"},
        )
        self.assertFalse(row["wallet_context_joined"])
        self.assertFalse(row["chain_state_joined"])
        self.assertIsNone(row["wallet_features"]["creator_prior_launch_count"]["value"])
        self.assertEqual(row["decision_time_status"], "unknown_no_event_time_in_archive")

    def test_batch_join_and_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            decisions = root / "decisions.jsonl"
            wallets = root / "wallets.jsonl"
            states = root / "states.jsonl"
            output = root / "mapped.jsonl"
            summary = root / "summary.json"
            decisions.write_text(json.dumps({
                "decision_id": "d1", "mint": "m", "session_id": "s",
                "as_of_chain_component_id": "c", "as_of_chain_position": 0,
                "features": {"top_buyer_share": 0.25},
            }) + "\n")
            wallets.write_text(json.dumps({
                "decision_id": "d1", "launch_creator_prior_launch_count": 1,
                "wallet_prior_other_mint_history_coverage": 0.0,
            }) + "\n")
            states.write_text(json.dumps({
                "chain_component_id": "c", "chain_position": 0,
                "post_virtual_sol_reserves": 10, "post_virtual_token_reserves": 20,
            }) + "\n")
            result = build(decisions, wallets, states, output, summary)
            self.assertEqual(result["decision_count"], 1)
            self.assertEqual(result["counts"]["market_fields_populated"], 3)
            self.assertEqual(result["counts"]["wallet_fields_populated"], 3)
            self.assertEqual(result["counts"]["chain_state_joined"], 1)
            mapped = json.loads(output.read_text().strip())
            self.assertEqual(mapped["decision_authorization"], "not_evaluated")


if __name__ == "__main__":
    unittest.main()
