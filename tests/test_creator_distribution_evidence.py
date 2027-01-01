import unittest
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


if __name__ == "__main__":
    unittest.main()
