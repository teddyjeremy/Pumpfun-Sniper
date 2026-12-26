import importlib.util
import pathlib
import unittest

MODULE_PATH = pathlib.Path(__file__).parents[1] / "analysis" / "dynamic-exit-replay.py"
SPEC = importlib.util.spec_from_file_location("dynamic_exit_replay_risk_budget", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class RiskBudgetSizingTests(unittest.TestCase):
    def test_stress_loss_caps_stake_to_budget(self):
        max_stake = int(5 / 58 * MODULE.BASE.LAMPORTS)
        stake = MODULE.risk_budget_stake_lamports(
            max_stake, 58, 1000, 0.25, 100, 3)
        stake_usd = stake / MODULE.BASE.LAMPORTS * 58
        self.assertAlmostEqual(stake_usd, 2.5 / 3, places=3)
        self.assertAlmostEqual(stake_usd * 1.0 * 3, 2.5, places=3)

    def test_lower_assumed_loss_allows_larger_stake_but_respects_cap(self):
        max_stake = int(5 / 58 * MODULE.BASE.LAMPORTS)
        conservative = MODULE.risk_budget_stake_lamports(
            max_stake, 58, 1000, 0.25, 100, 3)
        less_conservative = MODULE.risk_budget_stake_lamports(
            max_stake, 58, 1000, 0.25, 50, 3)
        self.assertGreaterEqual(less_conservative, conservative)
        self.assertLessEqual(less_conservative, max_stake)

    def test_stake_scales_with_equity_and_risk_budget(self):
        cap = int(100 / 58 * MODULE.BASE.LAMPORTS)
        small = MODULE.risk_budget_stake_lamports(cap, 58, 1000, 0.1, 100, 3)
        large = MODULE.risk_budget_stake_lamports(cap, 58, 1000, 0.5, 100, 3)
        self.assertAlmostEqual(large / small, 5.0, places=3)


    def test_max_open_positions_divides_portfolio_budget(self):
        cap = int(100 / 58 * MODULE.BASE.LAMPORTS)
        one = MODULE.risk_budget_stake_lamports(cap, 58, 1000, 0.3, 100, 1)
        three = MODULE.risk_budget_stake_lamports(cap, 58, 1000, 0.3, 100, 3)
        self.assertAlmostEqual(one / three, 3.0, places=3)

    def test_unresolved_position_keeps_portfolio_slot_reserved(self):
        active = [{"exit_slot": None}, {"exit_slot": 100}]
        remaining, available = MODULE.reserve_portfolio_batch(active, 101, 1, 1)
        self.assertEqual(len(remaining), 1)
        self.assertFalse(available)

    def test_exit_in_same_slot_does_not_release_position(self):
        active = [{"exit_slot": 100}]
        remaining, available = MODULE.reserve_portfolio_batch(active, 100, 1, 1)
        self.assertEqual(len(remaining), 1)
        self.assertFalse(available)

    def test_exit_before_entry_slot_releases_position(self):
        active = [{"exit_slot": 99}]
        remaining, available = MODULE.reserve_portfolio_batch(active, 100, 1, 1)
        self.assertEqual(remaining, [])
        self.assertTrue(available)

    def test_same_slot_batch_is_abstained_atomically_when_capacity_insufficient(self):
        active = [{"exit_slot": None}]
        remaining, available = MODULE.reserve_portfolio_batch(active, 101, 2, 2)
        self.assertEqual(len(remaining), 1)
        self.assertFalse(available)

    def test_session_budget_subtracts_realized_losses_and_open_reserves(self):
        active = [{"reserved_risk_usd": 0.333},
                  {"reserved_risk_usd": 0.333}]
        available = MODULE.available_session_risk_usd(1.0, 0.231, active)
        self.assertAlmostEqual(available, 0.103, places=6)

    def test_session_budget_releases_exit_only_after_later_slot_and_books_loss(self):
        active = [
            {"exit_slot": 10, "stake_usd": 0.333, "exit_net_pct": -69.44,
             "reserved_risk_usd": 0.333},
            {"exit_slot": None, "stake_usd": 0.333, "exit_net_pct": 0,
             "reserved_risk_usd": 0.333},
        ]
        remaining, realized = MODULE.release_session_risk(active, 11, 0.0)
        self.assertEqual(len(remaining), 1)
        self.assertAlmostEqual(realized, 0.2312352, places=6)
        self.assertAlmostEqual(
            MODULE.available_session_risk_usd(1.0, realized, remaining),
            0.4357648, places=6)

    def test_session_budget_does_not_credit_realized_profits(self):
        active = [{"exit_slot": 10, "stake_usd": 0.333, "exit_net_pct": 10,
                   "reserved_risk_usd": 0.333}]
        remaining, realized = MODULE.release_session_risk(active, 11, 0.0)
        self.assertEqual(remaining, [])
        self.assertEqual(realized, 0.0)

    def test_dynamic_stake_uses_remaining_session_budget(self):
        max_stake = int(5 / 58 * MODULE.BASE.LAMPORTS)
        full = MODULE.stake_for_risk_allocation(max_stake, 58, 1/3, 100)
        reduced = MODULE.stake_for_risk_allocation(max_stake, 58, 0.1, 100)
        self.assertLess(reduced, full)
        self.assertAlmostEqual(reduced / MODULE.BASE.LAMPORTS * 58, 0.1, places=3)

    def test_portfolio_exposure_sums_each_position_actual_reserved_risk(self):
        entries = [
            {"entry":{"_slot":10,"_ms":None},"stake":int(0.2/58*MODULE.BASE.LAMPORTS),
             "planned_stress_loss_usd":0.333},
            {"entry":{"_slot":11,"_ms":None},"stake":int(0.3/58*MODULE.BASE.LAMPORTS),
             "planned_stress_loss_usd":0.333},
        ]
        results = [
            {"status":"unresolved","actual_stake_lamports":entries[0]["stake"],
             "reserved_stress_loss_usd":0.2,"mark_history":[]},
            {"status":"unresolved","actual_stake_lamports":entries[1]["stake"],
             "reserved_stress_loss_usd":0.3,"mark_history":[]},
        ]
        exposure = MODULE.portfolio_exposure_summary(entries,results,58,12)
        self.assertAlmostEqual(exposure["terminal_reserved_stress_loss_usd"],0.5,places=6)

    def test_invalid_risk_parameters_rejected(self):
        cap = int(5 / 58 * MODULE.BASE.LAMPORTS)
        for equity, risk, stress in [(0, 0.25, 100), (1000, 0, 100),
                                     (1000, 0.25, 0), (1000, 0.25, 101)]:
            with self.assertRaises(ValueError):
                MODULE.risk_budget_stake_lamports(cap, 58, equity, risk, stress, 3)


if __name__ == "__main__":
    unittest.main()
