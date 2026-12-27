import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "fixed_network_fee_attribution_audit.py"
spec = importlib.util.spec_from_file_location("fixed_network_fee_attribution_audit", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class FixedNetworkFeeAttributionTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "policies": {
                "adaptive_combined_v3": {
                    "trades": [
                        {
                            "stake_lamports": 1_000_000,
                            "status": "resolved",
                            "reason": "hard_loss_cap",
                            "exit_net_pct": -18.0,
                            "trigger": {"trigger_net_pct": -18.5},
                            "trigger_to_fill_gap_pct_points": 0.5,
                        },
                        {
                            "stake_lamports": 2_000_000,
                            "status": "resolved",
                            "reason": "adaptive_trailing_stop_v3",
                            "exit_net_pct": 5.0,
                            "trigger": {"trigger_net_pct": 5.5},
                            "trigger_to_fill_gap_pct_points": -0.5,
                        },
                    ]
                }
            }
        }

    def test_adds_back_only_round_trip_fixed_network_fee(self):
        result = mod.audit_payload(self.payload, network_fee_lamports=65_000)
        self.assertEqual(result["trade_count"], 2)
        self.assertAlmostEqual(
            result["trades"][0]["fixed_network_fee_share_pct"], 13.0
        )
        self.assertAlmostEqual(
            result["trades"][0]["exit_before_fixed_network_fee_pct"], -5.0
        )
        self.assertAlmostEqual(
            result["trades"][1]["exit_before_fixed_network_fee_pct"], 11.5
        )

    def test_reason_counts_and_gap_summary(self):
        result = mod.audit_payload(self.payload)
        self.assertEqual(result["reason_counts"]["hard_loss_cap"], 1)
        self.assertAlmostEqual(
            result["trigger_to_fill_gap_pct_points"]["median"], 0.0
        )

    def test_rejects_missing_policy_and_invalid_stake(self):
        with self.assertRaises(ValueError):
            mod.audit_payload(self.payload, policy="missing")
        bad = {"policies": {"adaptive_combined_v3": {"trades": [{"stake_lamports": 0}]}}}
        with self.assertRaises(ValueError):
            mod.audit_payload(bad)

    def test_rejects_negative_network_fee(self):
        with self.assertRaises(ValueError):
            mod.audit_payload(self.payload, network_fee_lamports=-1)

    def test_correlation_uses_only_resolved_trade_pairs(self):
        payload = {
            "policies": {
                "adaptive_combined_v3": {
                    "trades": self.payload["policies"]["adaptive_combined_v3"]["trades"] + [
                        {
                            "stake_lamports": 100_000,
                            "status": "unresolved",
                            "reason": "no_exit_trigger_observed",
                            "exit_net_pct": None,
                            "trigger": {},
                            "trigger_to_fill_gap_pct_points": None,
                        }
                    ]
                }
            }
        }
        result = mod.audit_payload(payload)
        self.assertEqual(result["trade_count"], 3)
        self.assertEqual(result["fee_share_vs_net_return_pair_count"], 2)
        self.assertIsNotNone(result["fee_share_vs_net_return_pearson"])


if __name__ == "__main__":
    unittest.main()
