import unittest
from analysis.build_usd_volume_evidence import build_volume_records, WSOL

class VolumeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.decision = {
            "type": "launch_filter_decision", "mint": "MintA",
            "decision_at": "2027-01-01T00:00:30Z", "decision_slot": 300,
            "stream_coverage_status": "pass",
        }
        self.oracle = [{
            "status": "pass", "provider": "pyth_hermes",
            "observed_at": "2027-01-01T00:00:10Z",
            "received_at": "2027-01-01T00:00:10.2Z", "price_usd": 100.0,
        }]
        self.trade = {
            "mint": "MintA", "status": "successful", "quote_mint": WSOL,
            "timestamp": 1798761620, "slot": 200, "sol_amount": "1000000000",
            "signature": "sig1", "instruction_index": 2,
        }

    def test_causal_oracle_join_and_usd_conversion(self):
        rows, _ = build_volume_records([self.trade], self.oracle, [self.decision])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "pass")
        self.assertAlmostEqual(rows[0]["volume_30s_usd_observed"], 100.0)
        self.assertEqual(rows[0]["oracle_joined_event_count"], 1)

    def test_future_oracle_is_never_used(self):
        oracle = [{**self.oracle[0], "observed_at": "2027-01-01T00:00:21Z"}]
        rows, _ = build_volume_records([self.trade], oracle, [self.decision])
        self.assertEqual(rows[0]["status"], "unknown")
        self.assertEqual(rows[0]["oracle_missing_event_count"], 1)

    def test_stale_oracle_is_never_used(self):
        oracle = [{**self.oracle[0], "observed_at": "2027-01-01T00:00:17Z"}]
        rows, _ = build_volume_records([self.trade], oracle, [self.decision])
        self.assertEqual(rows[0]["status"], "unknown")

    def test_unknown_stream_coverage_blocks_volume_pass(self):
        decision = {**self.decision, "stream_coverage_status": "unknown"}
        rows, _ = build_volume_records([self.trade], self.oracle, [decision])
        self.assertEqual(rows[0]["status"], "unknown")
        self.assertEqual(rows[0]["reason"], "provider_backed_stream_completeness_not_proven")

    def test_future_slot_trade_excluded(self):
        trade = {**self.trade, "slot": 301}
        rows, _ = build_volume_records([trade], self.oracle, [self.decision])
        self.assertEqual(rows[0]["observed_trade_event_count"], 0)

    def test_non_wsol_quote_excluded(self):
        trade = {**self.trade, "quote_mint": "Other"}
        rows, rejected = build_volume_records([trade], self.oracle, [self.decision])
        self.assertEqual(rows[0]["observed_trade_event_count"], 0)
        self.assertEqual(rejected["non_wsol_quote_asset_or_unknown"], 1)

    def test_failed_trade_excluded(self):
        trade = {**self.trade, "status": "failed"}
        rows, rejected = build_volume_records([trade], self.oracle, [self.decision])
        self.assertEqual(rows[0]["observed_trade_event_count"], 0)
        self.assertEqual(rejected["failed_trade_event"], 1)

    def test_events_outside_30_second_window_excluded(self):
        trade = {**self.trade, "timestamp": 1798761560}
        rows, _ = build_volume_records([trade], self.oracle, [self.decision])
        self.assertEqual(rows[0]["observed_trade_event_count"], 0)

if __name__ == "__main__":
    unittest.main()
