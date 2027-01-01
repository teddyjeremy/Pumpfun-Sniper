import unittest
from analysis.full_eligibility_gate import evaluate

class EligibilityGateTests(unittest.TestCase):
    def policy(self):
        return {"max_launch_age_seconds":300,"min_market_cap_usd":5000,
                "max_market_cap_usd":10000,"min_volume_30s_usd":100}

    def launch(self):
        return {"mint":"Mint111111111111111111111111111111111111",
                "mayhem_mode":False,"notification_received_at":"2026-01-01T00:00:00Z",
                "block_time":1767225600}

    def evidence(self):
        checks={k:{"status":"pass"} for k in
                ("mint_authority","freeze_authority","token_program","token_extensions",
                 "metadata_authority","bonding_curve","migration","liquidity","sellability")}
        return {"mint":self.launch()["mint"],"observed_at":"2026-01-01T00:00:01Z","observed_slot":100,
                "market_cap_usd":7500,"volume_30s_usd":500,
                "volume_window_seconds":30,"volume_unit":"USD"}, {"mint":self.launch()["mint"],
                "observed_at":"2026-01-01T00:00:01Z","observed_slot":100,"checks":checks}

    def test_all_filters_pass_only_with_complete_evidence(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        out=evaluate([self.launch()],[event],[{"mint":self.launch()["mint"],"notification_received_at":"2026-01-01T00:00:10Z"}],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],1)

    def test_missing_first_stage_decision_blocks(self):
        market, security = self.evidence()
        out=evaluate([self.launch()],[],[{"mint":self.launch()["mint"],"notification_received_at":"2026-01-01T00:00:10Z"}],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("first_2s_filter_decision_missing",out["results"][0]["reasons"])

    def test_unknown_security_check_blocks(self):
        market, security = self.evidence()
        security["checks"]["mint_authority"]={"status":"unknown"}
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        out=evaluate([self.launch()],[event],[{"mint":self.launch()["mint"],"notification_received_at":"2026-01-01T00:00:10Z"}],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("security_mint_authority_unknown",out["results"][0]["reasons"])

    def test_missing_market_evidence_blocks(self):
        _, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        out=evaluate([self.launch()],[event],[{"mint":self.launch()["mint"],"notification_received_at":"2026-01-01T00:00:10Z"}],[],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("market_cap_volume_point_in_time_evidence_missing",out["results"][0]["reasons"])

    def test_unverified_launch_age_blocks(self):
        market, security = self.evidence()
        launch=self.launch(); launch.pop("notification_received_at"); launch.pop("block_time")
        event={"type":"launch_filter_decision","mint":launch["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        out=evaluate([launch],[event],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("launch_age_unverified",out["results"][0]["reasons"])

    def test_unknown_volume_threshold_blocks(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        policy=self.policy(); policy["min_volume_30s_usd"]=None
        trade=[{"mint":self.launch()["mint"],"received_at":"2026-01-01T00:00:10Z"}]
        out=evaluate([self.launch()],[event],trade,[market],[security],policy)
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("market_cap_or_volume_threshold_or_value_unknown",out["results"][0]["reasons"])

    def test_future_market_and_security_evidence_cannot_leak_backwards(self):
        market, security = self.evidence()
        market["observed_at"] = "2026-01-01T00:00:03Z"
        security["observed_at"] = "2026-01-01T00:00:03Z"
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        out=evaluate([self.launch()],[event],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("market_cap_volume_point_in_time_evidence_missing",out["results"][0]["reasons"])
        self.assertIn("security_point_in_time_evidence_missing",out["results"][0]["reasons"])

    def test_launch_block_time_rpc_observation_can_anchor_age_when_asof(self):
        market, security = self.evidence()
        launch = self.launch(); launch["block_time"] = None
        event = {"type":"launch_filter_decision","mint":launch["mint"],"passed":True,
                 "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        block_time = {"type":"launch_block_time_observation","mint":launch["mint"],
                      "launch_block_time_seconds":1767225600,
                      "observed_at":"2026-01-01T00:00:01Z","observed_slot":100}
        out=evaluate([launch],[event,block_time],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],1)

    def test_late_launch_block_time_rpc_observation_cannot_anchor_age(self):
        market, security = self.evidence()
        launch = self.launch(); launch["block_time"] = None
        event = {"type":"launch_filter_decision","mint":launch["mint"],"passed":True,
                 "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        block_time = {"type":"launch_block_time_observation","mint":launch["mint"],
                      "launch_block_time_seconds":1767225600,
                      "observed_at":"2026-01-01T00:00:03Z","observed_slot":101}
        out=evaluate([launch],[event,block_time],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("launch_age_unverified",out["results"][0]["reasons"])

    def test_missing_decision_boundary_blocks_even_if_later_evidence_exists(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True}
        out=evaluate([self.launch()],[event],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("actual_decision_timestamp_missing",out["results"][0]["reasons"])
        self.assertIn("actual_decision_slot_missing",out["results"][0]["reasons"])

if __name__ == "__main__":
    unittest.main()
