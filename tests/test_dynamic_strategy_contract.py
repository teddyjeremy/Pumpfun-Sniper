import unittest

from analysis.dynamic_strategy_contract import (
    SCHEMA_VERSION, POLICY_VERSION, evaluate_entry, evaluate_exit,
    validate_decision_event, validate_wallet_intelligence_snapshot,
)


class DynamicStrategyContractTests(unittest.TestCase):
    def wallet_snapshot(self, **overrides):
        features = {
            "creator_prior_launch_count": 0,
            "creator_net_sell_sol": 0.0,
            "creator_sell_pressure_ratio": 0.0,
            "early_wallet_concentration": 0.1,
            "top_buyer_share": 0.2,
            "known_sniper_buy_share": 0.0,
            "fresh_wallet_buy_share": 0.5,
            "repeat_wallet_buy_share": 0.1,
            "linked_creator_wallet_count": 0,
            "cross_mint_history_coverage": 0.8,
            "wallet_graph_cluster_count": 0,
        }
        row = {
            "schema_version": "pumpfun-wallet-intelligence-v1",
            "mint": "mint1", "as_of_ms": 900, "as_of_slot": 4,
            "source_manifest_sha256": "a" * 64,
            "wallet_set_sha256": "b" * 64,
            "features": features,
            "coverage": {key: "complete" for key in features},
        }
        row.update(overrides)
        return row

    def test_entry_abstains_on_unknown_security_even_with_large_utility(self):
        result = evaluate_entry(
            security_decision="abstain", sellability_status="pass",
            regime_state="organic_expansion", entry_utility_lcb=10.0,
            execution_cost_status="pass", capacity_available=True,
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("security_not_eligible_or_unknown", result["reason_codes"])

    def test_entry_rejects_verified_security_failure(self):
        result = evaluate_entry(
            security_decision="reject", sellability_status="pass",
            regime_state="organic_expansion", entry_utility_lcb=10.0,
            execution_cost_status="pass", capacity_available=True,
        )
        self.assertEqual(result["action"], "reject")

    def test_entry_requires_sellability_costs_and_capacity(self):
        base = dict(
            security_decision="eligible_for_strategy_screen", regime_state="organic_expansion",
            entry_utility_lcb=0.1, execution_cost_status="pass",
            capacity_available=True,
        )
        self.assertEqual(evaluate_entry(**base, sellability_status="unknown")["action"], "abstain")
        self.assertEqual(evaluate_entry(**{**base, "execution_cost_status": "unknown"},
                                        sellability_status="pass")["action"], "abstain")
        self.assertEqual(evaluate_entry(**{**base, "capacity_available": False},
                                        sellability_status="pass")["action"], "abstain")

    def test_unknown_regime_label_abstains(self):
        result = evaluate_entry(
            security_decision="eligible_for_strategy_screen", sellability_status="pass",
            regime_state="organic_expansion_typo", entry_utility_lcb=1.0,
            execution_cost_status="pass", capacity_available=True,
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("market_regime_unknown_or_unrecognized", result["reason_codes"])

    def test_entry_enters_only_on_positive_conservative_net_utility(self):
        base = dict(
            security_decision="eligible_for_strategy_screen", sellability_status="pass",
            regime_state="organic_expansion", execution_cost_status="pass",
            capacity_available=True,
        )
        self.assertEqual(evaluate_entry(**base, entry_utility_lcb=0.0)["action"], "monitor")
        self.assertEqual(evaluate_entry(**base, entry_utility_lcb=0.01)["action"], "enter")
        self.assertEqual(evaluate_entry(**base, entry_utility_lcb=None)["action"], "abstain")

    def test_exit_compares_continuation_to_executable_exit(self):
        base = dict(position_open=True, emergency_invalidation=False,
                    executable_exit_status="pass")
        self.assertEqual(evaluate_exit(**base, exit_now_net_value=0.04,
                                       continuation_utility_lcb=0.03)["action"], "exit")
        self.assertEqual(evaluate_exit(**base, exit_now_net_value=0.04,
                                       continuation_utility_lcb=0.04)["action"], "hold")

    def test_exit_emergency_requires_executable_quote(self):
        args = dict(position_open=True, emergency_invalidation=True,
                    exit_now_net_value=0.0, continuation_utility_lcb=-1.0)
        self.assertEqual(evaluate_exit(**args, executable_exit_status="missing")["action"], "abstain")
        self.assertEqual(evaluate_exit(**args, executable_exit_status="pass")["action"], "exit")

    def test_non_finite_utility_values_abstain(self):
        base = dict(
            security_decision="eligible_for_strategy_screen", sellability_status="pass",
            regime_state="organic_expansion", execution_cost_status="pass",
            capacity_available=True,
        )
        for value in (float("nan"), float("inf"), float("-inf")):
            self.assertEqual(evaluate_entry(**base, entry_utility_lcb=value)["action"], "abstain")
        exit_base = dict(position_open=True, emergency_invalidation=False,
                         executable_exit_status="pass", exit_now_net_value=0.01)
        for value in (float("nan"), float("inf"), float("-inf")):
            self.assertEqual(evaluate_exit(**exit_base, continuation_utility_lcb=value)["action"], "abstain")

    def test_exit_has_no_elapsed_time_or_max_hold_parameter(self):
        result = evaluate_exit(
            position_open=True, emergency_invalidation=False,
            executable_exit_status="pass", exit_now_net_value=0.01,
            continuation_utility_lcb=0.02,
        )
        self.assertEqual(result["action"], "hold")

    def test_decision_event_requires_point_in_time_and_provenance(self):
        row = {
            "schema_version": SCHEMA_VERSION, "event_id": "e1", "mint": "mint1",
            "policy_version": POLICY_VERSION, "observed_at_ms": 1000,
            "observed_slot": 5, "chain_component_id": "component-a",
            "chain_position": 2,
            "feature_snapshot": {"as_of_ms": 900, "values": {}, "coverage": {}},
            "security": {}, "market_state": {},
            "wallet_intelligence": self.wallet_snapshot(),
            "execution": {}, "portfolio": {},
            "decision": {"action": "monitor", "reason_codes": ["not_ready"]},
            "lineage": {"session": "S5"},
        }
        self.assertEqual(validate_decision_event(row), [])
        row["feature_snapshot"]["as_of_ms"] = 1001
        self.assertIn("feature_snapshot_not_point_in_time", validate_decision_event(row))

    def test_wallet_intelligence_rejects_future_timestamp_or_slot(self):
        snapshot = self.wallet_snapshot(as_of_ms=1001)
        errors = validate_wallet_intelligence_snapshot(
            snapshot, mint="mint1", observed_at_ms=1000, observed_slot=5)
        self.assertIn("wallet_intelligence_not_point_in_time", errors)
        snapshot = self.wallet_snapshot(as_of_slot=6)
        errors = validate_wallet_intelligence_snapshot(
            snapshot, mint="mint1", observed_at_ms=1000, observed_slot=5)
        self.assertIn("wallet_intelligence_slot_not_point_in_time", errors)

    def test_unknown_wallet_feature_must_be_null_not_zero(self):
        snapshot = self.wallet_snapshot()
        snapshot["coverage"]["known_sniper_buy_share"] = "unknown"
        snapshot["features"]["known_sniper_buy_share"] = 0.0
        errors = validate_wallet_intelligence_snapshot(
            snapshot, mint="mint1", observed_at_ms=1000, observed_slot=5)
        self.assertIn(
            "unverified_wallet_feature_must_be_null:known_sniper_buy_share", errors)

    def test_unknown_wallet_feature_can_be_explicitly_null(self):
        snapshot = self.wallet_snapshot()
        snapshot["coverage"]["known_sniper_buy_share"] = "unknown"
        snapshot["features"]["known_sniper_buy_share"] = None
        errors = validate_wallet_intelligence_snapshot(
            snapshot, mint="mint1", observed_at_ms=1000, observed_slot=5)
        self.assertEqual(errors, [])

    def test_decision_event_requires_wallet_intelligence_snapshot(self):
        row = {
            "schema_version": SCHEMA_VERSION, "event_id": "e1", "mint": "mint1",
            "policy_version": POLICY_VERSION, "observed_at_ms": 1000,
            "observed_slot": 5, "chain_component_id": "component-a",
            "chain_position": 2,
            "feature_snapshot": {"as_of_ms": 900, "values": {}, "coverage": {}},
            "security": {}, "market_state": {},
            "wallet_intelligence": self.wallet_snapshot(),
            "execution": {}, "portfolio": {},
            "decision": {"action": "monitor", "reason_codes": ["not_ready"]},
            "lineage": {"session": "S5"},
        }
        self.assertIn("wallet_intelligence_missing", validate_decision_event(row))

    def test_decision_event_rejects_missing_chain_component(self):
        row = {
            "schema_version": SCHEMA_VERSION, "event_id": "e1", "mint": "mint1",
            "policy_version": POLICY_VERSION, "observed_at_ms": 1000,
            "observed_slot": 5, "chain_position": 2,
            "feature_snapshot": {"as_of_ms": 900, "values": {}, "coverage": {}},
            "security": {}, "market_state": {}, "execution": {}, "portfolio": {},
            "decision": {"action": "monitor", "reason_codes": ["not_ready"]},
            "lineage": {"session": "S5"},
        }
        self.assertIn("chain_component_id_missing", validate_decision_event(row))


if __name__ == "__main__":
    unittest.main()
