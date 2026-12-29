import unittest

from analysis.dynamic_strategy_market_source_adapter import (
    classify_source_market_diagnostics,
    validate_source_market_decision,
)


def source_decision():
    return {
        "schema_version": "pumpfun-chain-paired-example-v1",
        "feature_schema_version": 1,
        "decision_id": "d1",
        "mint": "mint1",
        "as_of_slot": 99,
        "feature_basis": "exact_linear_reserve_chain_order",
        "entry_state_post_reserves": [10_000_000_000, 1_000_000_000],
        "features": {
            "external_buy_sol": 1.5,
            "external_sell_sol": 0.4,
            "external_net_sol": 1.1,
            "recent_5_event_external_net_sol": 0.3,
            "recent_5_event_external_buy_count": 3,
            "recent_5_event_external_sell_count": 2,
            "recent_5_event_external_count": 5,
            "unique_external_buyers": 4,
            "top_buyer_share": 0.6,
            "launch_creator_net_sell_sol": 0.1,
            "reserve_spot_price_change": 0.25,
            "chain_events_seen": 8,
        },
    }


class MarketSourceAdapterTests(unittest.TestCase):
    def test_valid_source_emits_native_units_and_time_basis(self):
        result = classify_source_market_diagnostics(
            source_decision(), decision_id="d1", mint="mint1", decision_slot=100)
        self.assertEqual(result["status"], "available")
        self.assertEqual(result["observed"]["recent_five_external_buy_count"], 3)
        self.assertEqual(result["observed"]["post_event_virtual_sol_reserves_lamports"],
                         10_000_000_000)
        self.assertIn("market_cap_usd", result["unavailable_contract_features"])
        self.assertIn("price_change_30s", result["unavailable_contract_features"])

    def test_cumulative_flow_is_not_renamed_as_short_window_flow(self):
        result = classify_source_market_diagnostics(
            source_decision(), decision_id="d1", mint="mint1", decision_slot=100)
        self.assertIn("external_net_sol_cumulative", result["observed"])
        self.assertNotIn("normalized_external_net_sol_flow", result["observed"])

    def test_future_slot_and_identity_mismatch_are_rejected(self):
        row = source_decision()
        row["as_of_slot"] = 101
        errors = validate_source_market_decision(
            row, decision_id="other", mint="other-mint", decision_slot=100)
        self.assertIn("market_source_slot_invalid", errors)
        self.assertIn("market_source_decision_id_mismatch", errors)
        self.assertIn("market_source_mint_mismatch", errors)

    def test_unverified_feature_basis_is_rejected(self):
        row = source_decision()
        row["feature_basis"] = "receipt_time_order"
        errors = validate_source_market_decision(
            row, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertIn("market_source_feature_basis_unverified", errors)

    def test_invalid_units_and_nonfinite_values_are_rejected(self):
        row = source_decision()
        row["features"]["external_buy_sol"] = -1
        row["features"]["top_buyer_share"] = float("nan")
        row["entry_state_post_reserves"][0] = 2**64
        errors = validate_source_market_decision(
            row, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertIn("market_source_sol_amount_invalid:external_buy_sol", errors)
        self.assertIn("market_source_ratio_invalid:top_buyer_share", errors)
        self.assertIn("market_source_virtual_reserves_invalid", errors)

    def test_missing_optional_measurement_remains_null(self):
        row = source_decision()
        row["features"]["reserve_spot_price_change"] = None
        result = classify_source_market_diagnostics(
            row, decision_id="d1", mint="mint1", decision_slot=100)
        self.assertIsNone(
            result["observed"]["reserve_spot_price_change_since_chain_start"])


if __name__ == "__main__":
    unittest.main()
