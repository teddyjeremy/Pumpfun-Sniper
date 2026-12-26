import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "build-creator-state-timeline.py"
spec = importlib.util.spec_from_file_location("creator_state_timeline", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class CreatorStateTimelineTests(unittest.TestCase):
    def test_same_slot_conflicting_tradeevent_creators_become_unknown(self):
        rows = [
            {"source":"trade_event_creator","slot":10,"creator_value":"CreatorA"},
            {"source":"trade_event_creator","slot":10,"creator_value":"CreatorB"},
            {"source":"trade_event_creator","slot":11,"creator_value":"CreatorB"},
        ]
        intervals = mod.build_slot_intervals(rows)
        self.assertEqual(intervals[0]["state_status"],"ambiguous_same_slot_creator_values")
        self.assertIsNone(intervals[0]["creator_value"])
        self.assertEqual(intervals[1]["creator_value"],"CreatorB")

    def test_update_instruction_without_value_creates_pending_state(self):
        rows = [
            {"source":"trade_event_creator","slot":10,"creator_value":"CreatorA"},
            {"source":"creator_update_instruction","slot":11,"creator_value":None,"transaction_status":"successful"},
            {"source":"trade_event_creator","slot":12,"creator_value":"CreatorB"},
        ]
        intervals = mod.build_slot_intervals(rows)
        self.assertEqual(intervals[1]["state_status"],"pending_update_confirmation_or_same_slot_order")
        self.assertIsNone(intervals[1]["creator_value"])
        self.assertEqual(intervals[2]["creator_value"],"CreatorB")

    def test_asof_features_use_strictly_prior_receipt_time(self):
        trades = [
            {"session":"s","mint":"m","received_at":"2026-01-01T00:00:00Z","signature":"a","creator":"A"},
            {"session":"s","mint":"m","received_at":"2026-01-01T00:00:01Z","signature":"b","creator":"B"},
            {"session":"s","mint":"m","received_at":"2026-01-01T00:00:01Z","signature":"c","creator":"C"},
            {"session":"s","mint":"m","received_at":"2026-01-01T00:00:02Z","signature":"d","creator":"D"},
        ]
        rows = mod.build_asof_features(trades, [], {("s","m"):{"creator_arg":"DeclaredA"}})
        self.assertIsNone(rows[0]["prior_confirmed_trade_event_creator"])
        self.assertEqual(rows[0]["declared_create_creator_arg"],"DeclaredA")
        self.assertEqual(rows[1]["prior_confirmed_trade_event_creator"],"A")
        self.assertEqual(rows[2]["prior_confirmed_trade_event_creator"],"A")
        self.assertIsNone(rows[3]["prior_confirmed_trade_event_creator"])
        self.assertTrue(rows[3]["prior_state_ambiguous"])


    def test_failed_update_instruction_does_not_invalidate_state(self):
        rows = [
            {"source":"trade_event_creator","slot":10,"creator_value":"CreatorA"},
            {"source":"creator_update_instruction","slot":11,"creator_value":None,
             "transaction_status":"failed"},
            {"source":"trade_event_creator","slot":12,"creator_value":"CreatorA"},
        ]
        intervals = mod.build_slot_intervals(rows)
        self.assertEqual(len(intervals),1)
        self.assertEqual(intervals[0]["creator_value"],"CreatorA")
        self.assertEqual(intervals[0]["state_status"],"observed_trade_event_creator")

if __name__ == "__main__":
    unittest.main()
