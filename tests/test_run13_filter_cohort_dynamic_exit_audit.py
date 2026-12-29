import json
import tempfile
import unittest
from pathlib import Path

from analysis.run13_filter_cohort_dynamic_exit_audit import audit


class Run13FilterCohortDynamicExitAuditTests(unittest.TestCase):
    def test_groups_filter_cohorts_and_keeps_unresolved_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launches = [
                {"mint": "pass", "mayhem_mode": False, "notification_received_at": "2026-01-01T00:00:00Z"},
                {"mint": "fail", "mayhem_mode": False, "notification_received_at": "2026-01-01T00:00:00Z"},
                {"mint": "unknown", "mayhem_mode": False, "notification_received_at": "2026-01-01T00:00:00Z"},
            ]
            events = [
                {"type": "launch_filter_decision", "mint": "pass", "passed": True},
                {"type": "launch_filter_decision", "mint": "fail", "passed": False},
            ]
            status = {"collection_deadline_at": "2026-01-01T00:11:00Z"}
            policies = {"metadata": {"exit_horizon_ms": 0}, "policies": {
                "adaptive_combined_v6_launch_creator_aware": {"trades": [
                    {"mint": "pass", "status": "resolved", "exit_net_pct": 307.66,
                     "reason": "positive_flow_exhaustion", "entry_ms": 2000, "exit_ms": 4000},
                    {"mint": "fail", "status": "unresolved", "reason": "no_exit_trigger_observed",
                     "entry_ms": 2000},
                ]}
            }}
            for name, rows in (("launches.jsonl", launches), ("events.jsonl", events)):
                (root / name).write_text("".join(json.dumps(x) + "\n" for x in rows))
            (root / "status.json").write_text(json.dumps(status))
            (root / "policies.json").write_text(json.dumps(policies))

            result = audit(root / "launches.jsonl", root / "events.jsonl",
                           root / "status.json", root / "policies.json")
            groups = {x["filter_group"]: x for x in result["groups"]}
            self.assertEqual(result["complete_launch_cohort"], 3)
            self.assertEqual(groups["pass"]["entry_attempts"], 1)
            self.assertEqual(groups["pass"]["positive_resolved"], 1)
            self.assertEqual(groups["pass"]["median_observed_holding_ms"], 2000)
            self.assertEqual(groups["fail"]["unresolved"], 1)
            self.assertEqual(groups["undecided"]["no_entry_abstentions"], 1)

    def test_rejects_entries_outside_complete_cohort(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "launches.jsonl").write_text(
                json.dumps({"mint": "inside", "mayhem_mode": False,
                            "notification_received_at": "2026-01-01T00:00:00Z"}) + "\n"
            )
            (root / "events.jsonl").write_text("")
            (root / "status.json").write_text(json.dumps(
                {"collection_deadline_at": "2026-01-01T00:11:00Z"}))
            (root / "policies.json").write_text(json.dumps({
                "policies": {"adaptive_combined_v6_launch_creator_aware": {"trades": [
                    {"mint": "outside", "status": "resolved", "exit_net_pct": 1}
                ]}}
            }))
            with self.assertRaisesRegex(ValueError, "outside the complete launch cohort"):
                audit(root / "launches.jsonl", root / "events.jsonl",
                      root / "status.json", root / "policies.json")


if __name__ == "__main__":
    unittest.main()
