import unittest

from analysis.dynamic_strategy_fee_environment_diagnostics import (
    build_fee_environment_index, build_fee_environment_slot_index,
    classify_prior_fee_environment,
)


class FeeEnvironmentDiagnosticsTests(unittest.TestCase):
    def test_index_deduplicates_repeated_rows_and_excludes_conflicts(self):
        records, summary = build_fee_environment_index([
            {"signature": "a", "slot": 10, "transaction_fee_lamports": 100},
            {"signature": "a", "slot": 10, "transaction_fee_lamports": 100},
            {"signature": "b", "slot": 11, "transaction_fee_lamports": 200},
            {"signature": "b", "slot": 11, "transaction_fee_lamports": 201},
        ])
        self.assertEqual(records, {"a": {"slot": 10, "fee_lamports": 100}})
        self.assertEqual(summary["unique_signatures_with_valid_fee"], 1)
        self.assertEqual(summary["signatures_with_conflicting_fee_or_slot"], 1)

    def test_prior_window_excludes_same_and_future_slots(self):
        records = {
            "a": {"slot": 1, "fee_lamports": 100},
            "b": {"slot": 2, "fee_lamports": 200},
            "c": {"slot": 3, "fee_lamports": 300},
            "d": {"slot": 4, "fee_lamports": 400},
            "e": {"slot": 5, "fee_lamports": 500},
            "same": {"slot": 100, "fee_lamports": 9000},
            "future": {"slot": 101, "fee_lamports": 10000},
        }
        result = classify_prior_fee_environment(
            {"as_of_slot": 100, "stake_lamports": 1_000_000}, records)
        self.assertEqual(result["status"], "prior_fee_environment_available")
        self.assertEqual(result["prior_fee_sample_count"], 5)
        self.assertEqual(result["prior_transaction_fee_p50_lamports"], 300)
        self.assertEqual(result["prior_transaction_fee_p90_lamports"], 500)
        self.assertAlmostEqual(
            result["round_trip_p90_fee_share_bps_at_decision_stake"], 10.0)
        self.assertFalse(result["strategy_order_fee_estimate"])
        self.assertFalse(result["execution_cost_evidence_complete"])
        self.assertFalse(result["entry_authorization"])

    def test_prebuilt_slot_index_matches_reference_and_excludes_same_future_slots(self):
        records = {
            "a": {"slot": 1, "fee_lamports": 100},
            "b": {"slot": 2, "fee_lamports": 200},
            "c": {"slot": 3, "fee_lamports": 300},
            "d": {"slot": 4, "fee_lamports": 400},
            "e": {"slot": 5, "fee_lamports": 500},
            "same": {"slot": 100, "fee_lamports": 9000},
            "future": {"slot": 101, "fee_lamports": 10000},
        }
        decision = {"as_of_slot": 100, "stake_lamports": 1_000_000}
        reference = classify_prior_fee_environment(decision, records)
        indexed = classify_prior_fee_environment(
            decision, records, slot_index=build_fee_environment_slot_index(records))
        self.assertEqual(indexed, reference)
        self.assertEqual(indexed["prior_fee_sample_count"], 5)
        self.assertEqual(indexed["prior_transaction_fee_p90_lamports"], 500)

    def test_insufficient_prior_samples_abstain(self):
        result = classify_prior_fee_environment(
            {"as_of_slot": 2, "stake_lamports": 1_000_000},
            {"a": {"slot": 1, "fee_lamports": 100}})
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["reason_codes"],
                         ["insufficient_prior_slot_fee_samples"])

    def test_invalid_decision_stake_abstains(self):
        result = classify_prior_fee_environment(
            {"as_of_slot": 100, "stake_lamports": 0}, {})
        self.assertEqual(result["reason_codes"],
                         ["decision_stake_missing_or_invalid"])


if __name__ == "__main__":
    unittest.main()
