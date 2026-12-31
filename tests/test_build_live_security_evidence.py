import tempfile
import unittest
from pathlib import Path

from analysis.build_live_security_evidence import build_records, build_file
from analysis.security_evidence_point_in_time import classify_security_evidence


class BuildLiveSecurityEvidenceTests(unittest.TestCase):
    def snapshot(self, context_slot=105):
        return {
            "schema_version": "pumpfun-raw-account-state-snapshot-v1",
            "capture_id": "capture-1",
            "mint": "Mint111111111111111111111111111111111",
            "snapshot_kind": "post_first_stage_launch",
            "triggering_signature": "launch-signature",
            "triggering_slot": 100,
            "decision_slot": 100,
            "rpc_context_slot": context_slot,
            "observed_at": "2026-12-31T15:00:00Z",
            "status": "unknown",
            "reason_codes": ["rpc_failed"],
            "accounts": [],
        }

    def test_preserves_slots_and_rejects_future_rpc_context(self):
        record = build_records(self.snapshot(context_slot=105))[0]
        self.assertEqual(record["observed_slot"], 105)
        self.assertEqual(record["source_decision_slot"], 100)
        self.assertEqual(record["source_snapshot_status"], "unknown")
        diagnostic = classify_security_evidence(
            record, decision_id="decision-1", mint="Mint111111111111111111111111111111111", decision_slot=100)
        self.assertEqual(diagnostic["status"], "rejected_future_evidence")
        self.assertIn("security_observed_after_decision", diagnostic["reason_codes"])

    def test_prior_record_remains_unknown_without_freshness_policy(self):
        record = build_records(self.snapshot(context_slot=95))[0]
        diagnostic = classify_security_evidence(
            record, decision_id="decision-2", mint="Mint111111111111111111111111111111111", decision_slot=100)
        self.assertEqual(diagnostic["status"], "unknown")
        self.assertIn("security_freshness_policy_not_configured", diagnostic["reason_codes"])

    def test_file_summary_counts_raw_snapshots_and_writes_records(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "snapshots.jsonl"
            output = Path(temp) / "security.jsonl"
            summary = Path(temp) / "summary.json"
            source.write_text(
                __import__("json").dumps(self.snapshot(context_slot=95)) + "\n",
                encoding="utf-8")
            result = build_file(source, output, summary)
            self.assertEqual(result["raw_snapshots_processed"], 1)
            self.assertEqual(result["security_records_written"], 1)
            self.assertTrue(output.read_text(encoding="utf-8").strip())
            self.assertEqual(result["policy_authorizations"], 0)


if __name__ == "__main__":
    unittest.main()
