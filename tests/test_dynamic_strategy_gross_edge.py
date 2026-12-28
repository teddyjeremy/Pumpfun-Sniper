import json
import tempfile
import unittest
from pathlib import Path

from analysis.dynamic_strategy_gross_edge import (
    FEATURES, PriorOnlyGrossEdgeModel, build_label_rows, run_research, score_forecast,
)


def feature_values(value):
    return {name: float(value) for name in FEATURES}


class GrossEdgeResearchTests(unittest.TestCase):
    def test_model_requires_distinct_training_mints(self):
        rows = [
            {"mint": "one", "features": feature_values(1), "target_gross_edge_bps": 100.0}
            for _ in range(30)
        ]
        model = PriorOnlyGrossEdgeModel().fit(rows)
        prediction = model.predict(feature_values(1))
        self.assertEqual(len(model.rows), 1)
        self.assertEqual(prediction["status"], "abstain")
        self.assertEqual(prediction["reason"], "insufficient_distinct_training_mints")

    def test_model_uses_prior_training_scale_and_reports_uncalibrated(self):
        rows = [
            {"mint": f"train-{i}", "features": feature_values(float(i)),
             "target_gross_edge_bps": float(i * 10)}
            for i in range(25)
        ]
        model = PriorOnlyGrossEdgeModel().fit(rows)
        prediction = model.predict(feature_values(1.0))
        self.assertEqual(prediction["status"], "exploratory_uncalibrated")
        self.assertEqual(prediction["calibration_status"], "not_calibrated")
        self.assertEqual(prediction["neighbor_mints"], 20)
        self.assertEqual(len(set(prediction["neighbor_mint_ids"])), 20)

    def test_missing_feature_abstains(self):
        rows = [
            {"mint": f"train-{i}", "features": feature_values(float(i)),
             "target_gross_edge_bps": float(i)}
            for i in range(20)
        ]
        model = PriorOnlyGrossEdgeModel().fit(rows)
        query = feature_values(1)
        query["top_buyer_share"] = None
        self.assertEqual(model.predict(query)["status"], "abstain")

    def test_gross_label_uses_unfee_adjusted_entry_inventory_and_exit_mark(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            decisions = root / "decisions.jsonl"
            states = root / "states.jsonl"
            replay = root / "replay.jsonl"
            features = {
                "external_net_sol": 0.2, "external_buy_sol": 0.3,
                "external_sell_sol": 0.1, "unique_external_buyers": 3,
                "top_buyer_share": 0.4, "recent_5_event_external_net_sol": 0.1,
                "recent_5_event_external_buy_count": 3,
                "recent_5_event_external_sell_count": 2,
                "launch_creator_net_sell_sol": 0.01,
                "reserve_spot_price_change": 0.2, "chain_events_seen": 2,
            }
            decision = {
                "decision_id": "d1", "mint": "mint-1", "as_of_chain_position": 1,
                "as_of_chain_component_id": "component-1",
                "entry_state_post_reserves": [1_000_000_000, 1_000_000_000],
                "gross_entry_token_quote": 100_000,
                "stake_lamports": 1_000_000, "features": features,
            }
            state = {
                "chain_component_id": "component-1", "chain_position": 3,
                "post_virtual_sol_reserves": 1_200_000_000,
                "post_virtual_token_reserves": 1_000_000_000,
            }
            outcome = {
                "mint": "mint-1", "decision_id": "d1",
                "dynamic_exit_status": "resolved", "exit_chain_position": 3,
                "states_to_exit": 2,
            }
            for path, row in ((decisions, decision), (states, state), (replay, outcome)):
                path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            rows, coverage = build_label_rows(decisions, states, replay)
            expected_out = 100_000 * 1_200_000_000 // (1_000_000_000 + 100_000)
            expected_bps = (expected_out - 1_000_000) * 10_000 / 1_000_000
            self.assertAlmostEqual(rows[0]["target_gross_edge_bps"], expected_bps)
            self.assertEqual(coverage["resolved_exit_labels"], 1)

    def test_unresolved_candidates_are_counted_but_not_used_as_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            decision_path, state_path, replay_path = (
                root / "decisions.jsonl", root / "states.jsonl", root / "replay.jsonl")
            decision_path.write_text("", encoding="utf-8")
            state_path.write_text("", encoding="utf-8")
            replay_path.write_text(json.dumps({
                "mint": "mint-1", "decision_id": "missing",
                "dynamic_exit_status": "unresolved_no_trigger",
            }) + "\n", encoding="utf-8")
            rows, coverage = build_label_rows(decision_path, state_path, replay_path)
            self.assertEqual(rows, [])
            self.assertEqual(coverage["unresolved_or_censored_candidates"], 1)

    def test_evaluation_rejects_any_training_mint_overlap(self):
        train = [
            {"mint": f"train-{i}", "features": feature_values(float(i)),
             "target_gross_edge_bps": float(i)}
            for i in range(20)
        ]
        model = PriorOnlyGrossEdgeModel().fit(train)
        test = [
            {"mint": "train-3", "features": feature_values(2),
             "target_gross_edge_bps": 5.0}
        ]
        with self.assertRaisesRegex(ValueError, "training/evaluation mint overlap"):
            score_forecast(model, test)

    def test_evaluation_compares_against_training_median_baseline(self):
        train = [
            {"mint": f"train-{i}", "features": feature_values(float(i)),
             "target_gross_edge_bps": 100.0}
            for i in range(25)
        ]
        test = [
            {"mint": "test-a", "features": feature_values(1), "target_gross_edge_bps": 110.0},
            {"mint": "test-b", "features": feature_values(2), "target_gross_edge_bps": 90.0},
        ]
        result = run_research(train, test)
        self.assertEqual(result["evaluation"]["supported_predictions"], 2)
        self.assertEqual(result["model"]["calibration_status"], "not_calibrated")
        self.assertFalse(result["model"]["entry_authorization"])
        self.assertIn("baseline_training_median_mae_gross_bps", result["evaluation"])
        self.assertEqual(len(result["evaluation"]["descriptive_feature_associations"]), len(FEATURES))
        self.assertIn("directional_skill_vs_majority_baseline", result["evaluation"])


if __name__ == "__main__":
    unittest.main()
