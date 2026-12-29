import unittest

from analysis.dynamic_strategy_contract import (
    SCHEMA_VERSION, POLICY_VERSION, evaluate_entry, evaluate_exit,
    validate_decision_event, validate_wallet_intelligence_snapshot,
)
from analysis.dynamic_strategy_market_snapshot import MARKET_STATE_SCHEMA, SOL_MINT, _REQUIRED


class DynamicStrategyContractTests(unittest.TestCase):
    def market_snapshot(self, **overrides):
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
            "recent_5_buy_count": 3, "recent_5_sell_count": 2,
            "unique_external_buyers": 5, "top_buyer_share": 0.3,
            "curve_progress": 0.2, "price_change_30s": 0.1,
            "realized_volatility_30s": 0.2,
        }
        row = {
            "schema_version": MARKET_STATE_SCHEMA, "mint": "mint1",
            "launch_time_ms": 4000, "as_of_ms": 1000, "as_of_slot": 4,
            "quote_asset_mint": SOL_MINT, "quote_asset_decimals": 9,
            "source_manifest_sha256": "d" * 64,
            "usd_conversion_source": "point-in-time-price-index",
            "usd_conversion_as_of_ms": 990,
            "features": features,
            "coverage": {key: "complete" for key in _REQUIRED},
        }
        row["launch_time_ms"] = 800
        row.update(overrides)
        return row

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
            "security": {
                "schema_version": "pumpfun-security-decision-v1", "mint": "mint1",
                "as_of_ms": 1000, "as_of_slot": 5, "evidence_id": "sec-1",
                "source_manifest_sha256": "c" * 64,
                "decision": "eligible_for_strategy_screen",
            },
            "market_state": self.market_snapshot(),
            "wallet_intelligence": self.wallet_snapshot(),
            "execution": {
                "schema_version": "pumpfun-execution-evidence-v1", "mint": "mint1",
                "as_of_ms": 1000, "as_of_slot": 5, "evidence_id": "exec-1",
                "source_manifest_sha256": "e" * 64,
                "sellability_status": "pass", "cost_status": "pass",
                "quote_basis": "executable_quote_replay",
                "execution_reference_id": "quote-replay-1",
                "execution_reference_as_of_ms": 1000,
            },
            "portfolio": {
                "schema_version": "pumpfun-portfolio-capacity-v1", "mint": "mint1",
                "as_of_ms": 1000, "as_of_slot": 5, "evidence_id": "port-1",
                "source_manifest_sha256": "f" * 64,
                "capacity_available": True, "portfolio_version": 7,
            },
            "decision": {"action": "monitor", "reason_codes": ["not_ready"]},
            "lineage": {"session": "S5"},
        }
        self.assertEqual(validate_decision_event(row), [])
        row["feature_snapshot"]["as_of_ms"] = 1001
        self.assertIn("feature_snapshot_not_point_in_time", validate_decision_event(row))

    def test_decision_event_rejects_unbound_security_execution_and_portfolio(self):
        row = {
            "schema_version": SCHEMA_VERSION, "event_id": "e1", "mint": "mint1",
            "policy_version": POLICY_VERSION, "observed_at_ms": 1000,
            "observed_slot": 5, "chain_component_id": "component-a",
            "chain_position": 2,
            "feature_snapshot": {"as_of_ms": 900, "values": {}, "coverage": {}},
            "security": {}, "market_state": self.market_snapshot(),
            "wallet_intelligence": self.wallet_snapshot(),
            "execution": {}, "portfolio": {},
            "decision": {"action": "monitor", "reason_codes": ["not_ready"]},
            "lineage": {"session": "S5"},
        }
        errors = validate_decision_event(row)
        self.assertIn("security_evidence_schema_invalid", errors)
        self.assertIn("execution_evidence_schema_invalid", errors)
        self.assertIn("portfolio_evidence_schema_invalid", errors)

    def test_decision_event_rejects_gate_evidence_from_another_mint_or_time(self):
        row = {
            "schema_version": SCHEMA_VERSION, "event_id": "e1", "mint": "mint1",
            "policy_version": POLICY_VERSION, "observed_at_ms": 1000,
            "observed_slot": 5, "chain_component_id": "component-a",
            "chain_position": 2,
            "feature_snapshot": {"as_of_ms": 900, "values": {}, "coverage": {}},
            "security": {
                "schema_version": "pumpfun-security-decision-v1", "mint": "other-mint",
                "as_of_ms": 999, "as_of_slot": 5, "evidence_id": "sec-1",
                "source_manifest_sha256": "c" * 64,
                "decision": "eligible_for_strategy_screen",
            },
            "market_state": self.market_snapshot(),
            "wallet_intelligence": self.wallet_snapshot(),
            "execution": {
                "schema_version": "pumpfun-execution-evidence-v1", "mint": "mint1",
                "as_of_ms": 1000, "as_of_slot": 5, "evidence_id": "exec-1",
                "source_manifest_sha256": "e" * 64,
                "sellability_status": "pass", "cost_status": "pass",
                "quote_basis": "executable_quote_replay",
                "execution_reference_id": "quote-replay-1",
                "execution_reference_as_of_ms": 1000,
            },
            "portfolio": {
                "schema_version": "pumpfun-portfolio-capacity-v1", "mint": "mint1",
                "as_of_ms": 1000, "as_of_slot": 5, "evidence_id": "port-1",
                "source_manifest_sha256": "f" * 64,
                "capacity_available": True, "portfolio_version": 7,
            },
            "decision": {"action": "monitor", "reason_codes": ["not_ready"]},
            "lineage": {"session": "S5"},
        }
        errors = validate_decision_event(row)
        self.assertIn("security_evidence_mint_mismatch", errors)
        self.assertIn("security_evidence_not_decision_time", errors)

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

    def test_decision_event_rejects_future_market_snapshot(self):
        row = {
            "schema_version": SCHEMA_VERSION, "event_id": "e1", "mint": "mint1",
            "policy_version": POLICY_VERSION, "observed_at_ms": 1000,
            "observed_slot": 5, "chain_component_id": "component-a",
            "chain_position": 2,
            "feature_snapshot": {"as_of_ms": 900, "values": {}, "coverage": {}},
            "security": {}, "market_state": self.market_snapshot(as_of_ms=1001),
            "wallet_intelligence": self.wallet_snapshot(),
            "execution": {}, "portfolio": {},
            "decision": {"action": "monitor", "reason_codes": ["not_ready"]},
            "lineage": {"session": "S5"},
        }
        self.assertIn("market_state_not_current_as_of", validate_decision_event(row))

    def test_decision_event_requires_wallet_intelligence_snapshot(self):
        row = {
            "schema_version": SCHEMA_VERSION, "event_id": "e1", "mint": "mint1",
            "policy_version": POLICY_VERSION, "observed_at_ms": 1000,
            "observed_slot": 5, "chain_component_id": "component-a",
            "chain_position": 2,
            "feature_snapshot": {"as_of_ms": 900, "values": {}, "coverage": {}},
            "security": {}, "market_state": self.market_snapshot(),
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
            "security": {
                "schema_version": "pumpfun-security-decision-v1", "mint": "mint1",
                "as_of_ms": 1000, "as_of_slot": 5, "evidence_id": "sec-1",
                "source_manifest_sha256": "c" * 64,
                "decision": "eligible_for_strategy_screen",
            },
            "market_state": self.market_snapshot(),
            "wallet_intelligence": self.wallet_snapshot(),
            "execution": {
                "schema_version": "pumpfun-execution-evidence-v1", "mint": "mint1",
                "as_of_ms": 1000, "as_of_slot": 5, "evidence_id": "exec-1",
                "source_manifest_sha256": "e" * 64,
                "sellability_status": "pass", "cost_status": "pass",
                "quote_basis": "executable_quote_replay",
                "execution_reference_id": "quote-replay-1",
                "execution_reference_as_of_ms": 1000,
            },
            "portfolio": {
                "schema_version": "pumpfun-portfolio-capacity-v1", "mint": "mint1",
                "as_of_ms": 1000, "as_of_slot": 5, "evidence_id": "port-1",
                "source_manifest_sha256": "f" * 64,
                "capacity_available": True, "portfolio_version": 7,
            },
            "decision": {"action": "monitor", "reason_codes": ["not_ready"]},
            "lineage": {"session": "S5"},
        }
        self.assertIn("chain_component_id_missing", validate_decision_event(row))


if __name__ == "__main__":
    unittest.main()
