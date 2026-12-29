import json
import tempfile
import unittest
from pathlib import Path

from analysis.integrated_archive_source_context import build_source_contexts


class IntegratedArchiveSourceContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write_rows(self, name, rows):
        path = self.root / name
        path.write_text("".join(json.dumps(row) + "\n" for row in rows),
                        encoding="utf-8")
        return path

    def run_adapter(self, decisions, states, wallets, micro):
        paths = [
            self.write_rows("decisions.jsonl", decisions),
            self.write_rows("states.jsonl", states),
            self.write_rows("wallets.jsonl", wallets),
            self.write_rows("micro.jsonl", micro),
        ]
        output, summary = self.root / "out.jsonl", self.root / "summary.json"
        result = build_source_contexts(*paths, output, summary)
        rows = [json.loads(line) for line in output.read_text().splitlines()]
        return rows, result

    def base_decision(self):
        return {
            "decision_id": "d1", "mint": "mint1", "session_id": "session5",
            "session_index": 5, "as_of_slot": 100,
            "as_of_signature": "sig1", "as_of_instruction_index": 2,
            "as_of_inner_instruction_index": 0,
            "as_of_chain_component_id": "mint1:componentA",
            "as_of_chain_position": 7, "schema_version": "decision-v1",
            "features": {"external_net_sol": 0.25, "top_buyer_share": None},
        }

    def test_exact_chain_component_and_position_join(self):
        decision = self.base_decision()
        states = [
            {"mint": "mint1", "chain_component_id": "mint1:componentA",
             "chain_position": 6, "state_id": "wrong-position"},
            {"mint": "mint1", "chain_component_id": "mint1:componentB",
             "chain_position": 7, "state_id": "wrong-component"},
            {"mint": "mint1", "chain_component_id": "mint1:componentA",
             "chain_position": 7, "state_id": "exact", "post_virtual_sol_reserves": 30,
             "post_virtual_token_reserves": 40, "fee_bps": 125},
        ]
        wallet = {"decision_id": "d1", "mint": "mint1", "as_of_slot": 100,
                  "as_of_chain_component_id": "mint1:componentA",
                  "as_of_chain_position": 7, "schema_version": "wallet-v1"}
        micro = {"decision_id": "d1", "mint": "mint1", "as_of_slot": 100,
                 "as_of_chain_component_id": "mint1:componentA",
                 "as_of_chain_position": 7, "schema_version": "micro-v1"}
        rows, summary = self.run_adapter([decision], states, [wallet], [micro])
        self.assertEqual(rows[0]["reserve_state"]["state_id"], "exact")
        self.assertEqual(summary["reserve_state_match_count"], 1)
        self.assertEqual(summary["wallet_context_match_count"], 1)
        self.assertEqual(summary["microstructure_match_count"], 1)

    def test_null_source_features_are_not_converted_to_zero(self):
        rows, summary = self.run_adapter(
            [self.base_decision()], [], [], [])
        self.assertIsNone(rows[0]["market_source_features"]["top_buyer_share"])
        self.assertEqual(rows[0]["market_source_features"]["external_net_sol"], 0.25)
        self.assertEqual(summary["reserve_state_missing_count"], 1)
        self.assertEqual(summary["wallet_context_missing_count"], 1)

    def test_duplicate_exact_reserve_state_is_rejected(self):
        state = {"mint": "mint1", "chain_component_id": "mint1:componentA",
                 "chain_position": 7, "state_id": "same"}
        with self.assertRaisesRegex(ValueError, "duplicate reserve-state"):
            self.run_adapter([self.base_decision()], [state, state], [], [])

    def test_wallet_binding_mismatch_is_rejected(self):
        wallet = {"decision_id": "d1", "mint": "other-mint", "as_of_slot": 100}
        with self.assertRaisesRegex(ValueError, "wallet decision binding mismatch"):
            self.run_adapter([self.base_decision()], [], [wallet], [])

    def test_typed_contracts_are_not_claimed_as_constructed(self):
        rows, _ = self.run_adapter([self.base_decision()], [], [], [])
        self.assertEqual(rows[0]["typed_market_snapshot_v1"], "not_constructed")
        self.assertEqual(rows[0]["typed_wallet_snapshot_v1"], "not_constructed")


if __name__ == "__main__":
    unittest.main()
