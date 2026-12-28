import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "run13_hard_loss_sell_event_audit.py"
spec = importlib.util.spec_from_file_location("run13_hard_loss_sell_event_audit", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class Run13HardLossSellEventAuditTests(unittest.TestCase):

    def test_matches_trigger_to_exact_chain_event_and_computes_sell_depth(self):
        chain = {
            "component_id": "mint:1",
            "status": "linear",
            "events": [
                {"input_line": 10, "slot": 100, "elapsed_ms": 1000, "signature": "entry",
                 "is_buy": True, "pre_state": [10_000_000_000, 1_000_000_000_000],
                 "post_state": [10_100_000_000, 990_000_000_000], "sol_amount": 100_000_000,
                 "token_amount": 10_000_000_000, "user": "buyer"},
                {"input_line": 11, "slot": 101, "elapsed_ms": 1100, "signature": "prev",
                 "is_buy": True, "pre_state": [10_100_000_000, 990_000_000_000],
                 "post_state": [10_200_000_000, 980_000_000_000], "sol_amount": 100_000_000,
                 "token_amount": 10_000_000_000, "user": "buyer2"},
                {"input_line": 12, "slot": 102, "elapsed_ms": 1200, "signature": "sell",
                 "is_buy": False, "pre_state": [10_200_000_000, 980_000_000_000],
                 "post_state": [9_200_000_000, 1_080_000_000_000], "sol_amount": 1_000_000_000,
                 "token_amount": 100_000_000_000, "user": "seller",
                 "instruction_index": 2, "inner_instruction_index": 1},
                {"input_line": 13, "slot": 103, "elapsed_ms": 1300, "signature": "fill",
                 "is_buy": True, "pre_state": [9_200_000_000, 1_080_000_000_000],
                 "post_state": [9_300_000_000, 1_070_000_000_000], "sol_amount": 100_000_000,
                 "token_amount": 10_000_000_000, "user": "buyer3"},
            ],
        }
        replay = {
            "metadata": {"slippage_bps_each_side": 100},
            "coverage": {"matched_entries": 1},
            "policies": {"adaptive_combined_v6_launch_creator_aware": {"trades": [{
                "mint": "mint", "chain_id": "mint:1", "status": "resolved",
                "reason": "hard_loss_cap_v6_launch_creator_aware",
                "entry_source_line": 10, "entry_slot": 100, "entry_ms": 1000,
                "trigger": {"trigger_index": 2, "previous_observed_slot": 101,
                            "previous_observed_ms": 1100,
                            "gap_from_previous_observed_net_pct_points": -12.0,
                            "previous_observed_net_pct": -5.0, "trigger_net_pct": -17.0},
                "trigger_to_fill_gap_pct_points": 2.0, "exit_net_pct": -15.0,
            }]}}
        }
        with tempfile.TemporaryDirectory() as tmp:
            chain_path = Path(tmp) / "chains.jsonl"
            replay_path = Path(tmp) / "replay.json"
            chain_path.write_text(json.dumps(chain) + "\n")
            replay_path.write_text(json.dumps(replay))
            result = mod.audit(chain_path, replay_path)
        self.assertEqual(result["hard_loss_cap_exits"]["hard_loss_cap_exits"], 1)
        self.assertAlmostEqual(result["hard_loss_cap_exits"]["trigger_sell_size_sol"]["total"], 1.0)
        row = result["rows"][0]
        self.assertEqual(row["trigger_side"], "sell")
        self.assertAlmostEqual(row["trigger_sell_sol"], 1.0)
        self.assertAlmostEqual(row["sell_sol_share_pre_reserve_pct"], 100.0 / 10.2)
        self.assertEqual(row["reserve_events_between_previous_mark_and_trigger"], 1)
        self.assertEqual(row["interval_kind"], "single_reserve_event_transition")
        self.assertEqual(row["slot_gap"], 1)
        self.assertEqual(row["ms_gap"], 100)

    def test_rejects_mismatched_previous_observation(self):
        chain = {"component_id": "mint:1", "status": "linear", "events": [
            {"input_line": 1, "slot": 10, "elapsed_ms": 100, "signature": "entry"},
            {"input_line": 2, "slot": 11, "elapsed_ms": 200, "signature": "sell",
             "is_buy": False, "pre_state": [10_000, 10_000], "post_state": [9_000, 11_000],
             "sol_amount": 1_000, "token_amount": 1_000, "user": "seller"},
        ]}
        replay = {"coverage": {"matched_entries": 1}, "policies": {
            "adaptive_combined_v6_launch_creator_aware": {"trades": [{
                "mint": "mint", "chain_id": "mint:1", "status": "resolved",
                "reason": "hard_loss_cap_v6_launch_creator_aware", "entry_source_line": 1,
                "trigger": {"trigger_index": 1, "previous_observed_slot": 9,
                            "previous_observed_ms": 100,
                            "gap_from_previous_observed_net_pct_points": -10,
                            "previous_observed_net_pct": -1, "trigger_net_pct": -11},
                "trigger_to_fill_gap_pct_points": 0, "exit_net_pct": -11,
            }]}}}
        with tempfile.TemporaryDirectory() as tmp:
            chain_path = Path(tmp) / "chains.jsonl"
            replay_path = Path(tmp) / "replay.json"
            chain_path.write_text(json.dumps(chain) + "\n")
            replay_path.write_text(json.dumps(replay))
            with self.assertRaisesRegex(ValueError, "previous slot mismatch"):
                mod.audit(chain_path, replay_path)


if __name__ == "__main__":
    unittest.main()
