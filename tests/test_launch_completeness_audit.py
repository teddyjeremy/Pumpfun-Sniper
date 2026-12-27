import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from launch_completeness_audit import audit


class LaunchCompletenessAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write_jsonl(self, name, rows):
        path = self.root / name
        path.write_text("".join(json.dumps(row) + "\\n" for row in rows), encoding="utf-8")
        return str(path)

    def test_uses_deadline_not_last_trade_to_measure_window(self):
        launches = [
            {"mint": "FULL", "signature": "create-full", "notification_received_at": "2026-01-01T00:00:00Z", "mayhem_mode": False},
            {"mint": "LATE", "signature": "create-late", "notification_received_at": "2026-01-01T00:25:00Z", "mayhem_mode": False},
            {"mint": "MAYHEM", "signature": "create-mayhem", "notification_received_at": "2026-01-01T00:00:00Z", "mayhem_mode": True},
        ]
        trades = [{
            "mint": "FULL", "signature": "trade-1", "received_at": "2026-01-01T00:00:01Z",
            "is_buy": True, "user": "buyer", "transaction_fee_lamports": 5000,
            "virtual_sol_reserves": "1", "virtual_token_reserves": "2",
            "real_sol_reserves": "3", "real_token_reserves": "4",
        }]
        events = [
            {"type": "collector_started", "started_at": "2026-01-01T00:00:00Z",
             "duration_minutes": 30, "collection_deadline_at": "2026-01-01T00:30:00Z"},
            {"type": "launch_filter_decision", "mint": "FULL", "passed": True, "filter_version": "v0.2"},
        ]
        result = audit(self.write_jsonl("launches.jsonl", launches),
                       self.write_jsonl("trades.jsonl", trades),
                       self.write_jsonl("events.jsonl", events))
        self.assertEqual(result["launches"]["non_mayhem_full_10m_window"], 1)
        self.assertEqual(result["launches"]["full_window_with_trade_events"], 1)
        per_mint = {x["mint"]: x for x in result["per_launch"]}
        self.assertTrue(per_mint["FULL"]["ten_minute_window_complete"])
        self.assertFalse(per_mint["LATE"]["ten_minute_window_complete"])
        self.assertEqual(per_mint["FULL"]["trade_rows_first_10m"], 1)

    def test_excludes_trade_at_ten_minute_boundary(self):
        launches = [{"mint": "A", "signature": "c",
                     "notification_received_at": "2026-01-01T00:00:00Z", "mayhem_mode": False}]
        trades = [{"mint": "A", "signature": "late-trade",
                   "received_at": "2026-01-01T00:10:00Z", "is_buy": False, "user": "seller"}]
        events = [{"type": "collector_started", "started_at": "2026-01-01T00:00:00Z",
                   "duration_minutes": 30, "collection_deadline_at": "2026-01-01T00:30:00Z"}]
        result = audit(self.write_jsonl("l.jsonl", launches),
                       self.write_jsonl("t.jsonl", trades), self.write_jsonl("e.jsonl", events))
        row = result["per_launch"][0]
        self.assertTrue(row["ten_minute_window_complete"])
        self.assertEqual(row["trade_rows_first_10m"], 0)


if __name__ == "__main__":
    unittest.main()
