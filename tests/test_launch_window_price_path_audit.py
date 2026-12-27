import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from launch_window_price_path_audit import audit


class LaunchWindowPricePathAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write_jsonl(self, name, rows):
        path = self.root / name
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return str(path)

    def test_reconstructs_full_chain_before_final_transaction_states(self):
        launches = [{"mint": "M", "signature": "create", "mayhem_mode": False,
                     "notification_received_at": "2026-01-01T00:00:00Z"}]
        trades = [
            {"mint": "M", "signature": "s1", "instruction_index": 1, "inner_instruction_index": 0,
             "status": "successful", "mayhem_mode": False, "received_at": "2026-01-01T00:00:00Z",
             "elapsed_ms": 0, "is_create_transaction": True, "is_buy": True,
             "virtual_sol_reserves": "110", "virtual_token_reserves": "90", "sol_amount": "10", "token_amount": "10"},
            {"mint": "M", "signature": "s1", "instruction_index": 2, "inner_instruction_index": 0,
             "status": "successful", "mayhem_mode": False, "received_at": "2026-01-01T00:00:00Z",
             "elapsed_ms": 0, "is_create_transaction": True, "is_buy": True,
             "virtual_sol_reserves": "120", "virtual_token_reserves": "80", "sol_amount": "10", "token_amount": "10"},
            {"mint": "M", "signature": "s2", "instruction_index": 1, "inner_instruction_index": 0,
             "status": "successful", "mayhem_mode": False, "received_at": "2026-01-01T00:00:03Z",
             "elapsed_ms": 3000, "is_create_transaction": False, "is_buy": True,
             "virtual_sol_reserves": "150", "virtual_token_reserves": "60", "sol_amount": "30", "token_amount": "20"},
        ]
        events = [
            {"type": "collector_started", "started_at": "2026-01-01T00:00:00Z",
             "duration_minutes": 30, "collection_deadline_at": "2026-01-01T00:30:00Z"},
            {"type": "launch_filter_decision", "mint": "M", "passed": True},
        ]
        result = audit(self.write_jsonl("launches.jsonl", launches),
                       self.write_jsonl("trades.jsonl", trades),
                       self.write_jsonl("events.jsonl", events))
        self.assertEqual(result["single_linear_final_transaction_paths"], 1)
        row = result["per_mint"][0]
        self.assertEqual(row["final_transaction_states"], 2)
        self.assertAlmostEqual(row["decision_multiple_vs_first_observed_pre_price"], 1.5)
        self.assertGreaterEqual(row["max_additional_multiple_after_decision"], 1.5)
        self.assertEqual(row["hit_1_5x_after_decision_ms"], 3000)


if __name__ == "__main__":
    unittest.main()
