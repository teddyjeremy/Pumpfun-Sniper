import unittest

from analysis.dynamic_regime_experts import infer_regimes
from analysis.dynamic_strategy_market_snapshot import MARKET_STATE_SCHEMA, SOL_MINT, _REQUIRED
from analysis.integrated_rule_strategy import (
    ENTRY_FAMILY_SCHEMA, FLOW_EXIT_SCHEMA, classify_entry_families,
    evaluate_flow_exhaustion, evaluate_integrated_entry,
)


def market_snapshot():
    features = {
        "market_cap_usd": 7500.0, "volume_since_launch_usd": 1500.0,
        "volume_last_30s_usd": 300.0, "quote_reserve_raw": "10000000000",
        "token_reserve_raw": "100000000000",
        "external_net_sol_flow_lamports": 200000000,
        "recent_5_external_net_sol_flow_lamports": 100000000,
        "creator_net_sell_lamports": 0,
        "normalized_external_net_sol_flow": 0.11,
        "normalized_recent_5_net_flow": 0.02,
        "recent_5_buy_count": 5, "recent_5_sell_count": 1,
        "unique_external_buyers": 6, "top_buyer_share": 0.4,
        "curve_progress": 0.2, "price_change_30s": 0.08,
        "realized_volatility_30s": 0.12,
    }
    return {
        "schema_version": MARKET_STATE_SCHEMA, "mint": "mint1",
        "launch_time_ms": 4000, "as_of_ms": 5000, "as_of_slot": 100,
        "quote_asset_mint": SOL_MINT, "quote_asset_decimals": 9,
        "source_manifest_sha256": "d" * 64,
        "usd_conversion_source": "point-in-time-price-index",
        "usd_conversion_as_of_ms": 4990,
        "features": features,
        "coverage": {key: "complete" for key in _REQUIRED},
    }


def wallet_snapshot():
    features = {
        "creator_prior_launch_count": 2, "creator_net_sell_sol": 0.0,
        "creator_sell_pressure_ratio": 0.0, "early_wallet_concentration": 0.2,
        "top_buyer_share": 0.4, "known_sniper_buy_share": 0.0,
        "fresh_wallet_buy_share": 0.3, "repeat_wallet_buy_share": 0.4,
        "linked_creator_wallet_count": 0, "cross_mint_history_coverage": 0.8,
        "wallet_graph_cluster_count": 0,
    }
    return {
        "schema_version": "pumpfun-wallet-intelligence-v1", "mint": "mint1",
        "as_of_ms": 4900, "as_of_slot": 99,
        "source_manifest_sha256": "a" * 64, "wallet_set_sha256": "b" * 64,
        "features": features, "coverage": {key: "complete" for key in features},
    }


def z_features():
    return {
        "net_buy_depth": 3.0, "buy_acceleration": 3.0,
        "unique_buyer_rate": 3.0, "price_impact": 2.0,
        "sell_depth": -2.0, "creator_net_sell": -1.0,
        "effective_buyers": 2.0, "wallet_recurrence": 1.0,
        "top_buyer_share": -1.0,
    }


def family_evidence():
    return {
        "schema_version": ENTRY_FAMILY_SCHEMA, "mint": "mint1",
        "as_of_ms": 5000, "as_of_slot": 100,
        "source_manifest_sha256": "c" * 64, "families": {},
    }


class IntegratedRuleStrategyTests(unittest.TestCase):
    def test_impulse_family_requires_flow_price_and_causal_flow_confirmation(self):
        result = classify_entry_families(
            market_snapshot=market_snapshot(), wallet_snapshot=wallet_snapshot(),
            causal_z_features=z_features(), supplemental_evidence=family_evidence())
        self.assertEqual(result["impulse_continuation"]["status"], "pass")
        self.assertEqual(result["post_sell_absorption"]["status"], "unknown")
        self.assertEqual(result["pullback_reclaim"]["status"], "unknown")

    def test_impulse_does_not_hard_gate_raw_buyer_count_or_concentration(self):
        market = market_snapshot()
        market["features"]["unique_external_buyers"] = 1
        market["features"]["top_buyer_share"] = 1.0
        result = classify_entry_families(
            market_snapshot=market, wallet_snapshot=wallet_snapshot(),
            causal_z_features=z_features(), supplemental_evidence=family_evidence())
        self.assertEqual(result["impulse_continuation"]["status"], "pass")
        self.assertEqual(result["impulse_continuation"]["diagnostics"]["raw_unique_external_buyers"], 1)
        self.assertEqual(result["impulse_continuation"]["diagnostics"]["top_buyer_share"], 1.0)

    def test_negative_breadth_z_scores_are_context_not_universal_vetoes(self):
        z = z_features()
        z["unique_buyer_rate"] = -0.8
        z["effective_buyers"] = -0.9
        result = classify_entry_families(
            market_snapshot=market_snapshot(), wallet_snapshot=wallet_snapshot(),
            causal_z_features=z, supplemental_evidence=family_evidence())
        impulse = result["impulse_continuation"]
        self.assertEqual(impulse["status"], "pass")
        self.assertEqual(impulse["diagnostics"]["unique_buyer_rate_z"], -0.8)
        self.assertEqual(impulse["diagnostics"]["effective_buyers_z"], -0.9)
        self.assertTrue(impulse["diagnostics"]["breadth_context_complete"])

    def test_missing_impulse_feature_is_unknown_not_zero(self):
        z = z_features()
        del z["price_impact"]
        result = classify_entry_families(
            market_snapshot=market_snapshot(), wallet_snapshot=wallet_snapshot(),
            causal_z_features=z, supplemental_evidence=family_evidence())
        self.assertEqual(result["impulse_continuation"]["status"], "unknown")

    def test_absorption_requires_all_causal_confirmation_fields(self):
        evidence = family_evidence()
        values = {
            "sell_burst_depth_z": 2.0, "absorption_ratio": 1.2,
            "post_sell_low_held": True, "price_response_efficiency_z": 1.0,
            "seller_acceleration_z": -0.5, "post_initiator_flow_z": 0.5,
            "signal_fresh": True,
        }
        evidence["families"] = {"post_sell_absorption": {
            "features": values, "coverage": {key: "complete" for key in values},
        }}
        result = classify_entry_families(
            market_snapshot=market_snapshot(), wallet_snapshot=wallet_snapshot(),
            causal_z_features={}, supplemental_evidence=evidence)
        self.assertEqual(result["post_sell_absorption"]["status"], "pass")

    def test_pullback_reclaim_needs_every_confirmation(self):
        evidence = family_evidence()
        values = {
            "prior_impulse_confirmed": True,
            "pullback_within_volatility_band": True,
            "structure_low_held": True, "reclaim_confirmed": True,
            "flow_reaccelerated": True, "signal_fresh": True,
        }
        evidence["families"] = {"pullback_reclaim": {
            "features": values, "coverage": {key: "complete" for key in values},
        }}
        result = classify_entry_families(
            market_snapshot=market_snapshot(), wallet_snapshot=wallet_snapshot(),
            causal_z_features={}, supplemental_evidence=evidence)
        self.assertEqual(result["pullback_reclaim"]["status"], "pass")

    def test_five_event_flow_exit_requires_verified_order_and_creator_attribution(self):
        evidence = {
            "schema_version": FLOW_EXIT_SCHEMA, "mint": "mint1",
            "position_id": "position1", "as_of_ms": 6000, "as_of_slot": 101,
            "chain_component_id": "component1",
            "entry_chain_component_id": "component1",
            "chain_position": 8, "entry_chain_position": 2,
            "window_event_count": 5, "window_external_sell_count": 2, "event_order_verified": True,
            "creator_attribution_complete": True,
            "reserve_chain_continuity": True,
            "external_net_sol_flow_lamports": -1,
            "source_manifest_sha256": "e" * 64,
        }
        result = evaluate_flow_exhaustion(
            evidence=evidence, mint="mint1", position_id="position1",
            decision_as_of_ms=6000, observed_slot=101)
        self.assertEqual(result["status"], "exit_candidate")


    def test_supplemental_family_evidence_must_match_exact_decision_slot(self):
        for evidence_slot in (99, 101):
            evidence = family_evidence()
            evidence["as_of_slot"] = evidence_slot
            result = classify_entry_families(
                market_snapshot=market_snapshot(), wallet_snapshot=wallet_snapshot(),
                causal_z_features=z_features(), supplemental_evidence=evidence)
            self.assertEqual(result["impulse_continuation"]["status"], "pass")
            self.assertEqual(result["post_sell_absorption"]["status"], "unknown")
            self.assertEqual(result["pullback_reclaim"]["status"], "unknown")
            self.assertIn(
                "entry_family_slot_mismatch",
                result["post_sell_absorption"]["reason_codes"])

    def test_pressure_route_exposes_strict_and_broad_evidence_tiers(self):
        market = market_snapshot()
        result = classify_entry_families(
            market_snapshot=market, wallet_snapshot=wallet_snapshot(),
            causal_z_features=z_features(), supplemental_evidence=family_evidence())
        self.assertEqual(result["impulse_continuation"]["pressure_tier"], "strict")
        market["features"]["normalized_external_net_sol_flow"] = 0.09
        result = classify_entry_families(
            market_snapshot=market, wallet_snapshot=wallet_snapshot(),
            causal_z_features=z_features(), supplemental_evidence=family_evidence())
        self.assertEqual(result["impulse_continuation"]["pressure_tier"], "broad")
        market["features"]["normalized_external_net_sol_flow"] = 0.07
        result = classify_entry_families(
            market_snapshot=market, wallet_snapshot=wallet_snapshot(),
            causal_z_features=z_features(), supplemental_evidence=family_evidence())
        self.assertNotEqual(result["impulse_continuation"]["status"], "pass")

    def test_flow_exit_requires_exact_decision_slot(self):
        for evidence_slot in (100, 102):
            evidence = {
                "schema_version": FLOW_EXIT_SCHEMA, "mint": "mint1",
                "position_id": "position1", "as_of_ms": 6000,
                "as_of_slot": evidence_slot,
                "chain_component_id": "component1",
                "entry_chain_component_id": "component1",
                "chain_position": 8, "entry_chain_position": 2,
                "window_event_count": 5, "window_external_sell_count": 2,
                "event_order_verified": True, "creator_attribution_complete": True,
                "reserve_chain_continuity": True,
                "external_net_sol_flow_lamports": -1,
                "source_manifest_sha256": "e" * 64,
            }
            result = evaluate_flow_exhaustion(
                evidence=evidence, mint="mint1", position_id="position1",
                decision_as_of_ms=6000, observed_slot=101)
            self.assertEqual(result["status"], "abstain")
            self.assertIn("flow_exit_slot_mismatch", result["reason_codes"])

    def test_flow_exit_requires_two_external_sells(self):
        evidence = {
            "schema_version": FLOW_EXIT_SCHEMA, "mint": "mint1",
            "position_id": "position1", "as_of_ms": 6000, "as_of_slot": 101,
            "chain_component_id": "component1",
            "entry_chain_component_id": "component1",
            "chain_position": 8, "entry_chain_position": 2,
            "window_event_count": 5, "window_external_sell_count": 1,
            "event_order_verified": True, "creator_attribution_complete": True,
            "reserve_chain_continuity": True,
            "external_net_sol_flow_lamports": -1,
            "source_manifest_sha256": "e" * 64,
        }
        result = evaluate_flow_exhaustion(
            evidence=evidence, mint="mint1", position_id="position1",
            decision_as_of_ms=6000, observed_slot=101)
        self.assertEqual(result["status"], "abstain")
        self.assertIn("flow_exit_requires_two_external_sells", result["reason_codes"])

    def test_five_event_flow_exit_abstains_on_unverified_creator_attribution(self):
        evidence = {
            "schema_version": FLOW_EXIT_SCHEMA, "mint": "mint1",
            "position_id": "position1", "as_of_ms": 6000, "as_of_slot": 101,
            "chain_component_id": "component1",
            "entry_chain_component_id": "component1",
            "chain_position": 8, "entry_chain_position": 2,
            "window_event_count": 5, "event_order_verified": True,
            "creator_attribution_complete": False,
            "reserve_chain_continuity": True,
            "external_net_sol_flow_lamports": -1,
            "source_manifest_sha256": "e" * 64,
        }
        result = evaluate_flow_exhaustion(
            evidence=evidence, mint="mint1", position_id="position1",
            decision_as_of_ms=6000, observed_slot=101)
        self.assertEqual(result["status"], "abstain")
        self.assertIn("flow_exit_creator_attribution_incomplete", result["reason_codes"])

    def test_integrated_entry_never_bypasses_empty_estimator_approval_registry(self):
        result = evaluate_integrated_entry(
            market_snapshot=market_snapshot(),
            wallet_intelligence_snapshot=wallet_snapshot(),
            causal_z_features=z_features(),
            entry_family_evidence=family_evidence(),
            security_evidence={}, execution_evidence={}, portfolio_evidence={},
            utility_evidence={}, mint="mint1", decision_as_of_ms=5000,
            observed_slot=100, minimum_volume_usd=1000.0,
            minimum_holdout_mints=30,
        )
        self.assertIn(result["action"], {"abstain", "monitor"})
        self.assertNotEqual(result["action"], "enter")
        self.assertIn("impulse_continuation", result.get("eligible_entry_families", []))


    def test_batch_runner_writes_one_decision_per_input_and_summary(self):
        import json
        import tempfile
        from pathlib import Path
        from analysis.integrated_rule_strategy_batch import run_batch

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.jsonl"
            output = root / "decisions.jsonl"
            summary = root / "summary.json"
            source.write_text(json.dumps({
                "decision_id": "d1", "mint": "mint1",
                "decision_type": "unknown",
                "decision_as_of_ms": 1000, "observed_slot": 5,
            }) + "\n", encoding="utf-8")
            result = run_batch(source, output, summary)
            rows = [json.loads(line) for line in output.read_text().splitlines()]
            self.assertEqual(result["total_records"], 1)
            self.assertEqual(result["action_counts"], {"abstain": 1})
            self.assertEqual(rows[0]["decision"]["reason_codes"], ["decision_type_unknown"])
            self.assertFalse(result["live_execution_enabled"])


if __name__ == "__main__":
    unittest.main()
