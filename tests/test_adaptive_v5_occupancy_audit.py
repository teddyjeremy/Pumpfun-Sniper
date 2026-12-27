import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from adaptive_v5_occupancy_audit import occupancy_audit, summarize


class AdaptiveV5OccupancyAuditTests(unittest.TestCase):
    def row(self, mint, slot, status="resolved", exit_slot=None, reason=None):
        return {
            "mint": mint, "entry_source_line": slot, "entry_slot": slot,
            "status": status, "exit_slot": exit_slot, "reason": reason,
        }

    def test_unresolved_position_keeps_slot_until_later_entry(self):
        rows = [
            self.row("A", 10, "unresolved", None, "no_exit_trigger_observed"),
            self.row("B", 11, "resolved", 12),
            self.row("C", 12, "resolved", 13),
        ]
        audit = occupancy_audit(rows, 2)
        self.assertEqual(audit["capacity_blocked_candidate_count"], 1)
        self.assertEqual(audit["capacity_blocked_candidates"][0]["mint"], "C")
        self.assertEqual(audit["occupancy_timeline"][1]["active_before_batch"], 1)
        self.assertTrue(audit["occupancy_timeline"][2]["capacity_blocked"])

    def test_same_slot_candidates_are_atomic(self):
        rows = [
            self.row("A", 10, "unresolved", None),
            self.row("B", 11, "resolved", 20),
            self.row("C", 11, "resolved", 20),
        ]
        audit = occupancy_audit(rows, 2)
        self.assertEqual(audit["capacity_blocked_candidate_count"], 2)
        self.assertTrue(audit["occupancy_timeline"][1]["capacity_blocked"])

    def test_fee_floor_abstention_does_not_occupy_slot(self):
        rows = [
            self.row("A", 10, "abstained", None, "fixed_fee_share_limit"),
            self.row("B", 11, "resolved", 12),
        ]
        audit = occupancy_audit(rows, 1)
        self.assertEqual(audit["capacity_blocked_candidate_count"], 0)
        self.assertEqual(audit["occupancy_timeline"][1]["active_before_batch"], 0)

    def test_summary_keeps_unresolved_separate(self):
        rows = [
            {"status": "resolved", "exit_net_pct": -5, "observed_age_slots": 3,
             "holding_duration_ms": 1000, "trigger_to_fill_slots": 0,
             "trigger_to_fill_gap_pct_points": -1, "trigger_risk_pct": -4,
             "trigger_net_pct": -5, "trigger_slot": 13, "reason": "hard_loss"},
            {"status": "unresolved", "observed_age_slots": 5,
             "unresolved_age_to_session_end_slots": 10, "trigger_slot": None},
        ]
        result = summarize(rows)
        self.assertEqual(result["resolved"], 1)
        self.assertEqual(result["unresolved"], 1)
        self.assertEqual(result["median_entry_to_exit_slots"], 3)
        self.assertEqual(result["median_trigger_risk_pct"], -4)


if __name__ == "__main__":
    unittest.main()
