import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "transaction-fee-estimator.py"
spec = importlib.util.spec_from_file_location("transaction_fee_estimator", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TransactionFeeEstimatorTests(unittest.TestCase):
    def test_repeated_trade_events_count_one_signature_once(self):
        rows = [
            {"signature": "a", "slot": 10, "transaction_fee_lamports": 500},
            {"signature": "a", "slot": 10, "transaction_fee_lamports": 500},
            {"signature": "b", "slot": 11, "transaction_fee_lamports": 700},
        ]
        records, coverage = mod.build_fee_index(rows)
        self.assertEqual(len(records), 2)
        self.assertEqual(coverage["unique_signatures_with_fee"], 2)

    def test_conflicting_fee_or_slot_invalidates_signature(self):
        rows = [
            {"signature": "a", "slot": 10, "transaction_fee_lamports": 500},
            {"signature": "a", "slot": 10, "transaction_fee_lamports": 600},
            {"signature": "b", "slot": 11, "transaction_fee_lamports": 700},
            {"signature": "b", "slot": 12, "transaction_fee_lamports": 700},
        ]
        records, coverage = mod.build_fee_index(rows)
        self.assertEqual(records, {})
        self.assertEqual(coverage["conflicting_signatures"], 2)

    def test_same_slot_and_future_signatures_are_excluded(self):
        records = {
            "old": {"slot": 4, "fee_lamports": 100},
            "same": {"slot": 5, "fee_lamports": 900},
            "future": {"slot": 6, "fee_lamports": 1000},
        }
        result = mod.estimate_prior_slot_fee(records, 5, minimum_samples=1, percentile=90)
        self.assertEqual(result["fee_lamports"], 100)
        self.assertEqual(result["sample_count"], 1)

    def test_insufficient_prior_samples_returns_none(self):
        records = {"a": {"slot": 1, "fee_lamports": 100}}
        result = mod.estimate_prior_slot_fee(records, 2, minimum_samples=2)
        self.assertIsNone(result["fee_lamports"])
        self.assertEqual(result["reason"], "insufficient_prior_slot_fee_samples")

    def test_lookback_uses_latest_distinct_prior_slots(self):
        records = {
            "a": {"slot": 1, "fee_lamports": 100},
            "b": {"slot": 2, "fee_lamports": 200},
            "c": {"slot": 3, "fee_lamports": 300},
            "d": {"slot": 3, "fee_lamports": 400},
        }
        result = mod.estimate_prior_slot_fee(records, 4, lookback_slots=2,
                                             minimum_samples=1, percentile=50)
        self.assertEqual(result["slots_used"], 2)
        self.assertEqual(result["sample_count"], 3)
        self.assertEqual(result["fee_lamports"], 300)

    def test_nearest_rank_percentiles(self):
        records = {str(i): {"slot": i, "fee_lamports": fee}
                   for i, fee in enumerate([100, 200, 300, 400, 500], start=1)}
        p50 = mod.estimate_prior_slot_fee(records, 6, minimum_samples=5, percentile=50)
        p90 = mod.estimate_prior_slot_fee(records, 6, minimum_samples=5, percentile=90)
        self.assertEqual(p50["fee_lamports"], 300)
        self.assertEqual(p90["fee_lamports"], 500)

    def test_exact_event_fee_preferred_and_deduplicated(self):
        rows = [{"signature": "sig", "slot": 10, "transaction_fee_lamports": 777}]
        records, _ = mod.build_fee_index(rows)
        result = mod.fee_for_event(
            {"signature": "sig", "slot": 10}, records, minimum_samples=5)
        self.assertEqual(result["fee_lamports"], 777)
        self.assertEqual(result["source"], "exact_signature")

    def test_fallback_is_strictly_prior_and_p90(self):
        records = {str(i): {"slot": i, "fee_lamports": fee}
                   for i, fee in enumerate([100, 200, 300, 400, 500], start=1)}
        result = mod.fee_for_event(
            {"signature": "unknown", "slot": 6}, records,
            minimum_samples=5, percentile=90)
        self.assertEqual(result["fee_lamports"], 500)
        self.assertEqual(result["source"], "prior_slot_p90")

    def test_round_trip_net_pct_charges_entry_and_exit_fees_separately(self):
        result = mod.round_trip_net_pct(1_100_000, 1_000_000, 20_000, 30_000)
        self.assertAlmostEqual(result, 5.0)

    def test_round_trip_fee_share_uses_distinct_entry_and_exit_fees(self):
        result = mod.round_trip_fee_share_pct(1_000_000, 20_000, 30_000)
        self.assertAlmostEqual(result, 5.0)

    def test_round_trip_accounting_rejects_zero_stake_and_negative_fees(self):
        with self.assertRaises(ValueError):
            mod.round_trip_net_pct(100, 0, 1, 1)
        with self.assertRaises(ValueError):
            mod.round_trip_fee_share_pct(100, 1, -1)


if __name__ == "__main__":
    unittest.main()
