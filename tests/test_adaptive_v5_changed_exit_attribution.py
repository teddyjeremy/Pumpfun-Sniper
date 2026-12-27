import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from adaptive_v5_changed_exit_attribution import build_attribution, reason_family


class AdaptiveV5ChangedExitAttributionTests(unittest.TestCase):
    def test_reason_family_is_specific(self):
        self.assertEqual(reason_family("hard_loss_cap_v5_fee_independent"), "hard_loss_cap")
        self.assertEqual(reason_family("adaptive_trailing_stop_v3"), "trailing")
        self.assertEqual(reason_family("entry_flow_thesis_invalidated_v3"), "flow")
        self.assertEqual(reason_family("adaptive_protective_stop_v3"), "protective")

    def test_only_changed_or_status_different_pairs_are_reported(self):
        def trade(mint, line, status, reason, exit_return, trigger_index):
            return {
                "mint": mint, "entry_source_line": line, "entry_slot": line,
                "status": status, "reason": reason, "exit_net_pct": exit_return,
                "trigger": {"trigger_index": trigger_index, "trigger_slot": trigger_index,
                            "trigger_net_pct": -5.0, "trigger_risk_pct": -3.0,
                            "fixed_network_fee_share_pct": 2.0},
                "adaptive_state_history": [{
                    "protective_boundary_pct": -4.0,
                    "trailing_boundary_pct": -8.0,
                    "volatility_pct": 1.0,
                    "external_flow_net_lamports_last_5": -10,
                    "external_sell_count_last_5": 2,
                    "exit_impact_ratio_precise": 1.2,
                    "peak_net_pct": 4.0,
                }],
            }

        payload = {"policies": {
            "adaptive_combined_v3": {"trades": [
                trade("same", 1, "resolved", "hard_loss_cap", -5.0, 10),
                trade("changed", 2, "resolved", "hard_loss_cap", -6.0, 20),
                trade("status", 3, "unresolved", "no_exit_trigger_observed", None, None),
            ]},
            "adaptive_combined_v5_fee_independent": {"trades": [
                trade("same", 1, "resolved", "hard_loss_cap_v5_fee_independent", -5.0, 10),
                trade("changed", 2, "resolved", "adaptive_protective_stop_v5_fee_independent", -4.0, 23),
                trade("status", 3, "resolved", "entry_flow_thesis_invalidated_v5_fee_independent", -2.0, 31),
            ]},
        }}
        result = build_attribution(payload)
        self.assertEqual(result["summary"]["matched_candidates"], 3)
        self.assertEqual(result["summary"]["changed_candidates"], 2)
        self.assertEqual(result["summary"]["v5_better_count"], 1)
        self.assertEqual(result["summary"]["v5_worse_count"], 0)
        self.assertEqual(result["summary"]["identical_exit_return_count"], 1)
        self.assertEqual(result["summary"]["v5_triggered_later_count"], 1)
        self.assertEqual(result["summary"]["same_trigger_index_count"], 1)
        self.assertEqual(result["summary"]["changed_joint_resolved_pairs"], 1)
        self.assertEqual(result["summary"]["changed_pairs_flow_condition_entered_count"], 0)
        self.assertEqual(result["summary"]["changed_pairs_external_sell_count_delta"]["median"], 0)


if __name__ == "__main__":
    unittest.main()
