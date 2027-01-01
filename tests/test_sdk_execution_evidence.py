import unittest
from analysis.build_sdk_execution_evidence import build_execution_record


class SdkExecutionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.decision={"decision_at":"2027-01-01T10:00:02Z","decision_slot":102}
        self.quote={
            "mint":"MINT","observed_at":"2027-01-01T10:00:01Z","snapshot_slot":101,
            "provider":"@pump-fun/pump-sdk","provider_version":"4.3.2",
            "quote_source":"official_sdk_quote_math",
            "context_consistency":"single_bank_context_getMultipleAccountsInfoAndContext",
            "curve_complete":False,"mayhem_mode":False,"cashback_coin":False,
            "buy":{"quote_input_lamports":"15000000","expected_token_output_raw":"500000"},
            "sell":{"token_input_raw":"500000","expected_quote_output_lamports":"14000000"}
        }

    def test_asof_official_two_sided_quote_is_indicative_only(self):
        row=build_execution_record(self.quote,self.decision)
        self.assertEqual(row["buy_quote_status"],"pass")
        self.assertEqual(row["sell_quote_status"],"pass")
        self.assertEqual(row["quote_age_ms"],1000)
        self.assertIsNone(row["round_trip_impact_bps"])
        self.assertIsNone(row["net_reward_risk"])

    def test_future_quote_is_unknown(self):
        quote={**self.quote,"observed_at":"2027-01-01T10:00:03Z","snapshot_slot":103}
        row=build_execution_record(quote,self.decision)
        self.assertEqual(row["buy_quote_status"],"unknown")
        self.assertIsNone(row["buy_quote"])

    def test_stale_quote_is_not_fresh(self):
        quote={**self.quote,"observed_at":"2027-01-01T09:59:58Z","snapshot_slot":100}
        row=build_execution_record(quote,self.decision)
        self.assertEqual(row["buy_quote_status"],"unknown")

    def test_missing_sell_quote_is_unknown(self):
        quote={**self.quote,"sell":None}
        row=build_execution_record(quote,self.decision)
        self.assertEqual(row["sell_quote_status"],"unknown")

    def test_wrong_provider_is_unknown(self):
        quote={**self.quote,"provider":"reserve_proxy"}
        row=build_execution_record(quote,self.decision)
        self.assertEqual(row["buy_quote_status"],"unknown")


if __name__=="__main__":
    unittest.main()
