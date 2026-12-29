import unittest

from analysis.dynamic_strategy_evidence_gate import (
    EVIDENCE_SCHEMA, ENTRY_PURPOSE, CONTINUATION_PURPOSE,
    REQUIRED_NET_COSTS, validate_net_utility_evidence,
    evaluate_entry_with_evidence, evaluate_exit_with_evidence,
)


class DynamicStrategyEvidenceGateTests(unittest.TestCase):
    def evidence(self, purpose=ENTRY_PURPOSE, **overrides):
        row = {
            "schema_version": EVIDENCE_SCHEMA,
            "purpose": purpose,
            "estimator_id": "deterministic-prior-only",
            "estimator_version": "v1",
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
        )
        self.assertEqual(result["action"], "exit")

    def test_unvalidated_continuation_abstains_instead_of_holding_by_default(self):
        result = evaluate_exit_with_evidence(
            utility_evidence=self.evidence(
                purpose=CONTINUATION_PURPOSE, calibration_status="not_calibrated"),
            decision_as_of_ms=5000, minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=False,
            executable_exit_status="pass", exit_now_net_value=0.001,
        )
        self.assertEqual(result["action"], "abstain")

    def test_emergency_exit_needs_quote_but_not_calibrated_continuation(self):
        invalid = self.evidence(
            purpose=CONTINUATION_PURPOSE, calibration_status="not_calibrated")
        result = evaluate_exit_with_evidence(
            utility_evidence=invalid, decision_as_of_ms=5000,
            minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=True,
            executable_exit_status="pass", exit_now_net_value=None,
        )
        self.assertEqual(result["action"], "exit")
        result = evaluate_exit_with_evidence(
            utility_evidence=invalid, decision_as_of_ms=5000,
            minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=True,
            executable_exit_status="missing", exit_now_net_value=None,
        )
        self.assertEqual(result["action"], "abstain")

    def test_dynamic_exit_has_no_maximum_hold_or_minimum_hold_parameter(self):
        result = evaluate_exit_with_evidence(
            utility_evidence=self.evidence(
                purpose=CONTINUATION_PURPOSE, lower_bound_bps=20.0),
            decision_as_of_ms=5000, minimum_holdout_mints=30,
            position_open=True, emergency_invalidation=False,
            executable_exit_status="pass", exit_now_net_value=0.001,
        )
        self.assertEqual(result["action"], "hold")


if __name__ == "__main__":
    unittest.main()
