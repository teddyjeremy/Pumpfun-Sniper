import unittest

from analysis.dynamic_strategy_wallet_source_adapter import (
    classify_source_wallet_intelligence,
    validate_source_wallet_context,
)


def source_context():
    return {
        "schema_version": "pumpfun-wallet-asof-context-v1",
        "decision_id": "d1",
        "mint": "mint1",
        "as_of_slot": 99,
        "status": "pass",
        "history_basis": "strictly_lower_slot_only",
        "same_slot_activity": "excluded_order_ambiguous",
        "external_wallet_count": 10,
        "indexed_external_wallet_count": 8,
        "wallet_prior_history_coverage": 0.5,
        "wallet_prior_other_mint_history_coverage": 0.25,
        "share_prior_multi_other_mint_among_history_wallets": 0.4,
        "share_prior_other_mint_sell_heavy_among_cross_mint_history_wallets": 0.2,
        "share_prior_other_mint_creator_role_among_cross_mint_history_wallets": 0.1,
        "top_indexed_wallet_prior_other_mint_volume_share": 0.7,
        "launch_creator_prior_launch_count": 2,
        "launch_creator_prior_other_mint_trade_events": 4,
    }


class WalletSourceAdapterTests(unittest.TestCase):
    def test_valid_source_context_emits_source_native_diagnostics(self):
        context = source_context()
        result = classify_source_wallet_intelligence(
            context, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["creator_history"]["prior_launches"], "observed")
        self.assertEqual(result["creator_history"]["prior_other_mint_activity"], "observed")
        self.assertEqual(
            result["external_wallet_behaviour"]["sell_heavy_share_among_cross_mint_history_wallets"],
            0.2)
        self.assertIn("known_sniper_buy_share", result["unavailable_contract_features"])

    def test_null_history_stays_unknown_not_zero(self):
        context = source_context()
        context["launch_creator_prior_launch_count"] = None
        result = classify_source_wallet_intelligence(
            context, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertEqual(result["creator_history"]["prior_launches"], "unknown")
        self.assertIsNone(result["creator_history"]["prior_launch_count"])

    def test_future_slot_is_rejected(self):
        context = source_context()
        context["as_of_slot"] = 101
        errors = validate_source_wallet_context(
            context, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertIn("wallet_source_slot_invalid", errors)

    def test_same_slot_policy_is_mandatory(self):
        context = source_context()
        context["same_slot_activity"] = "included"
        errors = validate_source_wallet_context(
            context, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertIn("wallet_source_same_slot_policy_unverified", errors)

    def test_mismatched_decision_or_mint_is_rejected(self):
        context = source_context()
        errors = validate_source_wallet_context(
            context, decision_id="d2", mint="other", decision_slot=100)
        self.assertIn("wallet_source_decision_id_mismatch", errors)
        self.assertIn("wallet_source_mint_mismatch", errors)

    def test_invalid_ratio_is_rejected(self):
        context = source_context()
        context["wallet_prior_history_coverage"] = 1.2
        errors = validate_source_wallet_context(
            context, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertIn(
            "wallet_source_ratio_invalid:wallet_prior_history_coverage", errors)

    def test_missing_fields_are_not_filled_from_similar_names(self):
        context = source_context()
        result = classify_source_wallet_intelligence(
            context, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertEqual(
            result["external_wallet_behaviour"]["top_indexed_wallet_other_mint_volume_share"],
            0.7)
        self.assertIn("creator_sell_pressure_ratio", result["unavailable_contract_features"])
        self.assertNotIn("known_sniper_buy_share", result["external_wallet_behaviour"])


if __name__ == "__main__":
    unittest.main()
