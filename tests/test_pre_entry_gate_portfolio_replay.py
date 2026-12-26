import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "pre_entry_gate_portfolio_replay.py"
spec = importlib.util.spec_from_file_location("pre_entry_gate_portfolio_replay", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class PreEntryGatePortfolioReplayTests(unittest.TestCase):

    def test_gate_filters_high_and_unknown_before_capacity(self):
        passed = {
            "low": [{"_ms": 2500}],
            "high": [{"_ms": 2500}],
            "missing": [{"_ms": 2500}],
        }
        metrics = {"low": {}, "high": {}, "missing": {}}
        decisions = {
            "low": {"decision": "passed_low_net_buy_depth", "threshold": 0.1},
            "high": {"decision": "flagged_high_net_buy_depth", "threshold": 0.1},
        }
        kept, returned_metrics, coverage = mod.apply_entry_gate(passed, metrics, decisions)
        self.assertEqual(set(kept), {"low"})
        self.assertIs(returned_metrics, metrics)
        self.assertEqual(coverage["screen_passes_before_gate"], 3)
        self.assertEqual(coverage["screen_passes_after_gate"], 1)
        self.assertEqual(coverage["flagged_high_net_buy_depth"], 1)
        self.assertEqual(coverage["unknown_abstained"], 1)

    def test_all_pass_decisions_preserve_candidates(self):
        passed = {"a": [1], "b": [2]}
        decisions = {
            "a": {"decision": "passed_low_net_buy_depth"},
            "b": {"decision": "passed_low_net_buy_depth"},
        }
        kept, _, coverage = mod.apply_entry_gate(passed, {}, decisions)
        self.assertEqual(kept, passed)
        self.assertEqual(coverage["passed_low_net_buy_depth"], 2)


if __name__ == "__main__":
    unittest.main()
