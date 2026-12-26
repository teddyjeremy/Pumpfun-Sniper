import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "dynamic-exit-replay.py"
spec = importlib.util.spec_from_file_location("dynamic_exit_replay", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class DynamicExitReplayTests(unittest.TestCase):
    def test_external_flow_ignores_creator_and_counts_sells(self):
        events = [
            {"user":"creator","creator":"creator","is_buy":False,"sol_amount":"90"},
            {"user":"a","creator":"creator","is_buy":True,"sol_amount":"100"},
            {"user":"b","creator":"creator","is_buy":False,"sol_amount":"40"},
        ]
        self.assertEqual(mod.external_flow(events), (60, 1))

    def test_unresolved_no_trigger_is_not_marked_flat(self):
        result = mod.summarize([
            {"status":"unresolved","reason":"no_exit_trigger_observed"}
        ])
        self.assertEqual(result["resolved"], 0)
        self.assertEqual(result["unresolved"], 1)
        self.assertIsNone(result["resolved_mean_net_pct"])
        self.assertEqual(result["unresolved_reasons"]["no_exit_trigger_observed"], 1)

    def test_hard_stop_executes_only_at_later_slot(self):
        original = mod.BASE.sell_lamports
        values = iter([910_000, 870_000])
        mod.BASE.sell_lamports = lambda *args: next(values)
        try:
            entry = {"_slot": 1, "_ms": 1000}
            chain = [
                {"slot": 1, "elapsed_ms": 1000, "post_state":[1,1]},
                {"slot": 2, "elapsed_ms": 2000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
                {"slot": 3, "elapsed_ms": 3000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
            ]
            position = {"chain":chain,"entry":entry,"entry_pos":0,
                        "tokens":10,"stake":1_000_000,"exit_horizon_ms":0}
            result = mod.execute_policy(position,"hard_cap_8",0,95,0,"event",8.0)
            self.assertEqual(result["status"],"resolved")
            self.assertEqual(result["trigger"]["trigger_slot"],2)
            self.assertEqual(result["exit_slot"],3)
            self.assertEqual(result["exit_net_pct"],-13.0)
        finally:
            mod.BASE.sell_lamports = original


    def test_exact_chain_successor_can_be_same_slot(self):
        original = mod.BASE.sell_lamports
        values = iter([910_000, 880_000])
        mod.BASE.sell_lamports = lambda *args: next(values)
        try:
            entry = {"_slot": 1, "_ms": 1000}
            chain = [
                {"slot": 1, "elapsed_ms": 1000, "post_state":[1,1]},
                {"slot": 2, "elapsed_ms": 2000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
                {"slot": 2, "elapsed_ms": 2100, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
            ]
            position = {"chain":chain,"entry":entry,"entry_pos":0,
                        "tokens":10,"stake":1_000_000,"exit_horizon_ms":0}
            result = mod.execute_policy(position,"hard_cap_8",0,95,0,"event",8.0)
            self.assertEqual(result["status"],"resolved")
            self.assertEqual(result["trigger"]["trigger_slot"],2)
            self.assertEqual(result["exit_slot"],2)
            self.assertEqual(result["exit_net_pct"],-12.0)
        finally:
            mod.BASE.sell_lamports = original

if __name__ == "__main__":
    unittest.main()
