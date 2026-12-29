import unittest

from analysis.dynamic_strategy_market_snapshot import (
    MARKET_STATE_SCHEMA, SOL_MINT, _REQUIRED, _SOL_ONLY,
    validate_market_state_snapshot, screen_candidate,
)


class DynamicStrategyMarketSnapshotTests(unittest.TestCase):
    def snapshot(self, **overrides):
        features = {
            "market_cap_usd": 7500.0,
            "volume_since_launch_usd": 1500.0,
            "volume_last_30s_usd": 300.0,
            "quote_reserve_raw": "10000000000",
            "token_reserve_raw": "100000000000",
            "external_net_sol_flow_lamports": 200000000,
            "recent_5_external_net_sol_flow_lamports": -100000000,
            "creator_net_sell_lamports": -50000000,
            "normalized_external_net_sol_flow": 0.02,
            "normalized_recent_5_net_flow": -0.01,
            "recent_5_buy_count": 3,
            "recent_5_sell_count": 2,
            "unique_external_buyers": 5,
            "top_buyer_share": 0.3,
            "curve_progress": 0.2,
            "price_change_30s": 0.1,
            "realized_volatility_30s": 0.2,
        }
        row = {
            "schema_version": MARKET_STATE_SCHEMA,
            "mint": "mint1", "launch_time_ms": 4000,
            "as_of_ms": 5000, "as_of_slot": 100,
            "quote_asset_mint": SOL_MINT, "quote_asset_decimals": 9,
            "source_manifest_sha256": "a" * 64,
            "usd_conversion_source": "point-in-time-price-index",
            "usd_conversion_as_of_ms": 4990,
            "features": features,
            "coverage": {key: "complete" for key in _REQUIRED},
        }
        row.update(overrides)
        return row

    def test_valid_snapshot_passes_and_screen_only_returns_candidate(self):
        row = self.snapshot()
        self.assertEqual(validate_market_state_snapshot(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100), [])
        result = screen_candidate(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0)
        self.assertEqual(result["action"], "candidate")
        self.assertEqual(result["details"]["launch_age_ms"], 1000)

    def test_candidate_screen_rejects_launch_older_than_five_minutes(self):
        row = self.snapshot(launch_time_ms=1000, as_of_ms=400000,
                             usd_conversion_as_of_ms=399990)
        result = screen_candidate(
            row, mint="mint1", decision_as_of_ms=400000, observed_slot=100,
            minimum_volume_usd=1000.0)
        self.assertEqual(result["action"], "reject")
        self.assertIn("launch_older_than_entry_window", result["reason_codes"])

    def test_market_cap_and_volume_are_selective_monitor_gates(self):
        row = self.snapshot()
        row["features"]["market_cap_usd"] = 12000.0
        result = screen_candidate(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0)
        self.assertEqual(result["action"], "monitor")
        row = self.snapshot()
        row["features"]["volume_since_launch_usd"] = 100.0
        result = screen_candidate(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0)
        self.assertEqual(result["action"], "monitor")

    def test_incomplete_market_cap_or_volume_abstains(self):
        row = self.snapshot()
        row["coverage"]["market_cap_usd"] = "unknown"
        row["features"]["market_cap_usd"] = None
        result = screen_candidate(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0)
        self.assertEqual(result["action"], "abstain")

    def test_future_market_snapshot_or_slot_is_rejected(self):
        row = self.snapshot(as_of_ms=5001)
        errors = validate_market_state_snapshot(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100)
        self.assertIn("market_state_not_current_as_of", errors)
        row = self.snapshot(as_of_slot=101)
        errors = validate_market_state_snapshot(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100)
        self.assertIn("market_state_slot_after_decision", errors)

    def test_non_sol_quote_cannot_populate_sol_denominated_features(self):
        row = self.snapshot(quote_asset_mint="USDC-mint", quote_asset_decimals=6)
        errors = validate_market_state_snapshot(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100)
        self.assertTrue(any(x.startswith("non_sol_quote_cannot_populate_sol_feature:")
                            for x in errors))
        for name in _SOL_ONLY:
            row["coverage"][name] = "unknown"
            row["features"][name] = None
        self.assertEqual(validate_market_state_snapshot(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100), [])

    def test_raw_reserve_amounts_preserve_integer_precision(self):
        row = self.snapshot()
        row["features"]["quote_reserve_raw"] = 1.0
        errors = validate_market_state_snapshot(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100)
        self.assertIn("market_feature_raw_amount_invalid:quote_reserve_raw", errors)

    def test_raw_reserve_amount_rejects_u64_overflow_without_parsing_huge_int(self):
        row = self.snapshot()
        row["features"]["token_reserve_raw"] = "9" * 5000
        errors = validate_market_state_snapshot(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100)
        self.assertIn("market_feature_raw_amount_invalid:token_reserve_raw", errors)

    def test_unknown_features_must_be_null_not_zero(self):
        row = self.snapshot()
        row["coverage"]["top_buyer_share"] = "unknown"
        row["features"]["top_buyer_share"] = 0.0
        errors = validate_market_state_snapshot(
            row, mint="mint1", decision_as_of_ms=5000, observed_slot=100)
        self.assertIn("unverified_market_feature_must_be_null:top_buyer_share", errors)


if __name__ == "__main__":
    unittest.main()
