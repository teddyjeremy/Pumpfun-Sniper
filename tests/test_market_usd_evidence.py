import unittest
from analysis.build_market_usd_evidence import validate_market_record


class MarketUsdEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.row={
            "mint":"MINT","observed_at":"2027-01-01T10:00:01Z","observed_slot":101,
            "market_cap_usd":7500,"volume_30s_usd":1200,
            "volume_window_seconds":30,"volume_unit":"USD",
            "supply_basis":"circulating_supply","sample_coverage":"complete",
            "price_source":"source-token-price","price_timestamp":"2027-01-01T10:00:01Z",
            "supply_source":"source-circulating-supply","supply_observed_at":"2027-01-01T10:00:00Z",
            "sol_usd_source":"source-sol-usd","sol_usd_timestamp":"2027-01-01T10:00:00Z",
            "volume_source":"event-level-usd-conversion",
            "volume_window_start":"2027-01-01T09:59:31Z",
            "volume_window_end":"2027-01-01T10:00:01Z",
            "volume_sample_count":12,"volume_expected_sample_count":12,
            "source_record_id":"source-row-1"
        }

    def test_complete_point_in_time_usd_evidence_passes(self):
        row,reason=validate_market_record(self.row)
        self.assertIsNone(reason)
        self.assertEqual(row["market_cap_usd"],7500.0)
        self.assertEqual(row["volume_unit"],"USD")
        self.assertEqual(row["schema_version"],"pumpfun-market-usd-evidence-v2")

    def test_native_sol_volume_is_not_accepted_as_usd(self):
        source={**self.row,"volume_30s_usd":None,"volume_last_30s_sol":1.5}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"point_in_time_volume_30s_usd_missing_or_invalid")

    def test_virtual_reserve_proxy_is_not_accepted_as_market_cap(self):
        source={**self.row,"market_cap_usd":None,"virtual_sol_reserves_lamports":"1000000000"}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"point_in_time_market_cap_usd_missing_or_invalid")

    def test_total_supply_is_not_circulating_supply(self):
        source={**self.row,"supply_basis":"total_supply"}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"circulating_supply_basis_unverified")

    def test_incomplete_volume_coverage_is_rejected(self):
        source={**self.row,"sample_coverage":"partial"}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"usd_volume_sample_coverage_incomplete")

    def test_missing_sol_usd_timestamp_is_rejected(self):
        source={**self.row,"sol_usd_timestamp":None}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"contemporaneous_sol_usd_timestamp_missing")

    def test_wrong_window_or_unit_is_rejected(self):
        source={**self.row,"volume_window_seconds":60}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"rolling_volume_window_or_unit_unverified")

    def test_stale_sol_usd_price_is_rejected(self):
        source={**self.row,"sol_usd_timestamp":"2027-01-01T09:59:55Z"}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"sol_usd_observation_stale_or_misaligned")

    def test_stale_token_price_is_rejected(self):
        source={**self.row,"price_timestamp":"2027-01-01T09:59:55Z"}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"token_price_observation_stale_or_misaligned")

    def test_supply_cannot_be_future_or_over_30_seconds_old(self):
        source={**self.row,"supply_observed_at":"2027-01-01T09:59:30Z"}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"circulating_supply_observation_stale_or_future")

    def test_volume_window_must_be_exactly_30_seconds(self):
        source={**self.row,"volume_window_start":"2027-01-01T09:59:30Z"}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"usd_volume_window_duration_invalid")

    def test_volume_sample_counts_must_match(self):
        source={**self.row,"volume_sample_count":11}
        row,reason=validate_market_record(source)
        self.assertIsNone(row)
        self.assertEqual(reason,"usd_volume_sample_count_mismatch")


if __name__=="__main__":
    unittest.main()
