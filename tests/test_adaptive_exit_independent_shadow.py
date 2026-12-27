import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import adaptive_exit_independent_shadow as shadow


class AdaptiveExitIndependentShadowTests(unittest.TestCase):
    def args(self):
        return SimpleNamespace(
            trade_events="trades.jsonl", reserve_chains="chains.jsonl",
            stake_usd=5.0, sol_usd=58.0, fee_bps=95, slippage_bps=100,
            screen_mode="all", fee_mode="event", max_exit_impact_bps=20,
            account_equity_usd=1000.0, risk_budget_pct=0.1,
            stress_loss_pct=100.0, max_open_positions=3,
            network_fee_lamports=65000, exit_horizon_ms=0,
            hard_loss_cap_pct=8.0, exit_delay_states=0,
        )

    def test_shadow_runs_every_candidate_for_both_policies_without_capacity_abstention(self):
        entries = []
        for i in range(3):
            entries.append({
                "mint": f"mint-{i}", "chain_id": f"chain-{i}",
                "entry": {"_line": i + 10, "_slot": 100 + i, "_ms": 1000,
                          "_post": (1_000_000, 2_000_000)},
                "entry_pos": 0, "chain": [], "tokens": 1000,
                "stake": 1_000_000, "entry_fee_bps": 95,
                "entry_exit_impact_bps": 10,
                "entry_exit_impact_bps_precise": 9.5,
                "launch_creator": f"creator-{i}",
            })

        def fake_execute(position, policy, *args):
            if policy == "adaptive_combined_v3":
                return {"status": "resolved", "reason": "v3_exit",
                        "exit_slot": 110, "exit_net_pct": -3.0,
                        "trigger_to_fill_gap_pct_points": -1.0}
            if policy == "adaptive_combined_v5_fee_independent":
                return {"status": "resolved", "reason": "v5_exit",
                        "exit_slot": 111, "exit_net_pct": -2.0,
                        "trigger_to_fill_gap_pct_points": -0.5}
            return {"status": "resolved", "reason": "v6_exit",
                    "exit_slot": 112, "exit_net_pct": -1.0,
                    "trigger_to_fill_gap_pct_points": -0.2}

        with patch.object(shadow.DYN, "build_entries", return_value=(entries, {"matched_entries": 3})), \
             patch.object(shadow.DYN, "execute_policy", side_effect=fake_execute) as execute:
            result = shadow.run_shadow(self.args())

        self.assertEqual(execute.call_count, 9)
        self.assertEqual(result["matched_entries"]["count"], 3)
        self.assertEqual(result["policies"]["adaptive_combined_v3"]["trade_count"], 3)
        self.assertEqual(result["policies"]["adaptive_combined_v5_fee_independent"]["trade_count"], 3)
        self.assertEqual(result["policies"]["adaptive_combined_v5_fee_independent"]["summary"]["resolved"], 3)
        self.assertEqual(result["policies"]["adaptive_combined_v6_launch_creator_aware"]["trade_count"], 3)
        self.assertEqual(result["matched_v5_v6_entries"]["count"], 3)
        self.assertEqual(result["matched_v5_v6_entries"]["rows"][0]["v6_reason"], "v6_exit")
        self.assertIn("none", result["metadata"]["portfolio_constraints"])


if __name__ == "__main__":
    unittest.main()
