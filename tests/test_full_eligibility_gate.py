import unittest
from analysis.full_eligibility_gate import evaluate

class EligibilityGateTests(unittest.TestCase):
    def run_gate(self, launches, events, trade_events, market_rows, security_rows, policy,
                 route_rows=None, creator_rows=None, execution_rows=None):
        mint_rows = []
        for launch in launches:
            mint = launch.get("mint")
            if not mint:
                continue
            common = {"mint":mint,"observed_at":"2026-01-01T00:00:01Z","observed_slot":100}
            mint_rows.append(common)
        if route_rows is None:
            route_rows = [{**row,"status":"pass","route_type":"normal_pumpfun_bonding_curve"} for row in mint_rows]
        if creator_rows is None:
            creator_rows = [{**row,"distribution_status":"pass"} for row in mint_rows]
        if execution_rows is None:
            execution_rows = [{**row,"buy_quote_status":"pass","sell_quote_status":"pass",
                               "quote_age_ms":250,"buy_price_impact_bps":100,
                               "sell_price_impact_bps":100,"round_trip_impact_bps":200,
                               "net_reward_risk":1.5} for row in mint_rows]
        # Existing fixtures model a verified provider watermark unless a
        # test explicitly sets coverage to unknown/fail.
        events = [({**row, "stream_coverage_status": "pass"}
                   if row.get("type") == "launch_filter_decision"
                   and "stream_coverage_status" not in row else row) for row in events]
        return evaluate(launches, events, trade_events, market_rows, security_rows, policy,
                        route_rows, creator_rows, execution_rows)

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
        out=self.run_gate([self.launch()],[event],[{"mint":self.launch()["mint"],"notification_received_at":"2026-01-01T00:00:10Z"}],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],1)
        self.assertTrue(all(value == "PASS" for value in out["results"][0]["gate_status"].values()))

    def test_missing_first_stage_decision_blocks(self):
        market, security = self.evidence()
        out=self.run_gate([self.launch()],[],[{"mint":self.launch()["mint"],"notification_received_at":"2026-01-01T00:00:10Z"}],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("first_2s_filter_decision_missing",out["results"][0]["reasons"])

    def test_unknown_security_check_blocks(self):
        market, security = self.evidence()
        security["checks"]["mint_authority"]={"status":"unknown"}
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        out=self.run_gate([self.launch()],[event],[{"mint":self.launch()["mint"],"notification_received_at":"2026-01-01T00:00:10Z"}],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("security_mint_authority_unknown",out["results"][0]["reasons"])

    def test_missing_market_evidence_blocks(self):
        _, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        out=self.run_gate([self.launch()],[event],[{"mint":self.launch()["mint"],"notification_received_at":"2026-01-01T00:00:10Z"}],[],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("market_cap_volume_point_in_time_evidence_missing",out["results"][0]["reasons"])

    def test_unverified_launch_age_blocks(self):
        market, security = self.evidence()
        launch=self.launch(); launch.pop("notification_received_at"); launch.pop("block_time")
        event={"type":"launch_filter_decision","mint":launch["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        out=self.run_gate([launch],[event],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("launch_age_unverified",out["results"][0]["reasons"])

    def test_unknown_volume_threshold_blocks(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,"decision_elapsed_ms":2000}
        policy=self.policy(); policy["min_volume_30s_usd"]=None
        trade=[{"mint":self.launch()["mint"],"received_at":"2026-01-01T00:00:10Z"}]
        out=self.run_gate([self.launch()],[event],trade,[market],[security],policy)
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("market_cap_or_volume_threshold_or_value_unknown",out["results"][0]["reasons"])

    def test_future_market_and_security_evidence_cannot_leak_backwards(self):
        market, security = self.evidence()
        market["observed_at"] = "2026-01-01T00:00:03Z"
        security["observed_at"] = "2026-01-01T00:00:03Z"
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy())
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
        out=self.run_gate([launch],[event,block_time],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],1)

    def test_late_launch_block_time_rpc_observation_cannot_anchor_age(self):
        market, security = self.evidence()
        launch = self.launch(); launch["block_time"] = None
        event = {"type":"launch_filter_decision","mint":launch["mint"],"passed":True,
                 "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        block_time = {"type":"launch_block_time_observation","mint":launch["mint"],
                      "launch_block_time_seconds":1767225600,
                      "observed_at":"2026-01-01T00:00:03Z","observed_slot":101}
        out=self.run_gate([launch],[event,block_time],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("launch_age_unverified",out["results"][0]["reasons"])

    def test_verified_non_curve_route_fails(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        route=[{"mint":self.launch()["mint"],"observed_at":"2026-01-01T00:00:01Z",
                "observed_slot":100,"status":"pass","route_type":"migrated_pumpswap_pool"}]
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy(),route_rows=route)
        self.assertEqual(out["eligible_mints"],0)
        self.assertEqual(out["results"][0]["gate_status"]["normal_pumpfun_curve_route"],"FAIL")

    def test_missing_route_evidence_blocks(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy(),route_rows=[])
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("normal_curve_route_point_in_time_evidence_missing",out["results"][0]["reasons"])
        self.assertEqual(out["results"][0]["gate_status"]["normal_pumpfun_curve_route"],"UNKNOWN")

    def test_unknown_creator_distribution_blocks(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        creator=[{"mint":self.launch()["mint"],"observed_at":"2026-01-01T00:00:01Z",
                  "observed_slot":100,"distribution_status":"unknown"}]
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy(),creator_rows=creator)
        self.assertEqual(out["eligible_mints"],0)
        self.assertEqual(out["results"][0]["gate_status"]["creator_distribution"],"UNKNOWN")
        self.assertIn("creator_distribution_evidence_unknown",out["results"][0]["reasons"])

    def test_missing_exact_size_quotes_blocks(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy(),execution_rows=[])
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("fresh_exact_size_execution_quotes_missing",out["results"][0]["reasons"])

    def test_future_execution_quote_cannot_leak_backwards(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100}
        execution=[{"mint":self.launch()["mint"],"observed_at":"2026-01-01T00:00:03Z",
                    "observed_slot":101,"buy_quote_status":"pass","sell_quote_status":"pass",
                    "quote_age_ms":100,"buy_price_impact_bps":10,"sell_price_impact_bps":10,
                    "round_trip_impact_bps":20,"net_reward_risk":2}]
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy(),execution_rows=execution)
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("fresh_exact_size_execution_quotes_missing",out["results"][0]["reasons"])

    def test_missing_decision_boundary_blocks_even_if_later_evidence_exists(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True}
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertIn("actual_decision_timestamp_missing",out["results"][0]["reasons"])
        self.assertIn("actual_decision_slot_missing",out["results"][0]["reasons"])

    def test_unproven_stream_coverage_blocks_even_when_other_gates_pass(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,
               "stream_coverage_status":"unknown"}
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy())
        self.assertEqual(out["eligible_mints"],0)
        self.assertEqual(out["results"][0]["gate_status"]["stream_coverage"],"UNKNOWN")
        self.assertIn("stream_gap_free_coverage_not_proven",out["results"][0]["reasons"])

    def test_verified_stream_coverage_can_pass(self):
        market, security = self.evidence()
        event={"type":"launch_filter_decision","mint":self.launch()["mint"],"passed":True,
               "decision_at":"2026-01-01T00:00:02Z","decision_slot":100,
               "stream_coverage_status":"pass"}
        out=self.run_gate([self.launch()],[event],[],[market],[security],self.policy())
        self.assertEqual(out["results"][0]["gate_status"]["stream_coverage"],"PASS")

if __name__ == "__main__":
    unittest.main()
