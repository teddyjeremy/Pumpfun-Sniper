import unittest

from analysis.run13_multitime_entry_context_audit import (
    final_transaction_states,
    replay_entry,
    snapshot_features,
)


class Run13MultitimeEntryContextTests(unittest.TestCase):
    def test_final_transaction_state_keeps_last_same_signature_event(self):
        chain = [
            {"signature": "a", "elapsed_ms": 1, "post": (10, 100)},
            {"signature": "b", "elapsed_ms": 2, "post": (11, 99)},
            {"signature": "a", "elapsed_ms": 3, "post": (12, 98)},
            {"signature": None, "elapsed_ms": 4, "post": (13, 97)},
        ]
        result = final_transaction_states(chain)
        self.assertEqual([row["post"] for row in result],
                         [(11, 99), (12, 98), (13, 97)])

    def test_snapshot_features_exclude_both_creator_roles(self):
        launch = {"creator_arg": "launch-creator"}
        chain = [
            {"elapsed_ms": 100, "slot": 1, "pre": (30, 1000),
             "post": (30, 1000), "is_buy": True, "sol": 1.0,
             "user": "launch-creator", "creator": "launch-creator"},
            {"elapsed_ms": 200, "slot": 2, "pre": (30, 1000),
             "post": (31, 990), "is_buy": True, "sol": 1.0,
             "user": "external-a", "creator": "launch-creator"},
            {"elapsed_ms": 300, "slot": 3, "pre": (31, 990),
             "post": (32, 980), "is_buy": True, "sol": 2.0,
             "user": "external-b", "creator": "mutable-creator"},
        ]
        result = snapshot_features(chain, chain, launch, 500)
        self.assertEqual(result["unique_buyers"], 2)
        self.assertAlmostEqual(result["buy_sol"], 3.0)
        self.assertAlmostEqual(result["net_buy_depth"], 0.1)

    def test_replay_does_not_force_time_exit_before_60_seconds(self):
        entry = {
            "post": (30_000_000_000, 1_000_000),
            "fee_basis_points": 0,
            "creator_fee_basis_points": 0,
            "transaction_fee_lamports": 0,
            "slot": 10,
            "elapsed_ms": 1000,
        }
        early_mark = {
            "post": (30_000_000_000, 1_000_000),
            "fee_basis_points": 0,
            "creator_fee_basis_points": 0,
            "transaction_fee_lamports": 0,
            "slot": 11,
            "elapsed_ms": 2000,
        }
        result = replay_entry([entry, early_mark], entry, 1000)
        self.assertEqual(result["status"], "unresolved")
        self.assertEqual(result["reason"], "no_time_exit_state_within_60s")

    def test_replay_time_exit_uses_first_observed_mark_at_or_after_deadline(self):
        entry = {
            "post": (30_000_000_000, 1_000_000),
            "fee_basis_points": 0,
            "creator_fee_basis_points": 0,
            "transaction_fee_lamports": 0,
            "slot": 10,
            "elapsed_ms": 1000,
        }
        deadline_mark = {
            "post": (30_000_000_000, 1_000_000),
            "fee_basis_points": 0,
            "creator_fee_basis_points": 0,
            "transaction_fee_lamports": 0,
            "slot": 11,
            "elapsed_ms": 62_000,
        }
        result = replay_entry([entry, deadline_mark], entry, 1000)
        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["exit"], "TIME")
        self.assertEqual(result["exit_ms"], 62_000)

    def test_replay_entry_uses_first_threshold_crossing(self):
        entry = {
            "post": (30_000_000_000, 1_000_000),
            "fee_basis_points": 0,
            "creator_fee_basis_points": 0,
            "transaction_fee_lamports": 0,
            "slot": 10,
            "elapsed_ms": 1000,
        }
        future = {
            "post": (40_000_000_000, 1_000_000),
            "fee_basis_points": 0,
            "creator_fee_basis_points": 0,
            "transaction_fee_lamports": 0,
            "slot": 11,
            "elapsed_ms": 1200,
        }
        result = replay_entry([entry, future], entry, 1000)
        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["exit"], "TP")


if __name__ == "__main__":
    unittest.main()
