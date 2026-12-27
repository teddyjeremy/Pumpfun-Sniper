import json
import tempfile
import unittest
from pathlib import Path

from analysis.entry_feature_family_walkforward import analyze, median_scale, session_stratified_auc


class EntryFeatureFamilyWalkforwardTests(unittest.TestCase):
    def _write_jsonl(self, path, rows):
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def _features(self, prefix, n=4):
        rows = []
        for i in range(n):
            rows.append({
                "mint": f"{prefix}-{i}", "snapshot_ms": 2000,
                "features": {
                    "price_impact": i * 0.1, "price_reclaim": i * 0.05,
                    "net_buy_depth": i * 0.2, "buy_depth": i * 0.3,
                    "sell_depth": i * 0.1, "buy_acceleration": i * 0.2,
                    "late_net_flow": i * 0.2, "sell_acceleration": -i * 0.1,
                    "buy_flow_decay": 0.0, "negative_net_flow": 0.0,
                    "unique_buyer_rate": i + 1, "effective_buyers": i + 1,
                    "same_slot_buyer_breadth": i, "top_buyer_share": 1 / (i + 1),
                    "launch_creator_net_sell": -i * 0.1,
                    "creator_identity_coverage": 1.0,
                },
                "quality": {"connected_event_coverage": 1.0, "largest_chain_events": i + 1},
            })
        return rows

    def _outcomes(self, prefix):
        return {"trades": [
            {"mint": f"{prefix}-0", "status": "resolved", "exit": "TP", "exit_net_pct": 2.0},
            {"mint": f"{prefix}-1", "status": "resolved", "exit": "SL", "exit_net_pct": -3.0},
            {"mint": f"{prefix}-2", "status": "unresolved",
             "reason": "no_external_buy_after_two_slot_wait"},
            {"mint": f"{prefix}-3", "status": "unresolved", "reason": "no_executable_successor"},
        ]}

    def test_prior_only_scoring_and_outcome_accounting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = []
            for session in ("s1", "s2"):
                features = root / f"{session}.jsonl"
                outcomes = root / f"{session}.json"
                self._write_jsonl(features, self._features(session))
                outcomes.write_text(json.dumps(self._outcomes(session)), encoding="utf-8")
                manifest.append({
                    "session_id": session,
                    "features": str(features),
                    "outcomes": str(outcomes),
                })

            result = analyze(manifest, min_prior=3, permutations=10)
            first, second = result["sessions"]
            self.assertEqual(first["normalizer_training_sessions"], [])
            self.assertEqual(first["family_score_coverage"]["market_curve"], 0)
            self.assertEqual(second["normalizer_training_sessions"], ["s1"])
            self.assertEqual(second["normalizer_training_rows"]["price_impact"], 4)
            self.assertEqual(second["family_score_coverage"]["market_curve"], 4)
            self.assertEqual(result["candidate_count"], 8)
            self.assertEqual(result["no_entry_abstentions"], 2)
            self.assertEqual(result["entry_attempts"], 6)
            self.assertEqual(result["resolved"], 4)
            self.assertEqual(result["entered_unresolved"], 2)


    def test_auc_is_evaluated_within_sessions_only(self):
        rows = [
            {"session_id": "s1", "market_curve": 1.0, "exit_net_pct": 2.0},
            {"session_id": "s1", "market_curve": 2.0, "exit_net_pct": 1.0},
            {"session_id": "s1", "market_curve": 3.0, "exit_net_pct": -1.0},
            {"session_id": "s2", "market_curve": 100.0, "exit_net_pct": -1.0},
            {"session_id": "s2", "market_curve": 101.0, "exit_net_pct": -2.0},
        ]
        result = session_stratified_auc(rows, "market_curve")
        self.assertEqual(result["evaluable_sessions"], 1)
        self.assertAlmostEqual(result["mean_auc"], 0.0)
        self.assertEqual(list(result["per_session"]), ["s1"])

    def test_mad_scale_has_stable_fallback(self):
        stat = median_scale([5, 5, 5, 5])
        self.assertEqual(stat["median"], 5)
        self.assertEqual(stat["scale"], 1.0)
        self.assertEqual(stat["n"], 4)


    def test_holdout_statistics_include_only_final_evaluation_session(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = []
            for session in ("s1", "s2", "s3"):
                features = root / f"{session}.jsonl"
                outcomes = root / f"{session}.json"
                self._write_jsonl(features, self._features(session))
                outcomes.write_text(json.dumps(self._outcomes(session)), encoding="utf-8")
                manifest.append({
                    "session_id": session,
                    "features": str(features),
                    "outcomes": str(outcomes),
                })

            result = analyze(manifest, min_prior=3, permutations=10,
                             evaluation_session="s3")
            self.assertEqual(result["scoring_scope"], "holdout_session_only")
            self.assertEqual(result["evaluation_session"], "s3")
            self.assertEqual(result["candidate_count"], 12)
            self.assertEqual(result["evaluation_summary"]["session_id"], "s3")
            self.assertEqual(result["evaluation_summary"]["replay_candidate_rows"], 4)
            self.assertEqual(result["evaluation_summary"]["no_entry_abstentions"], 1)
            self.assertEqual(result["evaluation_summary"]["entered_unresolved"], 1)
            self.assertEqual(result["family_results"]["creator"]["resolved_n"], 2)
            self.assertEqual(list(result["family_results"]["creator"]["per_session"]), ["s3"])
            self.assertEqual(result["sessions"][2]["normalizer_training_sessions"], ["s1", "s2"])
            self.assertEqual(result["sessions"][2]["normalizer_training_rows"]["launch_creator_net_sell"], 8)

    def test_holdout_must_be_the_final_manifest_session(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = []
            for session in ("s1", "s2"):
                features = root / f"{session}.jsonl"
                outcomes = root / f"{session}.json"
                self._write_jsonl(features, self._features(session))
                outcomes.write_text(json.dumps(self._outcomes(session)), encoding="utf-8")
                manifest.append({
                    "session_id": session,
                    "features": str(features),
                    "outcomes": str(outcomes),
                })

            with self.assertRaisesRegex(ValueError, "final manifest session"):
                analyze(manifest, min_prior=3, permutations=10,
                        evaluation_session="s1")


if __name__ == "__main__":
    unittest.main()
