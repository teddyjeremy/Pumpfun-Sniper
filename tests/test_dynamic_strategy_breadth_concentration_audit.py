import json
import tempfile
import unittest
from pathlib import Path

from analysis.dynamic_strategy_breadth_concentration_audit import run_audit


class BreadthConcentrationAuditTests(unittest.TestCase):
    def _write_jsonl(self, path, rows):
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def _dataset(self, directory, prefix, specs):
        decisions = []
        states = []
        for index, spec in enumerate(specs):
            mint = f"mint-{prefix}-{index}"
            component = f"{mint}:1"
            states.append({
                "chain_component_id": component, "chain_position": 0,
                "slot": 100 + index, "post_virtual_sol_reserves": 30_000_000_000,
                "post_virtual_token_reserves": 1_000_000_000_000_000, "fee_bps": 100,
            })
            if not spec.get("unresolved"):
                states.append({
                    "chain_component_id": component, "chain_position": 2,
                    "slot": 102 + index, "post_virtual_sol_reserves": 30_500_000_000,
                    "post_virtual_token_reserves": 990_000_000_000_000, "fee_bps": 100,
                })
            decisions.append({
                "mint": mint,
                "as_of_chain_component_id": component,
                "as_of_chain_position": 1,
                "features": {
                    "external_net_sol": spec["pressure"] * 30.0,
                    "unique_external_buyers": spec["buyers"],
                    "top_buyer_share": spec["concentration"],
                },
                "entry_state_post_reserves": [30_000_000_000, 1_000_000_000_000_000],
                "entry_fee_bps": 100,
                "fee_adjusted_entry_token_quote": 570_000_000_000,
                "stake_lamports": 17_241_379,
            })
        decision_path = directory / f"{prefix}-decisions.jsonl"
        state_path = directory / f"{prefix}-states.jsonl"
        self._write_jsonl(decision_path, decisions)
        self._write_jsonl(state_path, states)
        return str(decision_path), str(state_path)

    def test_training_cutoff_is_applied_to_evaluation_without_refitting(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            train_specs = [
                {"pressure": 0.03, "buyers": 2, "concentration": i / 20}
                for i in range(1, 21)
            ]
            test_specs = [
                {"pressure": 0.03, "buyers": 2, "concentration": 0.2},
                {"pressure": 0.04, "buyers": 1, "concentration": 0.1},
                {"pressure": 0.04, "buyers": 2, "concentration": 0.8},
                {"pressure": 0.01, "buyers": 2, "concentration": 0.2, "unresolved": True},
            ]
            train_d, train_s = self._dataset(root, "train", train_specs)
            test_d, test_s = self._dataset(root, "test", test_specs)
            result = run_audit(train_d, train_s, test_d, test_s, network_fee_lamports=0)

            self.assertTrue(result["train"]["support_satisfied"])
            self.assertEqual(result["train"]["training_median_top_buyer_share"], 0.525)
            cohorts = result["evaluation"]["cohorts"]
            self.assertEqual(cohorts["all"]["base"]["selected"], 4)
            self.assertEqual(cohorts["all"]["base"]["unresolved"], 1)
            self.assertEqual(cohorts["pressure_only"]["base"]["selected"], 3)
            self.assertEqual(
                cohorts["pressure_plus_breadth_and_low_concentration"]["base"]["selected"], 1
            )

    def test_insufficient_training_support_disables_composite_screen(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            train_d, train_s = self._dataset(root, "train", [
                {"pressure": 0.03, "buyers": 2, "concentration": 0.2}
            ])
            test_d, test_s = self._dataset(root, "test", [
                {"pressure": 0.03, "buyers": 2, "concentration": 0.1}
            ])
            result = run_audit(
                train_d, train_s, test_d, test_s, minimum_train_support=20,
                network_fee_lamports=0,
            )
            self.assertFalse(result["train"]["support_satisfied"])
            self.assertEqual(
                result["evaluation"]["cohorts"]
                ["pressure_plus_breadth_and_low_concentration"]["base"]["selected"], 0
            )


if __name__ == "__main__":
    unittest.main()
