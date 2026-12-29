import json
import tempfile
import unittest
from pathlib import Path

from analysis.integrated_archive_readiness_audit import audit_decision, run_audit


class IntegratedArchiveReadinessAuditTests(unittest.TestCase):
    def test_missing_archive_fields_remain_missing_not_zero(self):
        row = audit_decision({
            "decision_id": "d1", "mint": "mint1", "session_id": "session5",
            "schema_version": "pumpfun-chain-paired-example-v1",
            "features": {"market_cap_usd": 7500.0, "external_net_sol": 0.5, "unique_external_buyers": 3},
        }, {})
        self.assertEqual(row["market_snapshot_v1"]["status"], "partial")
        self.assertNotIn("market_cap_usd", row["market_snapshot_v1"]["missing"])\n        self.assertIn("market_cap_usd", row["market_snapshot_v1"]["present"])
        self.assertEqual(row["wallet_snapshot_v1"]["status"], "unknown")
        self.assertEqual(row["decision_authorization"], "not_evaluated")
        self.assertFalse(row["historical_policy_decision_performed"])

    def test_wallet_rows_match_by_decision_id_and_report_schema_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            decisions = root / "decisions.jsonl"
            wallets = root / "wallets.jsonl"
            output = root / "audit.jsonl"
            summary = root / "summary.json"
            decisions.write_text(json.dumps({
                "decision_id": "d1", "mint": "m1", "features": {},
                "schema_version": "paired-v1",
            }) + "\n")
            wallets.write_text(json.dumps({
                "decision_id": "d1", "schema_version": "pumpfun-wallet-asof-context-v1",
                "history_basis": "strictly_lower_slot_only",
            }) + "\n")
            result = run_audit(decisions, wallets, output, summary)
            record = json.loads(output.read_text().strip())
            self.assertEqual(result["wallet_context_match_count"], 1)
            self.assertEqual(record["wallet_source_schema"], "pumpfun-wallet-asof-context-v1")
            self.assertEqual(record["wallet_snapshot_v1"]["status"], "unknown")
            self.assertEqual(result["historical_policy_decisions_performed"], 0)

    def test_duplicate_wallet_decision_ids_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "wallets.jsonl"
            path.write_text('{"decision_id":"d1"}\n{"decision_id":"d1"}\n')
            from analysis.integrated_archive_readiness_audit import index_wallets
            with self.assertRaises(ValueError):
                index_wallets(path)


if __name__ == "__main__":
    unittest.main()
