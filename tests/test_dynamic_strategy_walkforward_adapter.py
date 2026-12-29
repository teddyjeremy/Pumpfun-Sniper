import unittest
from unittest.mock import patch

from analysis import dynamic_strategy_walkforward_adapter as adapter
from analysis.dynamic_strategy_walkforward_adapter import (
    evaluate_snapshot_entry, evaluate_snapshot_entry_with_reservation,
)
from analysis.dynamic_strategy_portfolio_reservations import PortfolioReservationController


class DynamicStrategyWalkforwardAdapterTests(unittest.TestCase):
    def context(self):
        return {
            # These legacy top-level booleans are deliberately ignored.
            "security_decision": "eligible_for_strategy_screen",
            "sellability_status": "pass",
            "execution_cost_status": "pass",
            "capacity_available": True,
            "gate_evidence": {
                "schema_version": "pumpfun-strategy-gate-evidence-v1",
                "provider_id": "synthetic-gate-fixture",
                "provider_version": "1",
                "validation_id": "gate-fixture-validation",
                "validation_report_sha256": "b" * 64,
                "snapshot_ms": 10000,
                "security_evidence_id": "security-fixture-1",
                "sellability_evidence_id": "sell-fixture-1",
                "execution_evidence_id": "execution-fixture-1",
                "portfolio_reservation_id": "reservation-fixture-1",
                "security_decision": "eligible_for_strategy_screen",
                "sellability_status": "pass",
                "execution_cost_status": "pass",
                "capacity_available": True,
            },
            "gross_edge_forecast": {
                "schema_version": "pumpfun-gross-edge-forecast-v1",
                "method_id": "synthetic-contract-fixture",
                "method_version": "1",
                "validation_id": "fixture-validation",
                "validation_protocol": "unit-test-only",
                "validation_report_sha256": "a" * 64,
                "training_dataset_id": "training-fixture",
                "validation_dataset_id": "holdout-fixture",
                "calibration_status": "validated",
                "entry_authorization": True,
                "unit": "stake_bps",
                "holdout_mints": 10,
                "as_of_ms": 9000,
                "estimate_bps": 400.0,
            },
            "utility_inputs": {
                "expected_gross_edge_bps": 400.0,
                "protocol_fee_bps": 100.0, "creator_fee_bps": 0.0,
                "entry_impact_bps": 20.0, "exit_impact_bps": 30.0,
                "entry_slippage_bps": 10.0, "exit_slippage_bps": 10.0,
                "delay_adverse_bps": 15.0, "uncertainty_sd_bps": 10.0,
                "network_fee_entry_lamports": 5000,
                "network_fee_exit_lamports": 5000, "stake_lamports": 1_000_000,
            },
        }

    def cost_evidence(self, context):
        inputs = context["utility_inputs"]
        fields = (
            "protocol_fee_bps", "creator_fee_bps", "entry_impact_bps",
            "exit_impact_bps", "entry_slippage_bps", "exit_slippage_bps",
            "delay_adverse_bps", "network_fee_entry_lamports",
            "network_fee_exit_lamports", "uncertainty_sd_bps",
        )
        sources = {
            field: {
                "source_kind": (
                    "protocol_fee_schedule" if field == "protocol_fee_bps" else
                    "creator_fee_schedule" if field == "creator_fee_bps" else
                    "executable_quote" if "impact" in field or "slippage" in field else
                    "latency_model" if field == "delay_adverse_bps" else
                    "uncertainty_calibration" if field == "uncertainty_sd_bps" else
                    "network_fee_quote"
                ),
                "source_ref": "fixture-" + field,
                "value": inputs.get(field, 0),
                "observed_at": "2026-12-29T06:59:58+03:00",
                "expires_at": "2026-12-29T07:00:05+03:00",
            } for field in fields
        }
        return {
            "schema_version": "pumpfun-execution-cost-evidence-v1",
            "mint": "Mint111", "quote_mint": "So111",
            "stake_lamports": inputs["stake_lamports"],
            "route_program_ids": ["Router111", "Pool111"],
            "snapshot_ms": 10000,
            "provider_id": "synthetic-cost-fixture", "provider_version": "1",
            "validation_id": "cost-fixture-validation",
            "validation_report_sha256": "c" * 64,
            "quote_or_measurement_id": "fixture-quote-1",
            "values": {field: inputs.get(field, 0) for field in fields},
            "sources": sources,
        }

    def row(self, context=None):
        actual_context = self.context() if context is None else context
        actual_context.setdefault("execution_cost_evidence", self.cost_evidence(actual_context))
        return {
            "snapshot_ms": 10000,
            "execution_context": {
                "mint": "Mint111", "quote_mint": "So111",
                "stake_lamports": actual_context["utility_inputs"]["stake_lamports"],
                "route_program_ids": ["Router111", "Pool111"],
                "snapshot_ms": 10000,
                "evaluated_at": "2026-12-29T07:00:00+03:00",
            },
            "strategy_context": actual_context,
        }

    def model_approval(self, forecast):
        return {
            "validation_id": forecast["validation_id"],
            "validation_protocol": forecast["validation_protocol"],
            "validation_report_sha256": forecast["validation_report_sha256"],
            "training_dataset_id": forecast["training_dataset_id"],
            "validation_dataset_id": forecast["validation_dataset_id"],
            "minimum_holdout_mints": 10,
        }

    def gate_approval(self, evidence):
        return {
            "validation_id": evidence["validation_id"],
            "validation_report_sha256": evidence["validation_report_sha256"],
        }

    def cost_approval(self, evidence):
        return {
            "validation_id": evidence["validation_id"],
            "validation_report_sha256": evidence["validation_report_sha256"],
        }

    def approved_registries(self, context):
        cost_evidence = context.get("execution_cost_evidence")
        if cost_evidence is None:
            cost_evidence = self.cost_evidence(context)
        return (
            patch.dict(adapter.APPROVED_GROSS_EDGE_MODELS, {
                ("synthetic-contract-fixture", "1"):
                    self.model_approval(context["gross_edge_forecast"])
            }),
            patch.dict(adapter.APPROVED_STRATEGY_GATE_PROVIDERS, {
                ("synthetic-gate-fixture", "1"):
                    self.gate_approval(context["gate_evidence"])
            }),
            patch.dict(adapter.APPROVED_EXECUTION_COST_PROVIDERS, {
                ("synthetic-cost-fixture", "1"):
                    self.cost_approval(cost_evidence)
            }),
        )

    def test_missing_context_abstains(self):
        result = evaluate_snapshot_entry({"features": {}, "snapshot_ms": 10000}, "organic_expansion")
        self.assertEqual(result["action"], "abstain")

    def test_legacy_expert_utility_is_not_promoted(self):
        result = evaluate_snapshot_entry({"lower_confidence_utility": 99.0}, "organic_expansion")
        self.assertEqual(result["action"], "abstain")

    def test_unversioned_raw_utility_scalar_is_rejected(self):
        result = evaluate_snapshot_entry(
            {"snapshot_ms": 10000, "strategy_context": {
                "security_decision": "eligible_for_strategy_screen",
                "sellability_status": "pass", "execution_cost_status": "pass",
                "capacity_available": True, "entry_utility_lcb": 99.0,
            }}, "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("unversioned_utility_estimate_rejected", result["utility"]["reason_codes"])

    def test_self_asserted_validation_cannot_authorize_entry(self):
        result = evaluate_snapshot_entry(self.row(), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("gross_edge_model_not_in_approved_registry", result["utility"]["reason_codes"])

    def test_boolean_gate_claims_cannot_authorize_entry(self):
        context = self.context()
        context.pop("gate_evidence")
        # Even with a registered forecast and positive arithmetic, raw booleans
        # cannot substitute for a reviewed gate-evidence provider.
        with patch.dict(adapter.APPROVED_GROSS_EDGE_MODELS, {
            ("synthetic-contract-fixture", "1"): self.model_approval(context["gross_edge_forecast"])
        }), patch.dict(adapter.APPROVED_EXECUTION_COST_PROVIDERS, {
            ("synthetic-cost-fixture", "1"): self.cost_approval(self.cost_evidence(context))
        }):
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("strategy_gate_evidence_missing", result["reason_codes"])

    def test_registry_approved_forecast_and_gate_bundle_flow_through_contract(self):
        context = self.context()
        model_patch, gate_patch, cost_patch = self.approved_registries(context)
        with model_patch, gate_patch, cost_patch:
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("atomic_portfolio_reservation_not_verified", result["reason_codes"])
        self.assertEqual(result["utility"]["status"], "pass")
        self.assertGreater(result["utility"]["net_utility_lcb_bps"], 0)

    def test_atomic_reservation_is_required_and_bound_to_candidate(self):
        context = self.context()
        model_patch, gate_patch, cost_patch = self.approved_registries(context)
        controller = PortfolioReservationController(
            portfolio_id="paper-portfolio", max_open_positions=2,
            max_total_stake_lamports=2_000_000, max_position_stake_lamports=1_500_000,
        )
        with model_patch, gate_patch, cost_patch:
            result = evaluate_snapshot_entry_with_reservation(
                self.row(context), "organic_expansion",
                reservation_controller=controller, request_id="candidate-1",
                now_ms=10000, ttl_ms=1000,
            )
        self.assertEqual(result["action"], "enter")
        self.assertEqual(result["reservation_status"], "reserved_not_committed")
        self.assertEqual(result["reservation"]["mint"], "Mint111")
        self.assertEqual(controller.snapshot(now_ms=10000)["reserved_count"], 1)

    def test_arbitrary_caller_reservation_id_cannot_authorize_entry(self):
        context = self.context()
        model_patch, gate_patch, cost_patch = self.approved_registries(context)
        with model_patch, gate_patch, cost_patch:
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("atomic_portfolio_reservation_not_verified", result["reason_codes"])

    def test_custom_reservation_controller_cannot_self_assert_verification(self):
        class ForgedController:
            portfolio_id = "paper-portfolio"

            def snapshot(self, **kwargs):
                return {"status": "pass", "portfolio_version": 0}

            def reserve(self, **kwargs):
                return {"status": "pass", "reservation": {
                    "reservation_id": "forged", "mint": "Mint111",
                    "stake_lamports": 1_000_000, "portfolio_id": "paper-portfolio",
                    "status": "reserved",
                }}

            def inspect_reservation(self, **kwargs):
                return {"status": "pass", "portfolio_version": 1,
                        "reservation": {"reservation_id": "forged"}}

        result = evaluate_snapshot_entry_with_reservation(
            self.row(), "organic_expansion", reservation_controller=ForgedController(),
            request_id="forged", now_ms=10000, ttl_ms=1000,
        )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("portfolio_controller_missing_or_untrusted", result["reason_codes"])

    def test_unapproved_gate_evidence_cannot_temporarily_consume_capacity(self):
        context = self.context()
        model_patch, _, cost_patch = self.approved_registries(context)
        controller = PortfolioReservationController(
            portfolio_id="paper-portfolio", max_open_positions=1,
            max_total_stake_lamports=2_000_000, max_position_stake_lamports=1_500_000,
        )
        with model_patch, cost_patch:
            result = evaluate_snapshot_entry_with_reservation(
                self.row(context), "organic_expansion",
                reservation_controller=controller, request_id="unapproved-gate",
                now_ms=10000, ttl_ms=1000,
            )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("strategy_gate_provider_not_in_approved_registry",
                      result["reason_codes"])
        self.assertEqual(controller.snapshot(now_ms=10000)["reserved_count"], 0)

    def test_reservation_failure_abstains_without_entry(self):
        context = self.context()
        model_patch, gate_patch, cost_patch = self.approved_registries(context)
        controller = PortfolioReservationController(
            portfolio_id="paper-portfolio", max_open_positions=1,
            max_total_stake_lamports=1, max_position_stake_lamports=1,
        )
        with model_patch, gate_patch, cost_patch:
            result = evaluate_snapshot_entry_with_reservation(
                self.row(context), "organic_expansion",
                reservation_controller=controller, request_id="too-large",
                now_ms=10000, ttl_ms=1000,
            )
        self.assertEqual(result["action"], "abstain")
        self.assertIn("per_position_risk_limit_exceeded", result["reason_codes"])

    def test_registry_mismatch_abstains(self):
        context = self.context()
        forecast = context["gross_edge_forecast"]
        approval = self.model_approval(forecast)
        approval["validation_id"] = "different-validation"
        with patch.dict(adapter.APPROVED_GROSS_EDGE_MODELS,
                        {("synthetic-contract-fixture", "1"): approval}):
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("gross_edge_validation_evidence_not_approved", result["utility"]["reason_codes"])

    def test_gate_provider_registry_mismatch_abstains(self):
        context = self.context()
        evidence = context["gate_evidence"]
        approval = self.gate_approval(evidence)
        approval["validation_id"] = "different-validation"
        with patch.dict(adapter.APPROVED_STRATEGY_GATE_PROVIDERS,
                        {("synthetic-gate-fixture", "1"): approval}):
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("strategy_gate_validation_evidence_not_approved", result["reason_codes"])

    def test_gate_evidence_must_match_exact_snapshot(self):
        context = self.context()
        context["gate_evidence"]["snapshot_ms"] = 9999
        evidence = context["gate_evidence"]
        with patch.dict(adapter.APPROVED_STRATEGY_GATE_PROVIDERS, {
            ("synthetic-gate-fixture", "1"): self.gate_approval(evidence)
        }):
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("strategy_gate_evidence_not_same_snapshot", result["reason_codes"])

    def test_gate_evidence_requires_lineage_ids(self):
        context = self.context()
        context["gate_evidence"]["execution_evidence_id"] = ""
        evidence = context["gate_evidence"]
        with patch.dict(adapter.APPROVED_STRATEGY_GATE_PROVIDERS, {
            ("synthetic-gate-fixture", "1"): self.gate_approval(evidence)
        }):
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("strategy_gate_evidence_lineage_incomplete", result["reason_codes"])

    def test_model_output_with_entry_authorization_false_abstains(self):
        context = self.context()
        context["gross_edge_forecast"]["entry_authorization"] = False
        result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("gross_edge_forecast_not_authorized", result["utility"]["reason_codes"])

    def test_current_uncalibrated_gross_edge_output_abstains(self):
        context = self.context()
        context["gross_edge_forecast"]["calibration_status"] = "not_calibrated"
        context["gross_edge_forecast"]["entry_authorization"] = False
        result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("gross_edge_forecast_not_validated", result["utility"]["reason_codes"])

    def test_unvalidated_forecast_abstains(self):
        context = self.context()
        context["gross_edge_forecast"]["calibration_status"] = "exploratory"
        result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("gross_edge_forecast_not_validated", result["utility"]["reason_codes"])

    def test_future_forecast_abstains(self):
        context = self.context()
        context["gross_edge_forecast"]["as_of_ms"] = 10001
        result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("gross_edge_forecast_not_point_in_time", result["utility"]["reason_codes"])

    def test_forecast_value_mismatch_abstains(self):
        context = self.context()
        context["gross_edge_forecast"]["estimate_bps"] = 399.0
        result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("gross_edge_forecast_value_mismatch", result["utility"]["reason_codes"])

    def test_positive_gross_edge_but_negative_net_bound_does_not_enter(self):
        context = self.context()
        context["utility_inputs"]["expected_gross_edge_bps"] = 250.0
        context["gross_edge_forecast"]["estimate_bps"] = 250.0
        model_patch, gate_patch, cost_patch = self.approved_registries(context)
        controller = PortfolioReservationController(
            portfolio_id="paper-portfolio", max_open_positions=2,
            max_total_stake_lamports=2_000_000, max_position_stake_lamports=1_500_000,
        )
        with model_patch, gate_patch, cost_patch:
            result = evaluate_snapshot_entry_with_reservation(
                self.row(context), "organic_expansion",
                reservation_controller=controller, request_id="negative-net",
                now_ms=10000, ttl_ms=1000,
            )
        self.assertEqual(result["action"], "monitor")
        self.assertEqual(controller.snapshot(now_ms=10000)["reserved_count"], 0)
        self.assertLess(result["utility"]["net_utility_lcb_bps"], 0)

    def test_missing_utility_component_abstains(self):
        context = self.context()
        del context["utility_inputs"]["exit_impact_bps"]
        result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertEqual(result["utility"]["status"], "abstain")

    def test_cost_evidence_missing_abstains_even_with_other_approved_providers(self):
        context = self.context()
        model_patch, gate_patch, cost_patch = self.approved_registries(context)
        context["execution_cost_evidence"] = None
        with model_patch, gate_patch, cost_patch:
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("execution_cost_evidence_missing", result["utility"]["reason_codes"])

    def test_cost_provider_not_approved_abstains(self):
        context = self.context()
        context["execution_cost_evidence"] = self.cost_evidence(context)
        model_patch, gate_patch = self.approved_registries(context)[:2]
        with model_patch, gate_patch:
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("execution_cost_provider_not_in_approved_registry",
                      result["utility"]["reason_codes"])

    def test_cost_value_or_snapshot_mismatch_abstains(self):
        context = self.context()
        context["execution_cost_evidence"] = self.cost_evidence(context)
        context["execution_cost_evidence"]["values"]["entry_impact_bps"] += 1
        model_patch, gate_patch, cost_patch = self.approved_registries(context)
        with model_patch, gate_patch, cost_patch:
            result = evaluate_snapshot_entry(self.row(context), "organic_expansion")
        self.assertEqual(result["action"], "abstain")
        self.assertIn("execution_cost_entry_impact_bps_mismatch_or_invalid",
                      result["utility"]["reason_codes"])


if __name__ == "__main__":
    unittest.main()
