import json
import tempfile
import unittest
from pathlib import Path

from analysis.dynamic_walkforward import run_walkforward


class DynamicWalkForwardTests(unittest.TestCase):
    def write_jsonl(self, path, rows):
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def test_launch_order_uses_collector_timestamp_not_file_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launches = root / "launches.jsonl"
            features = root / "features.jsonl"
            self.write_jsonl(launches, [
                {"mint": "later", "notification_received_at": "2026-12-24T10:00:02Z",
                 "eligible_for_session_cohort": True, "mayhem_mode": False},
                {"mint": "earlier", "notification_received_at": "2026-12-24T10:00:01Z",
                 "eligible_for_session_cohort": True, "mayhem_mode": False},
            ])
            self.write_jsonl(features, [
                {"mint": "later", "snapshot_ms": 2000, "features": {"net_buy_depth": 2.0}},
                {"mint": "earlier", "snapshot_ms": 2000, "features": {"net_buy_depth": 1.0}},
            ])
            result = run_walkforward([{
                "session_id": "s1", "launches": str(launches), "features": str(features)
            }])
            self.assertEqual([p["mint"] for p in result["predictions"]], ["earlier", "later"])

    def test_current_launch_does_not_update_its_own_normalizer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launches = root / "launches.jsonl"
            features = root / "features.jsonl"
            self.write_jsonl(launches, [
                {"mint": "a", "notification_received_at": "2026-12-24T10:00:01Z",
                 "eligible_for_session_cohort": True, "mayhem_mode": False},
                {"mint": "b", "notification_received_at": "2026-12-24T10:00:02Z",
                 "eligible_for_session_cohort": True, "mayhem_mode": False},
            ])
            self.write_jsonl(features, [
                {"mint": "a", "snapshot_ms": 1000, "features": {"net_buy_depth": 1.0}},
                {"mint": "a", "snapshot_ms": 2000, "features": {"net_buy_depth": 9.0}},
                {"mint": "b", "snapshot_ms": 1000, "features": {"net_buy_depth": 2.0}},
                {"mint": "b", "snapshot_ms": 2000, "features": {"net_buy_depth": 3.0}},
            ])
            result = run_walkforward([{
                "session_id": "s1", "launches": str(launches), "features": str(features)
            }], min_local=3)
            a_rows = [p for p in result["predictions"] if p["mint"] == "a"]
            b_rows = [p for p in result["predictions"] if p["mint"] == "b"]
            self.assertEqual(a_rows[0]["normalizer_state_before_launch"]["net_buy_depth"]["local_n"], 0)
            self.assertIsNone(a_rows[1]["normalizer_state_before_launch"])
            self.assertEqual(a_rows[1]["normalized_features"]["net_buy_depth"], 4.0)
            self.assertEqual(b_rows[0]["normalizer_state_before_launch"]["net_buy_depth"]["local_n"], 1)
            self.assertIsNone(b_rows[1]["normalizer_state_before_launch"])
            self.assertEqual(b_rows[1]["normalized_features"]["net_buy_depth"], 3.0)


    def test_wallet_recurrence_carries_across_sessions_without_self_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sessions = []
            for sid, mint, stamp, fingerprints in [
                ("older", "a", "2026-12-24T10:00:01Z", ["wallet-A"]),
                ("newer", "b", "2026-12-24T11:00:01Z", ["wallet-A", "wallet-B"]),
            ]:
                launches = root / f"{sid}-launches.jsonl"
                features = root / f"{sid}-features.jsonl"
                self.write_jsonl(launches, [{
                    "mint": mint, "notification_received_at": stamp,
                    "eligible_for_session_cohort": True, "mayhem_mode": False,
                }])
                self.write_jsonl(features, [{
                    "mint": mint, "snapshot_ms": 2000,
                    "features": {"wallet_recurrence": 0.0, "net_buy_depth": 0.1},
                    "wallet_fingerprints": fingerprints,
                }])
                sessions.append({
                    "session_id": sid, "launches": str(launches),
                    "features": str(features),
                })
            result = run_walkforward(sessions, min_local=3)
            older = next(p for p in result["predictions"] if p["mint"] == "a")
            newer = next(p for p in result["predictions"] if p["mint"] == "b")
            self.assertEqual(older["normalized_features"]["wallet_recurrence"], 0.0)
            self.assertEqual(newer["normalized_features"]["wallet_recurrence"], 1.0)

    def test_ineligible_and_mayhem_launches_are_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launches = root / "launches.jsonl"
            features = root / "features.jsonl"
            self.write_jsonl(launches, [
                {"mint": "ok", "notification_received_at": "2026-12-24T10:00:01Z",
                 "eligible_for_session_cohort": True, "mayhem_mode": False},
                {"mint": "tail", "notification_received_at": "2026-12-24T10:00:02Z",
                 "eligible_for_session_cohort": False, "mayhem_mode": False},
                {"mint": "mayhem", "notification_received_at": "2026-12-24T10:00:03Z",
                 "eligible_for_session_cohort": True, "mayhem_mode": True},
            ])
            self.write_jsonl(features, [
                {"mint": "ok", "snapshot_ms": 2000, "features": {"net_buy_depth": 1.0}},
                {"mint": "tail", "snapshot_ms": 2000, "features": {"net_buy_depth": 1.0}},
                {"mint": "mayhem", "snapshot_ms": 2000, "features": {"net_buy_depth": 1.0}},
            ])
            result = run_walkforward([{
                "session_id": "s1", "launches": str(launches), "features": str(features)
            }])
            self.assertEqual({p["mint"] for p in result["predictions"]}, {"ok"})


if __name__ == "__main__":
    unittest.main()
