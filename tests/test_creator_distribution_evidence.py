import unittest
from datetime import datetime, timezone
from analysis.build_creator_distribution_evidence import build_creator_record


class CreatorDistributionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.launch = {"mint": "MINT", "creator_arg": "CREATOR"}
        self.decision = {"decision_at": "2027-01-01T10:00:02Z", "decision_slot": 101}

    def test_direct_creator_sell_is_veto(self):
        trade = {"mint":"MINT","status":"successful","received_at":"2027-01-01T10:00:01Z",
                 "slot":101,"user":"CREATOR","creator":"CREATOR","is_buy":False,
                 "token_amount":"100","sol_amount":"20","signature":"SIG"}
        row = build_creator_record(self.launch, self.decision, [trade])
        self.assertEqual(row["distribution_status"], "fail")
        self.assertEqual(row["evidence"][0]["signature"], "SIG")

    def test_no_sell_is_unknown_not_pass(self):
        row = build_creator_record(self.launch, self.decision, [])
        self.assertEqual(row["distribution_status"], "unknown")
        self.assertIn("coverage_not_proven", row["reason"])

    def test_future_sell_excluded(self):
        trade = {"mint":"MINT","status":"successful","received_at":"2027-01-01T10:00:03Z",
                 "slot":102,"user":"CREATOR","is_buy":False}
        row = build_creator_record(self.launch, self.decision, [trade])
        self.assertEqual(row["distribution_status"], "unknown")

    def test_same_creator_field_but_different_user_not_veto(self):
        trade = {"mint":"MINT","status":"successful","received_at":"2027-01-01T10:00:01Z",
                 "slot":101,"user":"OTHER","creator":"CREATOR","is_buy":False}
        row = build_creator_record(self.launch, self.decision, [trade])
        self.assertEqual(row["distribution_status"], "unknown")

    def test_failed_transaction_not_veto(self):
        trade = {"mint":"MINT","status":"failed","received_at":"2027-01-01T10:00:01Z",
                 "slot":101,"user":"CREATOR","is_buy":False}
        row = build_creator_record(self.launch, self.decision, [trade])
        self.assertEqual(row["distribution_status"], "unknown")

    def test_missing_creator_identity_stays_unknown(self):
        row = build_creator_record({"mint":"MINT"}, self.decision, [])
        self.assertEqual(row["distribution_status"], "unknown")
        self.assertEqual(row["creator_identity_source"], "missing")

    def test_live_direct_creator_token_outflow_is_veto(self):
        raw = {"signature":"TRANSFER","slot":101,"transaction_status":"successful",
               "notification_received_at":"2027-01-01T10:00:01Z",
               "facts":{"token_transfers":[{"mint":"MINT","fromUserAccount":"CREATOR",
                       "toUserAccount":"RECIPIENT","rawTokenAmount":"100"}]}}
        row = build_creator_record(self.launch, self.decision, [], [raw])
        self.assertEqual(row["distribution_status"], "fail")
        self.assertEqual(row["evidence"][0]["evidence_kind"], "live_direct_creator_token_outflow")

    def test_live_transfer_to_verified_bonding_curve_is_not_creator_distribution_veto(self):
        launch = {**self.launch, "bonding_curve":"CURVE"}
        raw = {"signature":"SEED","slot":101,"transaction_status":"successful",
               "notification_received_at":"2027-01-01T10:00:01Z",
               "facts":{"token_transfers":[{"mint":"MINT","fromUserAccount":"CREATOR",
                       "toUserAccount":"CURVE","rawTokenAmount":"100"}]}}
        row = build_creator_record(launch, self.decision, [], [raw])
        self.assertEqual(row["distribution_status"], "unknown")

    def test_recovered_creator_outflow_uses_strictly_prior_slot_and_chain_time(self):
        block_time = int(datetime(2027, 1, 1, 10, 0, 1, tzinfo=timezone.utc).timestamp())
        recovered = [{"signature":"RECOVERED","recovery_source":"helius_parsed_events_scan",
                      "gap_ids":[1],"parsed":{"slot":100,"blockTime":block_time,
                      "transactionStatus":"OK","tokenTransfers":[{"mint":"MINT",
                      "fromUserAccount":"CREATOR","toUserAccount":"RECIPIENT",
                      "rawTokenAmount":"50"}],"instructions":[]}}]
        row = build_creator_record(self.launch, self.decision, [], [], recovered)
        self.assertEqual(row["distribution_status"], "fail")
        self.assertEqual(row["evidence"][0]["evidence_kind"], "recovered_direct_creator_token_outflow")

    def test_recovered_same_slot_creator_outflow_is_not_used(self):
        block_time = int(datetime(2027, 1, 1, 10, 0, 1, tzinfo=timezone.utc).timestamp())
        recovered = [{"signature":"SAME-SLOT","parsed":{"slot":101,"blockTime":block_time,
                      "transactionStatus":"OK","tokenTransfers":[{"mint":"MINT",
                      "fromUserAccount":"CREATOR","toUserAccount":"RECIPIENT",
                      "rawTokenAmount":"50"}],"instructions":[]}}]
        row = build_creator_record(self.launch, self.decision, [], [], recovered)
        self.assertEqual(row["distribution_status"], "unknown")

    def test_recovered_creator_outflow_after_decision_time_is_not_used(self):
        block_time = int(datetime(2027, 1, 1, 10, 0, 3, tzinfo=timezone.utc).timestamp())
        recovered = [{"signature":"FUTURE","parsed":{"slot":100,"blockTime":block_time,
                      "transactionStatus":"OK","tokenTransfers":[{"mint":"MINT",
                      "fromUserAccount":"CREATOR","toUserAccount":"RECIPIENT",
                      "rawTokenAmount":"50"}],"instructions":[]}}]
        row = build_creator_record(self.launch, self.decision, [], [], recovered)
        self.assertEqual(row["distribution_status"], "unknown")


if __name__ == "__main__":
    unittest.main()
