import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from five_session_entry_context_audit import (
    analyse_archive, bh_adjust, latest_prior, ranks, spearman,
)


class FiveSessionEntryContextAuditTests(unittest.TestCase):
    def test_latest_prior_excludes_equal_and_future_snapshots(self):
        rows = [
            {"feature_basis": "receipt_time_causal", "snapshot_ms": 500},
            {"feature_basis": "receipt_time_causal", "snapshot_ms": 1000},
            {"feature_basis": "receipt_time_causal", "snapshot_ms": 1500},
        ]
        self.assertEqual(latest_prior(rows, 1000)["snapshot_ms"], 500)
        self.assertIsNone(latest_prior(rows, 500))

    def test_rank_correlation_and_multiple_testing(self):
        self.assertEqual(ranks([3, 1, 1]), [3.0, 1.5, 1.5])
        self.assertAlmostEqual(spearman([1, 2, 3], [3, 2, 1]), -1.0)
        adjusted = bh_adjust([0.01, 0.04, 0.03])
        self.assertAlmostEqual(adjusted[0], 0.03)
        self.assertGreaterEqual(adjusted[1], adjusted[2])

    def test_archive_preserves_unresolved_and_strict_join(self):
        with tempfile.TemporaryDirectory() as temp:
            archive_path = Path(temp) / "fixture.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                for session in range(1, 6):
                    root = f"imported/s{session}/fixture"
                    features = [
                        {"mint": f"a{session}", "snapshot_ms": 500,
                         "feature_basis": "receipt_time_causal",
                         "features": {"buy_acceleration": 1.0}},
                        {"mint": f"a{session}", "snapshot_ms": 1000,
                         "feature_basis": "receipt_time_causal",
                         "features": {"buy_acceleration": 99.0}},
                        {"mint": f"b{session}", "snapshot_ms": 500,
                         "feature_basis": "receipt_time_causal",
                         "features": {"buy_acceleration": 2.0}},
                    ]
                    archive.writestr(root + "/dynamic_features.jsonl",
                                     "\n".join(json.dumps(x) for x in features))
                    replay = {"trades": [
                        {"mint": f"a{session}", "status": "resolved",
                         "entry_ms": 1000, "exit_net_pct": -2.0},
                        {"mint": f"b{session}", "status": "unresolved",
                         "entry_ms": 1000, "exit_net_pct": None},
                        {"mint": f"c{session}", "status": "resolved",
                         "entry_ms": 400, "exit_net_pct": 3.0},
                    ]}
                    archive.writestr(
                        root + "/strict-chain-replay/all-event-slippage-100bps.json",
                        json.dumps(replay),
                    )
            result = analyse_archive(archive_path, permutations=25)
            self.assertEqual(result["coverage"]["entry_attempts"], 15)
            self.assertEqual(result["coverage"]["resolved_attempts"], 10)
            self.assertEqual(result["coverage"]["unresolved_attempts"], 5)
            self.assertEqual(result["coverage"]["resolved_joined"], 5)
            self.assertEqual(result["coverage"]["resolved_without_prior_snapshot"], 5)
            self.assertEqual(result["coverage"]["wins_joined"], 0)
            self.assertEqual(result["coverage"]["losses_joined"], 5)
            self.assertEqual(result["rows"][0]["feature_snapshot_ms"], 500)
            self.assertEqual(result["rows"][0]["buy_acceleration"], 1.0)


if __name__ == "__main__":
    unittest.main()
