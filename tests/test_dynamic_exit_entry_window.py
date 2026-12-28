import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "dynamic-exit-replay.py"
spec = importlib.util.spec_from_file_location("dynamic_exit_replay_entry_window", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class DynamicExitEntryWindowTests(unittest.TestCase):

    def test_default_window_preserves_original_two_to_ten_second_bounds(self):
        rows = [
            {"_external": True, "is_buy": True, "_ms": 1999, "_slot": 12, "_line": 1},
            {"_external": True, "is_buy": True, "_ms": 2001, "_slot": 12, "_line": 2},
            {"_external": True, "is_buy": True, "_ms": 9999, "_slot": 12, "_line": 3},
            {"_external": True, "is_buy": True, "_ms": 10000, "_slot": 12, "_line": 4},
        ]
        result = mod.eligible_entry_candidates(rows, screen_slot=10)
        self.assertEqual([row["_line"] for row in result], [2, 3])

    def test_late_entry_window_is_strictly_after_ten_seconds_and_before_five_minutes(self):
        rows = [
            {"_external": True, "is_buy": True, "_ms": 9999, "_slot": 20, "_line": 1},
            {"_external": True, "is_buy": True, "_ms": 10000, "_slot": 20, "_line": 2},
            {"_external": True, "is_buy": True, "_ms": 10001, "_slot": 20, "_line": 3},
            {"_external": True, "is_buy": True, "_ms": 299999, "_slot": 20, "_line": 4},
            {"_external": True, "is_buy": True, "_ms": 300000, "_slot": 20, "_line": 5},
        ]
        result = mod.eligible_entry_candidates(
            rows, screen_slot=10, entry_min_ms=10_000, entry_max_ms=300_000
        )
        self.assertEqual([row["_line"] for row in result], [3, 4])

    def test_late_entry_window_still_requires_external_buy_and_two_slot_wait(self):
        rows = [
            {"_external": False, "is_buy": True, "_ms": 20000, "_slot": 20, "_line": 1},
            {"_external": True, "is_buy": False, "_ms": 21000, "_slot": 20, "_line": 2},
            {"_external": True, "is_buy": True, "_ms": 22000, "_slot": 11, "_line": 3},
            {"_external": True, "is_buy": True, "_ms": 23000, "_slot": 12, "_line": 4},
        ]
        result = mod.eligible_entry_candidates(
            rows, screen_slot=10, entry_min_ms=10_000, entry_max_ms=300_000
        )
        self.assertEqual([row["_line"] for row in result], [4])

    def test_prior_slot_p90_ignores_current_traders_exact_priority_fee(self):
        records = {
            f"prior-{slot}": {"slot": slot, "fee_lamports": 10_000}
            for slot in range(1, 11)
        }
        records["current-trader"] = {
            "slot": 11, "fee_lamports": 1_611_005_000
        }
        event = {"slot": 11, "signature": "current-trader"}
        estimate = mod.hypothetical_network_fee_observation(
            event, records, "prior_slot_p90"
        )
        exact_observation = mod.hypothetical_network_fee_observation(
            event, records, "transaction"
        )
        self.assertEqual(estimate["fee_lamports"], 10_000)
        self.assertEqual(estimate["source"], "prior_slot_p90")
        self.assertEqual(exact_observation["fee_lamports"], 1_611_005_000)
        fill_estimate = mod.hypothetical_network_fee_observation(
            {"slot": 12, "signature": "next-fill"}, records, "prior_slot_p90"
        )
        self.assertEqual(fill_estimate["fee_lamports"], 10_000)
        p50_cache = mod.build_prior_slot_fee_cache(records, [11, 12], percentile=50)
        p50 = mod.hypothetical_network_fee_observation(
            {"slot": 11, "signature": "current-trader"},
            records, "prior_slot_p50", p50_cache
        )
        self.assertEqual(p50["fee_lamports"], 10_000)
        self.assertEqual(p50["source"], "prior_slot_p50")

    def test_cached_prior_slot_p90_matches_causal_estimator_and_ignores_same_slot(self):
        records = {
            f"prior-{slot}": {"slot": slot, "fee_lamports": 10_000}
            for slot in range(1, 11)
        }
        records["current-trader"] = {"slot": 11, "fee_lamports": 1_611_005_000}
        cache = mod.build_prior_slot_fee_cache(records, [11, 12])
        expected_11 = mod.FEE_ESTIMATOR.estimate_prior_slot_fee(records, 11, percentile=90)
        expected_12 = mod.FEE_ESTIMATOR.estimate_prior_slot_fee(records, 12, percentile=90)
        self.assertEqual(cache[11]["fee_lamports"], expected_11["fee_lamports"])
        self.assertEqual(cache[12]["fee_lamports"], expected_12["fee_lamports"])
        self.assertEqual(cache[11]["fee_lamports"], 10_000)
        self.assertEqual(cache[12]["fee_lamports"], 10_000)
        observation = mod.hypothetical_network_fee_observation(
            {"slot": 11, "signature": "current-trader"},
            records, "prior_slot_p90", cache
        )
        self.assertEqual(observation["fee_lamports"], 10_000)

    def test_invalid_entry_window_is_rejected(self):
        with self.assertRaises(ValueError):
            mod.eligible_entry_candidates([], 10, 300_000, 10_000)
        with self.assertRaises(ValueError):
            mod.eligible_entry_candidates([], 10, -1, 10_000)


if __name__ == "__main__":
    unittest.main()
