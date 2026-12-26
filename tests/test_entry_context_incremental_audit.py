import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from entry_context_incremental_audit import join_session, summarize, spearman


class EntryContextIncrementalAuditTests(unittest.TestCase):
    def test_uses_strictly_earlier_snapshot(self):
        entries = [{"mint": "m1", "status": "resolved", "exit_net_pct": 3.0,
                    "entry_ms": 2000, "creator_prior_sold_launches": 1}]
        features = [
            {"mint": "m1", "snapshot_ms": 1500, "feature_basis": "receipt_time_causal",
             "features": {"net_buy_depth": 1}},
            {"mint": "m1", "snapshot_ms": 2000, "feature_basis": "receipt_time_causal",
             "features": {"net_buy_depth": 999}},
            {"mint": "m1", "snapshot_ms": 2500, "feature_basis": "receipt_time_causal",
             "features": {"net_buy_depth": 9999}},
        ]
        rows, missing = join_session("s5", entries, features)
        self.assertEqual(missing, [])
        self.assertEqual(rows[0]["snapshot_ms"], 1500)
        self.assertEqual(rows[0]["net_buy_depth"], 1)
        self.assertEqual(rows[0]["snapshot_lag_ms"], 500)

    def test_keeps_unresolved_and_capacity_abstentions_separate(self):
        rows = [
            {"status": "resolved", "exit_net_pct": 2.0, "net_buy_depth": 1},
            {"status": "unresolved", "exit_net_pct": None, "net_buy_depth": 2},
            {"status": "abstained", "exit_net_pct": None, "net_buy_depth": 3},
        ]
        out = summarize(rows)
        self.assertEqual(out["resolved"], 1)
        self.assertEqual(out["unresolved"], 1)
        self.assertEqual(out["capacity_abstained"], 1)
        self.assertEqual(out["resolved_wins"], 1)

    def test_spearman_handles_ties_and_monotonicity(self):
        self.assertAlmostEqual(spearman([1, 1, 2, 3], [2, 2, 4, 6]), 1.0)


if __name__ == "__main__":
    unittest.main()
