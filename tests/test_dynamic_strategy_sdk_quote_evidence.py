import unittest

from analysis.dynamic_strategy_sdk_quote_evidence import (
    SOL_MINT, NATIVE_SOL_MINT, SCHEMA_VERSION, validate_sdk_curve_quote,
)


class PumpSdkQuoteEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.context = {
            "mint": "Mint111",
            "quote_mint": SOL_MINT,
            "snapshot_slot": 123,
            "snapshot_blockhash": "blockhash-123",
            "bonding_curve_state_sha256": "a" * 64,
        }
        self.evidence = {
            "schema_version": SCHEMA_VERSION,
            "provider_id": "@pump-fun/pump-sdk",
            "provider_version": "4.1.0",
            "quote_id": "quote-1",
            "mint": "Mint111",
            "quote_mint": SOL_MINT,
            "venue": "pump_bonding_curve",
            "quote_kind": "buy_exact_quote_in_v2",
            "snapshot_slot": 123,
            "snapshot_blockhash": "blockhash-123",
            "bonding_curve_state_sha256": "a" * 64,
            "input_amount": 100000000,
            "output_amount": 500000000,
            "minimum_output_amount": 490000000,
            "slippage_bps": 200,
            "fee_components_quote_units": {
                "protocol": 950000, "creator": 300000,
                "lp": 0, "block0": 0,
            },
            "total_fee_quote_units": 1250000,
            "curve_complete": False,
            "crosses_completion": False,
        }

    def test_valid_quote_is_only_structural_pass(self):
        result = validate_sdk_curve_quote(self.evidence, expected_context=self.context)
        self.assertEqual(result["status"], "pass")
        self.assertFalse(result["execution_cost_evidence_complete"])
        self.assertFalse(result["strategy_authorization"])

    def test_rejects_other_quote_mint(self):
        self.evidence["quote_mint"] = "USDC"
        result = validate_sdk_curve_quote(self.evidence, expected_context=self.context)
        self.assertEqual(result["reason"], "quote_asset_not_native_sol")

    def test_accepts_native_sol_system_program_quote_mint(self):
        self.context["quote_mint"] = NATIVE_SOL_MINT
        self.evidence["quote_mint"] = NATIVE_SOL_MINT
        result = validate_sdk_curve_quote(self.evidence, expected_context=self.context)
        self.assertEqual(result["status"], "pass")
        self.assertFalse(result["strategy_authorization"])

    def test_rejects_future_or_wrong_snapshot(self):
        self.evidence["snapshot_slot"] = 124
        result = validate_sdk_curve_quote(self.evidence, expected_context=self.context)
        self.assertEqual(result["reason"], "quote_snapshot_slot_mismatch")

    def test_rejects_fee_sum_mismatch(self):
        self.evidence["total_fee_quote_units"] += 1
        result = validate_sdk_curve_quote(self.evidence, expected_context=self.context)
        self.assertEqual(result["reason"], "quote_fee_total_mismatch")

    def test_rejects_synthetic_completion(self):
        self.evidence["crosses_completion"] = True
        result = validate_sdk_curve_quote(self.evidence, expected_context=self.context)
        self.assertEqual(result["reason"], "synthetic_migration_or_completion_unsupported")

    def test_rejects_unpinned_state(self):
        self.evidence["bonding_curve_state_sha256"] = "b" * 64
        result = validate_sdk_curve_quote(self.evidence, expected_context=self.context)
        self.assertEqual(result["reason"], "quote_state_hash_mismatch")


if __name__ == "__main__":
    unittest.main()
