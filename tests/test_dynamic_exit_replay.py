import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "dynamic-exit-replay.py"
spec = importlib.util.spec_from_file_location("dynamic_exit_replay", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class DynamicExitReplayTests(unittest.TestCase):

    def test_adaptive_trailing_waits_for_net_profit_activation(self):
        boundary, diagnostic = mod.adaptive_trailing_boundary(
            3.99, 0.0, 5, 5, 100, 0, 8.0,
            activation_pct=4.0, base_giveback_fraction=0.35)
        self.assertEqual(boundary, -8.0)
        self.assertFalse(diagnostic["active"])

    def test_adaptive_trailing_uses_peak_relative_giveback(self):
        boundary, diagnostic = mod.adaptive_trailing_boundary(
            10.0, 0.0, 5, 5, 100, 0, 8.0,
            activation_pct=4.0, base_giveback_fraction=0.35)
        self.assertTrue(diagnostic["active"])
        self.assertAlmostEqual(diagnostic["giveback_fraction"], 0.35)
        self.assertAlmostEqual(boundary, 6.5)

    def test_volatility_depth_and_sell_pressure_tighten_trailing_boundary(self):
        calm, _ = mod.adaptive_trailing_boundary(
            10.0, 0.0, 5, 5, 100, 0, 8.0,
            activation_pct=4.0, base_giveback_fraction=0.35)
        stressed, diagnostic = mod.adaptive_trailing_boundary(
            10.0, 2.0, 10, 5, -100, 2, 8.0,
            activation_pct=4.0, base_giveback_fraction=0.35)
        self.assertTrue(diagnostic["active"])
        self.assertLess(diagnostic["giveback_fraction"], 0.35)
        self.assertGreater(stressed, calm)

    def test_adaptive_trailing_boundary_never_widens_and_respects_hard_floor(self):
        ratcheted, _ = mod.adaptive_trailing_boundary(
            10.0, 0.0, 5, 5, 100, 0, 8.0,
            previous_boundary=7.5, activation_pct=4.0,
            base_giveback_fraction=0.35)
        self.assertEqual(ratcheted, 7.5)
        capped, _ = mod.adaptive_trailing_boundary(
            1.0, 0.0, 5, 5, 100, 0, 8.0,
            previous_boundary=-10.0, activation_pct=4.0,
            base_giveback_fraction=0.35)
        self.assertEqual(capped, -8.0)


    def test_exit_delay_skips_additional_eligible_successor_states(self):
        original = mod.BASE.sell_lamports
        values = iter([1_000_000, 910_000, 870_000, 800_000])
        mod.BASE.sell_lamports = lambda *args: next(values)
        try:
            entry = {"_slot": 1, "_ms": 1000, "_post": (30_000_000_000, 1_000_000_000_000_000)}
            chain = [
                {"slot": 1, "elapsed_ms": 1000, "post_state":[1,1]},
                {"slot": 2, "elapsed_ms": 2000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
                {"slot": 3, "elapsed_ms": 3000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
                {"slot": 4, "elapsed_ms": 4000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
            ]
            position = {"chain":chain,"entry":entry,"entry_pos":0,
                        "tokens":10,"stake":1_000_000,"entry_fee_bps":95,"exit_horizon_ms":0}
            result = mod.execute_policy(position,"hard_cap_8",0,95,0,"event",8.0,1)
            self.assertEqual(result["status"],"resolved")
            self.assertEqual(result["trigger"]["trigger_slot"],2)
            self.assertEqual(result["eligible_successors_skipped"],1)
            self.assertEqual(result["exit_slot"],4)
            self.assertAlmostEqual(result["exit_net_pct"],-20.0)
        finally:
            mod.BASE.sell_lamports = original

    def test_delayed_exit_remains_unresolved_without_enough_successors(self):
        original = mod.BASE.sell_lamports
        values = iter([1_000_000, 910_000, 870_000])
        mod.BASE.sell_lamports = lambda *args: next(values)
        try:
            entry = {"_slot": 1, "_ms": 1000, "_post": (30_000_000_000, 1_000_000_000_000_000)}
            chain = [
                {"slot": 1, "elapsed_ms": 1000, "post_state":[1,1]},
                {"slot": 2, "elapsed_ms": 2000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
                {"slot": 3, "elapsed_ms": 3000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
            ]
            position = {"chain":chain,"entry":entry,"entry_pos":0,
                        "tokens":10,"stake":1_000_000,"entry_fee_bps":95,"exit_horizon_ms":0}
            result = mod.execute_policy(position,"hard_cap_8",0,95,0,"event",8.0,1)
            self.assertEqual(result["status"],"unresolved")
            self.assertEqual(result["reason"],"trigger_without_later_executable_state")
            self.assertEqual(result["eligible_successors_skipped"],1)
            self.assertAlmostEqual(result["last_mark_net_pct"],-13.0)
        finally:
            mod.BASE.sell_lamports = original


    def test_adaptive_protective_stop_tightens_with_volatility(self):
        calm, calm_diag = mod.adaptive_protective_boundary(
            0.0, 5.0, 5.0, 100.0, 0, 8.0)
        volatile, volatile_diag = mod.adaptive_protective_boundary(
            4.0, 5.0, 5.0, 100.0, 0, 8.0)
        self.assertEqual(calm, -8.0)
        self.assertEqual(volatile, -2.0)
        self.assertLess(volatile, 0.0)
        self.assertGreater(volatile, calm)
        self.assertEqual(calm_diag["tightening_pct_points"], 0.0)
        self.assertEqual(volatile_diag["base_boundary_pct"], -2.0)

    def test_precise_depth_ratio_does_not_false_tighten_when_impact_improves(self):
        integer_boundary, integer_diag = mod.adaptive_protective_boundary(
            0.0, 2.0, 1.0, 100.0, 0, 8.0)
        precise_boundary, precise_diag = mod.adaptive_protective_boundary(
            0.0, 0.70, 1.0, 100.0, 0, 8.0)
        self.assertEqual(integer_diag["depth_deterioration"], 2.0)
        self.assertEqual(integer_boundary, -6.0)
        self.assertAlmostEqual(precise_diag["depth_deterioration"], 0.70)
        self.assertEqual(precise_diag["tightening_pct_points"], 0.0)
        self.assertEqual(precise_boundary, -8.0)

    def test_adaptive_protective_stop_tightens_with_depth_and_sell_pressure(self):
        boundary, diagnostic = mod.adaptive_protective_boundary(
            0.0, 10.0, 5.0, -100.0, 2, 8.0)
        self.assertEqual(diagnostic["depth_deterioration"], 2.0)
        self.assertEqual(diagnostic["tightening_pct_points"], 3.0)
        self.assertEqual(boundary, -5.0)

    def test_adaptive_protective_stop_ratchets_and_never_widens(self):
        tighter, _ = mod.adaptive_protective_boundary(
            4.0, 5.0, 5.0, 100.0, 0, 8.0)
        ratcheted, diagnostic = mod.adaptive_protective_boundary(
            0.0, 5.0, 5.0, 100.0, 0, 8.0,
            previous_boundary=tighter)
        self.assertEqual(ratcheted, tighter)
        self.assertEqual(diagnostic["candidate_boundary_pct"], -8.0)

    def test_adaptive_protective_stop_never_crosses_hard_floor_or_zero(self):
        boundary, _ = mod.adaptive_protective_boundary(
            100.0, 100.0, 1.0, -100.0, 5, 8.0)
        self.assertEqual(boundary, -1.0)
        self.assertLessEqual(boundary, -1.0)
        self.assertGreaterEqual(boundary, -8.0)


    def test_adaptive_combined_v3_triggers_dynamic_initial_stop_before_trailing_activation(self):
        original_sell = mod.BASE.sell_lamports
        original_impact = mod.estimate_exit_impact_bps
        values = iter([1_000_000, 990_000, 930_000, 940_000, 930_000])
        mod.BASE.sell_lamports = lambda *args: next(values)
        mod.estimate_exit_impact_bps = lambda *args: 5.0
        try:
            entry = {"_slot":1,"_ms":1000,"_post":(30_000_000_000,1_000_000_000_000_000)}
            def event(slot):
                return {
                    "slot":slot,"elapsed_ms":slot*1000,"post_state":[1,1],
                    "fee_basis_points":95,"creator_fee_basis_points":0,
                    "is_buy":True,"user":"external-wallet","creator":"creator-wallet",
                    "sol_amount":1,"token_amount":1,
                }
            chain=[{"slot":1,"elapsed_ms":1000,"post_state":[1,1]},
                   event(2),event(3),event(4),event(5)]
            position={"chain":chain,"entry":entry,"entry_pos":0,"tokens":10,
                      "stake":1_000_000,"entry_fee_bps":95,"exit_horizon_ms":0,
                      "entry_exit_impact_bps":5.0}
            result=mod.execute_policy(position,"adaptive_combined_v3",0,95,0,"event",8.0,0)
            self.assertEqual(result["status"],"resolved")
            self.assertEqual(result["reason"],"adaptive_protective_stop_v3")
            self.assertEqual(result["trigger"]["trigger_slot"],4)
            self.assertGreater(result["trigger"]["protective_boundary_pct"],-8.0)
            self.assertFalse(result["trigger"]["trailing_diagnostics"]["active"])
            self.assertEqual(result["exit_slot"],5)
            state_rows = result["adaptive_state_history"]
            self.assertEqual(len(state_rows), 3)
            self.assertIn("volatility_pct", state_rows[-1])
            self.assertIn("current_exit_impact_bps", state_rows[-1])
            self.assertIn("exit_impact_ratio", state_rows[-1])
            self.assertIn("external_flow_net_lamports_last_5", state_rows[-1])
            self.assertIn("protective_boundary_pct", state_rows[-1])
            self.assertFalse(state_rows[-1]["protective_boundary_crossed_between_observations"])
            self.assertTrue(state_rows[-1]["protective_boundary_tightened_past_previous_mark"])
            self.assertIsNone(state_rows[-1]["protective_crossing_gap_pct_points"])
        finally:
            mod.BASE.sell_lamports = original_sell
            mod.estimate_exit_impact_bps = original_impact

    def test_v4_policy_uses_precise_depth_ratio_without_false_tightening(self):
        original_sell = mod.BASE.sell_lamports
        original_impact = mod.estimate_exit_impact_bps
        original_precise = mod.estimate_exit_impact_bps_precise
        values = iter([1_000_000, 990_000, 930_000, 940_000, 930_000])
        mod.BASE.sell_lamports = lambda *args: next(values)
        mod.estimate_exit_impact_bps = lambda *args: 2.0
        mod.estimate_exit_impact_bps_precise = lambda *args: 0.70
        try:
            entry = {"_slot":1,"_ms":1000,"_post":(30_000_000_000,1_000_000_000_000_000)}
            def event(slot):
                return {
                    "slot":slot,"elapsed_ms":slot*1000,"post_state":[1,1],
                    "fee_basis_points":95,"creator_fee_basis_points":0,
                    "is_buy":True,"user":"external-wallet","creator":"creator-wallet",
                    "sol_amount":1,"token_amount":1,
                }
            chain=[{"slot":1,"elapsed_ms":1000,"post_state":[1,1]},
                   event(2),event(3),event(4),event(5)]
            position={"chain":chain,"entry":entry,"entry_pos":0,"tokens":10,
                      "stake":1_000_000,"entry_fee_bps":95,"exit_horizon_ms":0,
                      "entry_exit_impact_bps":1.0,
                      "entry_exit_impact_bps_precise":1.0}
            result=mod.execute_policy(position,"adaptive_combined_v4_precise_depth",0,95,0,"event",8.0,0)
            self.assertEqual(result["status"],"resolved")
            self.assertEqual(result["reason"],"adaptive_protective_stop_v4_precise_depth")
            state=result["adaptive_state_history"][-1]
            self.assertAlmostEqual(state["exit_impact_ratio_precise"],0.70)
            self.assertAlmostEqual(state["protective_diagnostics"]["depth_deterioration"],0.70)
            self.assertEqual(state["protective_diagnostics"]["tightening_pct_points"],0.0)
        finally:
            mod.BASE.sell_lamports = original_sell
            mod.estimate_exit_impact_bps = original_impact
            mod.estimate_exit_impact_bps_precise = original_precise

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
        values = iter([1_000_000, 910_000, 870_000])
        mod.BASE.sell_lamports = lambda *args: next(values)
        try:
            entry = {"_slot": 1, "_ms": 1000, "_post": (30_000_000_000, 1_000_000_000_000_000)}
            chain = [
                {"slot": 1, "elapsed_ms": 1000, "post_state":[1,1]},
                {"slot": 2, "elapsed_ms": 2000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
                {"slot": 3, "elapsed_ms": 3000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
            ]
            position = {"chain":chain,"entry":entry,"entry_pos":0,
                        "tokens":10,"stake":1_000_000,"entry_fee_bps":95,"exit_horizon_ms":0}
            result = mod.execute_policy(position,"hard_cap_8",0,95,0,"event",8.0)
            self.assertEqual(result["status"],"resolved")
            self.assertEqual(result["trigger"]["trigger_slot"],2)
            self.assertEqual(result["exit_slot"],3)
            self.assertEqual(result["exit_net_pct"],-13.0)
        finally:
            mod.BASE.sell_lamports = original


    def test_exact_chain_successor_can_be_same_slot(self):
        original = mod.BASE.sell_lamports
        values = iter([1_000_000, 910_000, 880_000])
        mod.BASE.sell_lamports = lambda *args: next(values)
        try:
            entry = {"_slot": 1, "_ms": 1000, "_post": (30_000_000_000, 1_000_000_000_000_000)}
            chain = [
                {"slot": 1, "elapsed_ms": 1000, "post_state":[1,1]},
                {"slot": 2, "elapsed_ms": 2000, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
                {"slot": 2, "elapsed_ms": 2100, "post_state":[1,1],
                 "fee_basis_points":95,"creator_fee_basis_points":0},
            ]
            position = {"chain":chain,"entry":entry,"entry_pos":0,
                        "tokens":10,"stake":1_000_000,"entry_fee_bps":95,"exit_horizon_ms":0}
            result = mod.execute_policy(position,"hard_cap_8",0,95,0,"event",8.0)
            self.assertEqual(result["status"],"resolved")
            self.assertEqual(result["trigger"]["trigger_slot"],2)
            self.assertEqual(result["exit_slot"],2)
            self.assertEqual(result["exit_net_pct"],-12.0)
        finally:
            mod.BASE.sell_lamports = original


    def test_precise_exit_impact_retains_sub_basis_point_resolution(self):
        precise = mod.estimate_exit_impact_bps_precise(100, 1_000_000)
        rounded = mod.estimate_exit_impact_bps(100, 1_000_000)
        self.assertAlmostEqual(precise, (100 * 10_000) / 1_000_100)
        self.assertEqual(rounded, 1)
        self.assertNotEqual(precise, float(rounded))

    def test_depth_cap_sizes_by_immediate_sell_impact(self):
        max_spend = round(5.0 / 58.0 * mod.BASE.LAMPORTS)
        tight = mod.depth_capped_entry(max_spend, 30_000_000_000,
                                       1_000_000_000_000_000, 95, 100, 5)
        loose = mod.depth_capped_entry(max_spend, 30_000_000_000,
                                       1_000_000_000_000_000, 95, 100, 50)
        self.assertIsNotNone(tight)
        self.assertIsNotNone(loose)
        self.assertLessEqual(tight[0], loose[0])
        self.assertLessEqual(tight[2], 5)
        self.assertLessEqual(loose[2], 50)


    def test_portfolio_exposure_counts_same_slot_overlap_and_open_stake(self):
        entries = [
            {"stake":1_000_000_000,"entry":{"_slot":1}},
            {"stake":2_000_000_000,"entry":{"_slot":2}},
        ]
        results = [
            {"status":"resolved","exit_slot":2,"exit_net_pct":-10.0,
             "mark_history":[
                 {"slot":1,"net_pct":-10.0,"kind":"entry_mark"},
                 {"slot":2,"net_pct":-10.0,"kind":"exit_fill"}]},
            {"status":"unresolved","observed_later_states":2,"last_mark_net_pct":5.0,
             "mark_history":[
                 {"slot":2,"net_pct":-1.0,"kind":"entry_mark"},
                 {"slot":3,"net_pct":5.0,"kind":"post_entry_mark"}]},
        ]
        summary = mod.portfolio_exposure_summary(entries, results, 58.0, 3)
        self.assertAlmostEqual(summary["peak_committed_stake_usd"],174.0)
        self.assertEqual(summary["peak_concurrent_positions"],2)
        self.assertAlmostEqual(summary["terminal_unresolved_stake_usd"],116.0)
        self.assertAlmostEqual(summary["unresolved_last_post_entry_mark_pnl_estimate_usd"],5.8)
        self.assertAlmostEqual(summary["realized_net_pnl_usd"],-5.8)
        self.assertAlmostEqual(summary["terminal_realized_plus_post_entry_mark_pnl_estimate_usd"],0.0)
        self.assertEqual(summary["unpriced_unresolved_stake_usd"],0.0)


    def test_v5_fee_independent_stop_uses_market_return_not_fixed_fee_burden(self):
        original = mod.BASE.sell_lamports
        try:
            def replay(stake):
                fractions = iter([1.00, 0.95, 0.94, 0.91, 0.90])
                mod.BASE.sell_lamports = lambda *args: int(stake * next(fractions))
                entry = {"_slot": 1, "_ms": 1000, "_post": (1, 1)}
                chain = [
                    {"slot": 1, "elapsed_ms": 1000, "post_state": [1, 1]},
                    *[
                        {"slot": slot, "elapsed_ms": slot * 1000,
                         "post_state": [1, 1], "fee_basis_points": 95,
                         "creator_fee_basis_points": 0}
                        for slot in range(2, 6)
                    ],
                ]
                position = {"chain": chain, "entry": entry, "entry_pos": 0,
                            "tokens": 10, "stake": stake, "entry_fee_bps": 95,
                            "exit_horizon_ms": 0, "entry_exit_impact_bps": 9091,
                            "entry_exit_impact_bps_precise": (10 * 10_000) / 11}
                return mod.execute_policy(
                    position, "adaptive_combined_v5_fee_independent",
                    65000, 95, 0, "event", 8.0, 0)

            small = replay(1_000_000)
            large = replay(10_000_000)
            self.assertEqual(small["trigger"]["trigger_slot"], 4)
            self.assertEqual(large["trigger"]["trigger_slot"], 4)
            self.assertAlmostEqual(small["trigger"]["trigger_risk_pct"], -9.0)
            self.assertAlmostEqual(large["trigger"]["trigger_risk_pct"], -9.0)
            self.assertAlmostEqual(small["trigger"]["trigger_net_pct"], -22.0)
            self.assertAlmostEqual(large["trigger"]["trigger_net_pct"], -10.3)
            self.assertEqual(small["reason"], "hard_loss_cap_v5_fee_independent")
            self.assertEqual(large["reason"], "hard_loss_cap_v5_fee_independent")
            self.assertIsNotNone(small["trigger"]["protective_boundary_pct"])
            self.assertIsNotNone(small["trigger"]["trailing_boundary_pct"])
            self.assertIsNotNone(small["trigger"]["protective_diagnostics"])
            self.assertIsNotNone(small["trigger"]["trailing_diagnostics"])
            self.assertTrue(small["trigger"]["protective_boundary_breached"])
            self.assertIsNotNone(small["final_protective_boundary_pct"])
            self.assertIsNotNone(small["final_trailing_boundary_pct"])
            self.assertAlmostEqual(small["exit_net_pct"], -23.0)
            self.assertAlmostEqual(large["exit_net_pct"], -11.3)
        finally:
            mod.BASE.sell_lamports = original


    def test_v6_external_flow_excludes_launch_creator_but_v5_is_unchanged(self):
        events = [
            {"user": "launch-creator", "creator": "current-creator",
             "is_buy": False, "sol_amount": 40},
            {"user": "external-seller", "creator": "current-creator",
             "is_buy": False, "sol_amount": 30},
            {"user": "external-buyer", "creator": "current-creator",
             "is_buy": True, "sol_amount": 20},
            {"user": "current-creator", "creator": "current-creator",
             "is_buy": False, "sol_amount": 10},
        ]
        self.assertEqual(mod.external_flow(events), (-50, 2))
        self.assertEqual(mod.external_flow(events, "launch-creator"), (-10, 1))

    def test_v6_launch_creator_filter_prevents_false_flow_invalidation(self):
        original = mod.BASE.sell_lamports
        try:
            mod.BASE.sell_lamports = lambda tokens, x, y, fee, slippage: 100_000_000
            entry = {"_slot": 1, "_ms": 1000, "_post": (1_000_000_000, 1_000_000_000)}
            chain = [
                {"slot": 1, "elapsed_ms": 1000, "post_state": [1_000_000_000, 1_000_000_000]},
                {"slot": 2, "elapsed_ms": 2000, "post_state": [1_000_000_000, 1_000_000_000],
                 "fee_basis_points": 95, "creator_fee_basis_points": 0,
                 "user": "launch-creator", "creator": "current-creator",
                 "is_buy": False, "sol_amount": 50_000_000},
                {"slot": 3, "elapsed_ms": 3000, "post_state": [1_000_000_000, 1_000_000_000],
                 "fee_basis_points": 95, "creator_fee_basis_points": 0,
                 "user": "external-seller", "creator": "current-creator",
                 "is_buy": False, "sol_amount": 50_000_000},
                # A later executable reserve state is required to model the exit fill.
                {"slot": 4, "elapsed_ms": 4000, "post_state": [1_000_000_000, 1_000_000_000],
                 "fee_basis_points": 95, "creator_fee_basis_points": 0},
            ]
            position = {
                "chain": chain, "entry": entry, "entry_pos": 0,
                "tokens": 1_000_000, "stake": 100_000_000,
                "entry_fee_bps": 95, "exit_horizon_ms": 0,
                "entry_exit_impact_bps": 1, "entry_exit_impact_bps_precise": 1,
                "launch_creator": "launch-creator",
            }
            v5 = mod.execute_policy(position, "adaptive_combined_v5_fee_independent",
                                    0, 95, 0, "event", 8.0, 0)
            v6 = mod.execute_policy(position, "adaptive_combined_v6_launch_creator_aware",
                                    0, 95, 0, "event", 8.0, 0)
            self.assertEqual(v5["reason"], "entry_flow_thesis_invalidated_v5_fee_independent")
            self.assertIsNone(v6.get("trigger"))
            self.assertEqual(v6["status"], "unresolved")
        finally:
            mod.BASE.sell_lamports = original


    def test_declared_launch_creator_is_immutable_and_excluded_from_external_flow(self):
        launch = {
            "mint": "mint-1", "mayhem_mode": False,
            "creator_arg": "declared-launch-creator",
            "creator": "legacy-creator", "create_payer": "payer-wallet",
        }
        rows = [
            {
                "status": "successful", "mayhem_mode": False,
                "mint": "mint-1", "slot": 10, "elapsed_ms": 100,
                "sol_amount": 50, "token_amount": 100,
                "virtual_sol_reserves": 1_000_000,
                "virtual_token_reserves": 2_000_000,
                "is_buy": False, "user": "declared-launch-creator",
                "creator": "mutated-trade-creator",
                "trade_event_creator": "mutated-trade-creator",
            },
            {
                "status": "successful", "mayhem_mode": False,
                "mint": "mint-1", "slot": 11, "elapsed_ms": 200,
                "sol_amount": 20, "token_amount": 40,
                "virtual_sol_reserves": 1_000_020,
                "virtual_token_reserves": 1_999_960,
                "is_buy": True, "user": "external-buyer",
                "creator": "mutated-trade-creator",
                "trade_event_creator": "mutated-trade-creator",
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            launches_path = Path(directory) / "launches.jsonl"
            events_path = Path(directory) / "trade_events.jsonl"
            launches_path.write_text(json.dumps(launch) + "\n", encoding="utf-8")
            events_path.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8")
            creator_map = mod.load_launch_creator_map(launches_path)
            self.assertEqual(creator_map["mint-1"], "declared-launch-creator")
            loaded = mod.BASE.load_raw(
                events_path, exit_horizon_ms=0, launch_creators=creator_map)
            by_user = {row["_wallet"]: row for row in loaded}
            self.assertFalse(by_user["declared-launch-creator"]["_external"])
            self.assertTrue(by_user["external-buyer"]["_external"])
            net, sells = mod.external_flow(
                loaded, launch_creator=creator_map["mint-1"])
            self.assertEqual(net, 20)
            self.assertEqual(sells, 0)

    def test_reconstructed_chain_entry_is_normalized_for_dynamic_replay(self):
        chain_event = {
            "input_line": 27, "slot": 123, "elapsed_ms": 2400,
            "post_state": [900_000, 1_800_000],
            "user": "later-transaction-row-wallet",
        }
        candidate = {"_wallet": "triggering-buyer"}
        entry = mod.normalize_chain_entry(chain_event, candidate)
        self.assertEqual(entry["_post"], (900_000, 1_800_000))
        self.assertEqual(entry["_slot"], 123)
        self.assertEqual(entry["_ms"], 2400)
        self.assertEqual(entry["_line"], 27)
        self.assertEqual(entry["_wallet"], "triggering-buyer")

    def test_dynamic_replay_requires_launch_identity_file(self):
        with self.assertRaises(ValueError):
            mod.load_launch_creator_map(None)


if __name__ == "__main__":
    unittest.main()
