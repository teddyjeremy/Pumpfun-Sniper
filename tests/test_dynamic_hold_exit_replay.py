import unittest

from analysis.dynamic_hold_exit_replay import buy_tokens, replay_one, sell_tokens


class DynamicHoldExitReplayTests(unittest.TestCase):
    def test_fee_aware_quotes_apply_slippage(self):
        gross = buy_tokens(15_000_000, 100_000_000_000, 100_000_000_000_000, 100, 0)
        slipped = buy_tokens(15_000_000, 100_000_000_000, 100_000_000_000_000, 100, 100)
        self.assertIsNotNone(gross)
        self.assertLess(slipped, gross)
        gross_out = sell_tokens(gross, 100_000_000_000, 100_000_000_000_000, 100, 0)
        slipped_out = sell_tokens(gross, 100_000_000_000, 100_000_000_000_000, 100, 100)
        self.assertLess(slipped_out, gross_out)

    def test_dynamic_flow_exit_requires_two_consecutive_windows(self):
        component = "mint:1"
        entry = {
            "mint": "mint",
            "as_of_chain_component_id": component,
        }
        states = {
            component: {
                1: {"slot": 101, "fee_bps": 100,
                    "post_virtual_sol_reserves": 100_000_000_000,
                    "post_virtual_token_reserves": 100_000_000_000_000},
                2: {"slot": 102, "fee_bps": 100,
                    "post_virtual_sol_reserves": 100_000_000_000,
                    "post_virtual_token_reserves": 100_000_000_000_000},
                3: {"slot": 103, "fee_bps": 100,
                    "post_virtual_sol_reserves": 100_000_000_000,
                    "post_virtual_token_reserves": 100_000_000_000_000},
                4: {"slot": 104, "fee_bps": 100,
                    "post_virtual_sol_reserves": 100_000_000_000,
                    "post_virtual_token_reserves": 100_000_000_000_000},
            }
        }
        decisions = {
            component: {
                2: {"features": {"recent_5_event_external_count": 5,
                                 "recent_5_event_external_net_sol": -0.2,
                                 "recent_5_event_external_sell_count": 2}},
                3: {"features": {"recent_5_event_external_count": 5,
                                 "recent_5_event_external_net_sol": -0.1,
                                 "recent_5_event_external_sell_count": 3}},
            }
        }
        result = replay_one(
            entry, decisions, states,
            entry_delay_events=0, exit_delay_events=1,
            slippage_bps=0, stake_lamports=15_000_000,
            network_fee_lamports=65_000,
            hard_stop_pct=12, trail_activation_pct=12,
            trail_giveback_fraction=0.35,
            stagnation_events=0, stagnation_progress_pct=5,
            stagnation_current_pct=5, flow_confirmation_windows=2,
        )
        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["reason"],
                         "confirmed_flow_exhaustion_before_trailing_activation")
        self.assertEqual(result["exit_trigger_position"], 3)
        self.assertEqual(result["exit_fill_position"], 4)

    def test_progress_aware_time_exit_closes_stagnant_trade_after_ten_events(self):
        component = "mint:stagnant"
        entry = {"mint": "stagnant", "as_of_chain_component_id": component}
        states = {component: {}}
        decisions = {component: {}}
        for position in range(1, 13):
            states[component][position] = {
                "slot": 300 + position, "fee_bps": 100,
                "post_virtual_sol_reserves": 100_000_000_000,
                "post_virtual_token_reserves": 100_000_000_000_000,
            }
            if position >= 2:
                decisions[component][position] = {"features": {
                    "recent_5_event_external_count": 5,
                    "recent_5_event_external_net_sol": 0.1,
                    "recent_5_event_external_sell_count": 0,
                }}
        result = replay_one(
            entry, decisions, states,
            entry_delay_events=0, exit_delay_events=1,
            slippage_bps=0, stake_lamports=15_000_000,
            network_fee_lamports=65_000,
            hard_stop_pct=1000, trail_activation_pct=1000,
            trail_giveback_fraction=0.35,
            stagnation_events=10, stagnation_progress_pct=5,
            stagnation_current_pct=5, flow_confirmation_windows=2,
        )
        self.assertEqual(result["status"], "resolved")
        self.assertEqual(result["reason"], "progress_aware_stagnation_exit")
        self.assertEqual(result["exit_trigger_position"], 11)
        self.assertEqual(result["exit_fill_position"], 12)

    def test_progressing_trade_is_not_closed_by_stagnation_timer(self):
        component = "mint:momentum"
        entry = {"mint": "momentum", "as_of_chain_component_id": component}
        states = {component: {}}
        decisions = {component: {}}
        for position in range(1, 16):
            sol_reserve = 110_000_000_000 if position >= 2 else 100_000_000_000
            states[component][position] = {
                "slot": 400 + position, "fee_bps": 100,
                "post_virtual_sol_reserves": sol_reserve,
                "post_virtual_token_reserves": 100_000_000_000_000,
            }
            if position >= 2:
                negative = position >= 13
                decisions[component][position] = {"features": {
                    "recent_5_event_external_count": 5,
                    "recent_5_event_external_net_sol": -0.1 if negative else 0.1,
                    "recent_5_event_external_sell_count": 2 if negative else 0,
                }}
        result = replay_one(
            entry, decisions, states,
            entry_delay_events=0, exit_delay_events=1,
            slippage_bps=0, stake_lamports=15_000_000,
            network_fee_lamports=65_000,
            hard_stop_pct=1000, trail_activation_pct=1000,
            trail_giveback_fraction=0.35,
            stagnation_events=10, stagnation_progress_pct=5,
            stagnation_current_pct=5, flow_confirmation_windows=2,
        )
        self.assertEqual(result["status"], "resolved")
        self.assertEqual(
            result["reason"],
            "confirmed_flow_exhaustion_before_trailing_activation",
        )
        self.assertEqual(result["exit_trigger_position"], 14)

    def test_unresolved_exit_delay_is_not_counted_as_flat(self):
        component = "mint:2"
        entry = {"mint": "mint2", "as_of_chain_component_id": component}
        states = {component: {
            1: {"slot": 201, "fee_bps": 100,
                "post_virtual_sol_reserves": 100_000_000_000,
                "post_virtual_token_reserves": 100_000_000_000_000},
            2: {"slot": 202, "fee_bps": 100,
                "post_virtual_sol_reserves": 100_000_000_000,
                "post_virtual_token_reserves": 100_000_000_000_000},
        }}
        decisions = {component: {
            2: {"features": {"recent_5_event_external_count": 5,
                             "recent_5_event_external_net_sol": -0.1,
                             "recent_5_event_external_sell_count": 2}},
        }}
        result = replay_one(
            entry, decisions, states,
            entry_delay_events=0, exit_delay_events=1,
            slippage_bps=0, stake_lamports=15_000_000,
            network_fee_lamports=65_000,
            hard_stop_pct=12, trail_activation_pct=12,
            trail_giveback_fraction=0.35,
            stagnation_events=0, stagnation_progress_pct=5,
            stagnation_current_pct=5, flow_confirmation_windows=1,
        )
        self.assertEqual(result["status"], "unresolved")
        self.assertEqual(result["reason"], "exit_delay_exceeds_observed_chain")


if __name__ == "__main__":
    unittest.main()
