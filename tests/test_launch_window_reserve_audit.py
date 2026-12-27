import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from launch_window_reserve_audit import audit


class LaunchWindowReserveAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write_jsonl(self, name, rows):
        path = self.root / name
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return str(path)

    def test_reconstructs_exact_linear_edge_and_excludes_window_boundary(self):
        launches = [{"mint": "M", "signature": "create", "mayhem_mode": False,
                     "notification_received_at": "2026-01-01T00:00:00Z"}]
        trades = [
            {"mint": "M", "signature": "s1", "instruction_index": 1, "inner_instruction_index": 0,
             "status": "successful", "mayhem_mode": False, "received_at": "2026-01-01T00:00:01Z",
             "is_buy": True, "virtual_sol_reserves": "110", "virtual_token_reserves": "90",
             "sol_amount": "10", "token_amount": "10"},
            {"mint": "M", "signature": "s2", "instruction_index": 1, "inner_instruction_index": 0,
             "status": "successful", "mayhem_mode": False, "received_at": "2026-01-01T00:00:02Z",
             "is_buy": True, "virtual_sol_reserves": "115", "virtual_token_reserves": "85",
             "sol_amount": "5", "token_amount": "5"},
            {"mint": "M", "signature": "s3", "instruction_index": 1, "inner_instruction_index": 0,
             "status": "successful", "mayhem_mode": False, "received_at": "2026-01-01T00:10:00Z",
             "is_buy": False, "virtual_sol_reserves": "110", "virtual_token_reserves": "90",
             "sol_amount": "5", "token_amount": "5"},
        ]
        events = [
            {"type": "collector_started", "started_at": "2026-01-01T00:00:00Z",
             "duration_minutes": 30, "collection_deadline_at": "2026-01-01T00:30:00Z"},
            {"type": "launch_filter_decision", "mint": "M", "passed": True},
        ]
        result = audit(self.write_jsonl("launches.jsonl", launches),
                       self.write_jsonl("trades.jsonl", trades),
                       self.write_jsonl("events.jsonl", events))
        self.assertEqual(result["eligible_non_mayhem_launches"], 1)
        self.assertEqual(result["eligible_price_transition_events"], 2)
        self.assertEqual(result["exact_reserve_edges"], 1)
        self.assertEqual(result["linear_components"], 1)
        self.assertEqual(result["ambiguous_components"], 0)
        self.assertEqual(result["per_mint"][0]["eligible_reserve_events"], 2)


if __name__ == "__main__":
    unittest.main()
