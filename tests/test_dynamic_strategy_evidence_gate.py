import unittest
from unittest.mock import patch

from analysis.dynamic_strategy_market_snapshot import (
    MARKET_STATE_SCHEMA, SOL_MINT, _REQUIRED as MARKET_REQUIRED,
)

from analysis.dynamic_strategy_evidence_gate import (
    EVIDENCE_SCHEMA, ENTRY_PURPOSE, CONTINUATION_PURPOSE,
    REQUIRED_NET_COSTS, APPROVED_NET_UTILITY_ESTIMATORS, validate_net_utility_evidence,
    evaluate_entry_with_evidence, evaluate_exit_with_evidence,
    evaluate_selective_entry,
)


class DynamicStrategyEvidenceGateTests(unittest.TestCase):
    def setUp(self):
        approval = {
            "status": "approved", "approval_id": "fixture-approval",
            "decision_mode": "deterministic",
            "estimator_family": "deterministic_statistics",
            "calibration_report_sha256": "a" * 64,
            "dataset_manifest_sha256": "b" * 64,
            "policy_spec_sha256": "c" * 64,
            "minimum_holdout_mints": 30,
            "approved_at_ms": 900,
            "reviewer_id": "independent-review-fixture",
        }
        self.approval_patch = patch.dict(
            APPROVED_NET_UTILITY_ESTIMATORS,
            {("deterministic-prior-only", "v1"): approval})
        self.approval_patch.start()
        self.addCleanup(self.approval_patch.stop)

    def market_snapshot(self, **overrides):
        features = {
            "market_cap_usd": 7500.0, "volume_since_launch_usd": 1500.0,
            "volume_last_30s_usd": 300.0, "quote_reserve_raw": "10000000000",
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
            "launch_time_ms": 4000, "as_of_ms": 5000, "as_of_slot": 100,
            "quote_asset_mint": SOL_MINT, "quote_asset_decimals": 9,
            "source_manifest_sha256": "d" * 64,
            "usd_conversion_source": "point-in-time-price-index",
            "usd_conversion_as_of_ms": 4990,
            "features": features,
            "coverage": {key: "complete" for key in MARKET_REQUIRED},
        }
        row.update(overrides)
        return row

    def wallet_snapshot(self, **overrides):
        features = {
            "creator_prior_launch_count": 0, "creator_net_sell_sol": 0.0,
            "creator_sell_pressure_ratio": 0.0, "early_wallet_concentration": 0.1,
            "top_buyer_share": 0.2, "known_sniper_buy_share": 0.0,
            "fresh_wallet_buy_share": 0.5, "repeat_wallet_buy_share": 0.1,
            "linked_creator_wallet_count": 0, "cross_mint_history_coverage": 0.8,
            "wallet_graph_cluster_count": 0,
        }
        row = {
            "schema_version": "pumpfun-wallet-intelligence-v1",
            "mint": "mint1", "as_of_ms": 4900, "as_of_slot": 99,
            "source_manifest_sha256": "a" * 64, "wallet_set_sha256": "b" * 64,
            "features": features,
            "coverage": {key: "complete" for key in features},
        }
        row.update(overrides)
        return row

    def evidence(self, purpose=ENTRY_PURPOSE, **overrides):
        row = {
            "schema_version": EVIDENCE_SCHEMA,
            "purpose": purpose,
            "estimator_id": "deterministic-prior-only",
            "estimator_version": "v1",
            "approval_id": "fixture-approval",
            "decision_mode": "deterministic",
            "estimator_family": "deterministic_statistics",
            "online_learning": False,
            "automatic_retraining": False,
            "policy_self_modification": False,
            "calibration_status": "calibrated",
            "measurement_basis": "executable_quote_replay",
            "uncertainty_method": "chronological_block_bootstrap_lower_bound",
            "trained_through_ms": 1000,
            "holdout_start_ms": 1100,
            "holdout_end_ms": 4500,
            "as_of_ms": 5000,
            "holdout_mint_count": 40,
            "resolved_holdout_mint_count": 35,
            "independent_holdout": True,
            "mint_disjoint": True,
            "policy_frozen_before_holdout": True,
            "net_cost_coverage": {key: True for key in REQUIRED_NET_COSTS},
            "calibration_report_sha256": "a" * 64,
            "dataset_manifest_sha256": "b" * 64,
            "policy_spec_sha256": "c" * 64,
            "lower_bound_bps": 10.0,
        }
        row.update(overrides)
        return row


    def gate_evidence(self, **overrides):
        security = {
            "schema_version": "pumpfun-security-decision-v1", "mint": "mint1",
            "as_of_ms": 5000, "as_of_slot": 100, "evidence_id": "sec-1",
            "source_manifest_sha256": "c" * 64,
            "decision": "eligible_for_strategy_screen",
        }
        execution = {
            "schema_version": "pumpfun-execution-evidence-v1", "mint": "mint1",
            "as_of_ms": 5000, "as_of_slot": 100, "evidence_id": "exec-1",
            "source_manifest_sha256": "d" * 64,
            "sellability_status": "pass", "cost_status": "pass",
            "quote_basis": "executable_quote_replay",
            "execution_reference_id": "quote-replay-1",
            "execution_reference_as_of_ms": 5000,
        }
        portfolio = {
            "schema_version": "pumpfun-portfolio-capacity-v1", "mint": "mint1",
            "as_of_ms": 5000, "as_of_slot": 100, "evidence_id": "port-1",
            "source_manifest_sha256": "e" * 64,
            "capacity_available": True, "portfolio_version": 7,
        }
        values = {"security_evidence": security, "execution_evidence": execution,
                  "portfolio_evidence": portfolio, "regime_state": "organic_expansion"}
        values.update(overrides)
        return values


    def exit_quote_kwargs(self, **quote_overrides):
        quote = {
            "schema_version": "pumpfun-exit-quote-evidence-v1",
            "mint": "mint1", "position_id": "position-1",
            "as_of_ms": 5000, "as_of_slot": 100,
            "quote_id": "exit-quote-1",
            "source_manifest_sha256": "f" * 64,
            "quote_basis": "executable_quote_replay",
            "exit_now_net_value_bps": 10.0,
        }
        quote.update(quote_overrides)
        return {
            "mint": "mint1", "position_id": "position-1",
            "observed_slot": 100, "exit_quote_evidence": quote,
        }

    def test_estimator_registry_is_empty_by_default_and_unapproved_estimator_abstains(self):
        with patch.dict(APPROVED_NET_UTILITY_ESTIMATORS, {}, clear=True):
            result = validate_net_utility_evidence(
                self.evidence(), purpose=ENTRY_PURPOSE,
                decision_as_of_ms=5000, minimum_holdout_mints=30)
        self.assertEqual(result["status"], "abstain")
        self.assertIn("estimator_not_independently_approved", result["reason_codes"])

    def test_estimator_approval_is_bound_to_exact_report_dataset_and_policy(self):
        with patch.dict(APPROVED_NET_UTILITY_ESTIMATORS, {
            ("deterministic-prior-only", "v1"): {
                **APPROVED_NET_UTILITY_ESTIMATORS[("deterministic-prior-only", "v1")],
                "calibration_report_sha256": "e" * 64,
            }}):
            result = validate_net_utility_evidence(
                self.evidence(), purpose=ENTRY_PURPOSE,
                decision_as_of_ms=5000, minimum_holdout_mints=30)
        self.assertEqual(result["status"], "abstain")
        self.assertIn("estimator_approval_binding_mismatch:calibration_report_sha256",
                      result["reason_codes"])

    def test_uncalibrated_positive_estimate_cannot_authorize_entry(self):
        result = evaluate_entry_with_evidence(
            utility_evidence=self.evidence(calibration_status="not_calibrated"),
            decision_as_of_ms=5000, minimum_holdout_mints=30,
            security_decision="eligible_for_strategy_screen",
            sellability_status="pass", regime_state="organic_expansion",
            execution_cost_status="pass", capacity_available=True,
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("estimator_not_calibrated", result["reason_codes"])

    def test_ai_or_self_learning_estimators_cannot_authorize_decisions(self):
        for changes, expected in (
            ({"decision_mode": "ai"}, "decision_mode_not_deterministic"),
            ({"estimator_family": "neural_network"}, "estimator_family_not_deterministic"),
            ({"online_learning": True}, "online_learning_must_be_disabled"),
            ({"automatic_retraining": True}, "automatic_retraining_must_be_disabled"),
            ({"policy_self_modification": True}, "policy_self_modification_must_be_disabled"),
        ):
            result = validate_net_utility_evidence(
                self.evidence(**changes), purpose=ENTRY_PURPOSE,
                decision_as_of_ms=5000, minimum_holdout_mints=30)
            self.assertEqual(result["status"], "abstain")
            self.assertIn(expected, result["reason_codes"])

    def test_reserve_mark_proxy_cannot_authorize_entry(self):
        row = self.evidence(measurement_basis="constant_product_reserve_mark")
        result = validate_net_utility_evidence(
            row, purpose=ENTRY_PURPOSE, decision_as_of_ms=5000,
            minimum_holdout_mints=30)
        self.assertEqual(result["status"], "abstain")
        self.assertIn("measurement_basis_not_executable", result["reason_codes"])

    def test_every_material_execution_cost_component_is_required(self):
        row = self.evidence()
        row["net_cost_coverage"]["latency_adverse_selection"] = False
        result = validate_net_utility_evidence(
            row, purpose=ENTRY_PURPOSE, decision_as_of_ms=5000,
            minimum_holdout_mints=30)
        self.assertEqual(result["status"], "abstain")
        self.assertIn("net_cost_component_missing:latency_adverse_selection",
                      result["reason_codes"])

    def test_training_and_holdout_must_be_chronological_and_disjoint(self):
        row = self.evidence(trained_through_ms=1200)
        result = validate_net_utility_evidence(
            row, purpose=ENTRY_PURPOSE, decision_as_of_ms=5000,
            minimum_holdout_mints=30)
        self.assertIn("training_overlaps_holdout", result["reason_codes"])
        row = self.evidence(mint_disjoint=False)
        result = validate_net_utility_evidence(
            row, purpose=ENTRY_PURPOSE, decision_as_of_ms=5000,
            minimum_holdout_mints=30)
        self.assertIn("mint_disjoint_not_proven", result["reason_codes"])

    def test_holdout_must_be_complete_and_have_enough_resolved_mints(self):
        row = self.evidence(holdout_end_ms=5100)
        result = validate_net_utility_evidence(
            row, purpose=ENTRY_PURPOSE, decision_as_of_ms=5000,
            minimum_holdout_mints=30)
        self.assertIn("holdout_not_complete_as_of_decision", result["reason_codes"])
        row = self.evidence(resolved_holdout_mint_count=12)
        result = validate_net_utility_evidence(
            row, purpose=ENTRY_PURPOSE, decision_as_of_ms=5000,
            minimum_holdout_mints=30)
        self.assertIn("resolved_holdout_sample_too_small", result["reason_codes"])

    def test_evidence_must_match_exact_decision_as_of_time(self):
        result = validate_net_utility_evidence(
            self.evidence(), purpose=ENTRY_PURPOSE, decision_as_of_ms=5001,
            minimum_holdout_mints=30)
        self.assertIn("utility_evidence_not_current_as_of", result["reason_codes"])

    def test_positive_validated_net_lower_bound_can_pass_all_entry_gates(self):
        result = evaluate_entry_with_evidence(
            utility_evidence=self.evidence(), decision_as_of_ms=5000,
            minimum_holdout_mints=30,
            security_decision="eligible_for_strategy_screen",
            sellability_status="pass", regime_state="organic_expansion",
            execution_cost_status="pass", capacity_available=True,
        )
        self.assertEqual(result["action"], "enter")
        self.assertEqual(result["utility_evidence"]["lower_bound_bps"], 10.0)

    def test_nonpositive_validated_lower_bound_monitors_not_enters(self):
        result = evaluate_entry_with_evidence(
            utility_evidence=self.evidence(lower_bound_bps=0.0),
            decision_as_of_ms=5000, minimum_holdout_mints=30,
            security_decision="eligible_for_strategy_screen",
            sellability_status="pass", regime_state="organic_expansion",
            execution_cost_status="pass", capacity_available=True,
        )
        self.assertEqual(result["action"], "monitor")

    def test_exit_uses_validated_continuation_against_executable_exit_now(self):
        result = evaluate_exit_with_evidence(
            utility_evidence=self.evidence(
                purpose=CONTINUATION_PURPOSE, lower_bound_bps=5.0),
            decision_as_of_ms=5000, minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=False,
            executable_exit_status="pass", exit_now_net_value=0.001,
            **self.exit_quote_kwargs(),
        )
        self.assertEqual(result["action"], "exit")

    def test_unvalidated_continuation_abstains_instead_of_holding_by_default(self):
        result = evaluate_exit_with_evidence(
            utility_evidence=self.evidence(
                purpose=CONTINUATION_PURPOSE, calibration_status="not_calibrated"),
            decision_as_of_ms=5000, minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=False,
            executable_exit_status="pass", exit_now_net_value=0.001,
            **self.exit_quote_kwargs(),
        )
        self.assertEqual(result["action"], "abstain")

    def test_selective_entry_requires_market_wallet_and_net_edge_gates(self):
        result = evaluate_selective_entry(
            market_snapshot=self.market_snapshot(),
            wallet_intelligence_snapshot=self.wallet_snapshot(),
            mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0, utility_evidence=self.evidence(),
            minimum_holdout_mints=30,
            **self.gate_evidence(),
        )
        self.assertEqual(result["action"], "enter")
        self.assertTrue(result["wallet_intelligence_recorded"])
        self.assertEqual(result["candidate_screen"]["market_cap_usd"], 7500.0)

    def test_selective_entry_does_not_override_market_cap_or_launch_age_filters(self):
        high_cap = self.market_snapshot()
        high_cap["features"]["market_cap_usd"] = 15000.0
        args = dict(
            wallet_intelligence_snapshot=self.wallet_snapshot(),
            mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0, utility_evidence=self.evidence(),
            minimum_holdout_mints=30,
            **self.gate_evidence(),
        )
        result = evaluate_selective_entry(market_snapshot=high_cap, **args)
        self.assertEqual(result["action"], "monitor")
        old_launch = self.market_snapshot()
        old_launch["launch_time_ms"] = 1000
        result = evaluate_selective_entry(
            market_snapshot=old_launch, max_entry_age_ms=500, **args)
        self.assertEqual(result["action"], "reject")

    def test_selective_entry_abstains_on_future_wallet_context(self):
        wallet = self.wallet_snapshot(as_of_ms=5001)
        result = evaluate_selective_entry(
            market_snapshot=self.market_snapshot(),
            wallet_intelligence_snapshot=wallet,
            mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0, utility_evidence=self.evidence(),
            minimum_holdout_mints=30,
            **self.gate_evidence(),
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("wallet_intelligence_not_point_in_time", result["reason_codes"])


    def test_selective_entry_rejects_stale_execution_reference_even_if_status_says_pass(self):
        gates = self.gate_evidence()
        gates["execution_evidence"]["execution_reference_as_of_ms"] = 4999
        result = evaluate_selective_entry(
            market_snapshot=self.market_snapshot(),
            wallet_intelligence_snapshot=self.wallet_snapshot(),
            mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0, utility_evidence=self.evidence(),
            minimum_holdout_mints=30, **gates,
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("execution_reference_not_decision_time", result["reason_codes"])

    def test_selective_entry_rejects_capacity_evidence_for_another_mint(self):
        gates = self.gate_evidence()
        gates["portfolio_evidence"]["mint"] = "other-mint"
        result = evaluate_selective_entry(
            market_snapshot=self.market_snapshot(),
            wallet_intelligence_snapshot=self.wallet_snapshot(),
            mint="mint1", decision_as_of_ms=5000, observed_slot=100,
            minimum_volume_usd=1000.0, utility_evidence=self.evidence(),
            minimum_holdout_mints=30, **gates,
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("portfolio_evidence_mint_mismatch", result["reason_codes"])

    def test_exit_quote_requires_exact_decision_slot(self):
        for quote_slot in (99, 101):
            kwargs = self.exit_quote_kwargs()
            kwargs["exit_quote_evidence"]["as_of_slot"] = quote_slot
            result = evaluate_exit_with_evidence(
                utility_evidence=self.evidence(
                    purpose=CONTINUATION_PURPOSE, lower_bound_bps=5.0),
                decision_as_of_ms=5000, minimum_holdout_mints=30,
                position_open=True, emergency_invalidation=True,
                **kwargs,
            )
            self.assertEqual(result["action"], "abstain")
            self.assertIn("exit_quote_slot_mismatch", result["reason_codes"])

    def test_emergency_exit_needs_quote_but_not_calibrated_continuation(self):
        invalid = self.evidence(
            purpose=CONTINUATION_PURPOSE, calibration_status="not_calibrated")
        result = evaluate_exit_with_evidence(
            utility_evidence=invalid, decision_as_of_ms=5000,
            minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=True,
            executable_exit_status="pass", exit_now_net_value=None,
            **self.exit_quote_kwargs(),
        )
        self.assertEqual(result["action"], "exit")
        result = evaluate_exit_with_evidence(
            utility_evidence=invalid, decision_as_of_ms=5000,
            minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=True,
            executable_exit_status="missing", exit_now_net_value=None,
            **self.exit_quote_kwargs(as_of_ms=4999),
        )
        self.assertEqual(result["action"], "abstain")


    def test_dynamic_exit_rejects_quote_for_another_position(self):
        quote = self.exit_quote_kwargs()["exit_quote_evidence"]
        quote["position_id"] = "different-position"
        result = evaluate_exit_with_evidence(
            utility_evidence=self.evidence(purpose=CONTINUATION_PURPOSE),
            decision_as_of_ms=5000, minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=False,
            executable_exit_status="pass", exit_now_net_value=999.0,
            mint="mint1", position_id="position-1", observed_slot=100,
            exit_quote_evidence=quote,
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("exit_quote_position_mismatch", result["reason_codes"])

    def test_no_position_does_not_require_quote_or_continuation_evidence(self):
        result = evaluate_exit_with_evidence(
            utility_evidence=None, decision_as_of_ms=5000,
            minimum_holdout_mints=30, position_open=False,
            emergency_invalidation=False,
        )
        self.assertEqual(result["action"], "no_position")

    def test_dynamic_exit_has_no_maximum_hold_or_minimum_hold_parameter(self):
        result = evaluate_exit_with_evidence(
            utility_evidence=self.evidence(
                purpose=CONTINUATION_PURPOSE, lower_bound_bps=20.0),
            decision_as_of_ms=5000, minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=False,
            executable_exit_status="pass", exit_now_net_value=0.001,
            **self.exit_quote_kwargs(),
        )
        self.assertEqual(result["action"], "hold")


if __name__ == "__main__":
    unittest.main()
