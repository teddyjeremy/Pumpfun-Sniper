import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).parents[1] / "analysis" / "corrected_creator_sell_portfolio_audit.py"
SPEC = importlib.util.spec_from_file_location("creator_audit", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def event(slot, user, is_buy, sol, pre, post, fee=100, creator_fee=0):
    return {
        "slot": slot, "user": user, "is_buy": is_buy, "sol_amount": sol,
        "pre_state": pre, "post_state": post,
        "fee_basis_points": fee, "creator_fee_basis_points": creator_fee,
    }


class CorrectedCreatorExitTests(unittest.TestCase):
    def test_creator_exit_uses_post_entry_state_and_later_slot_fill(self):
        entry = event(10, "buyer", True, 1_000_000_000,
                      [30_000_000_000, 1_000_000_000_000],
                      [31_000_000_000, 970_000_000_000])
        sale = event(12, "creator", False, 400_000_000,
                     [31_000_000_000, 970_000_000_000],
                     [30_600_000_000, 982_000_000_000])
        fill = event(13, "other", True, 100_000_000,
                     [30_600_000_000, 982_000_000_000],
                     [30_700_000_000, 979_000_000_000])
        trade = {"status": "resolved", "stake_lamports": 10_000_000,
                 "exit_slot": 15, "exit_net_pct": -5.0}
        result = MODULE.creator_exit_counterfactual(
            trade, [entry, sale, fill], 0, "creator", 0.01
        )
        tokens = MODULE.buy_tokens(
            10_000_000, entry["post_state"][0], entry["post_state"][1], 100
        )
        proceeds = MODULE.sell_lamports(
            tokens, fill["post_state"][0], fill["post_state"][1], 100
        )
        expected = ((proceeds - 2 * MODULE.NETWORK_FEE_LAMPORTS) / 10_000_000 - 1) * 100
        self.assertEqual(result["exit_slot"], 13)
        self.assertAlmostEqual(result["exit_net_pct"], expected)

    def test_creator_sale_in_baseline_exit_slot_is_not_ordered_before_exit(self):
        entry = event(10, "buyer", True, 1_000_000_000,
                      [30_000_000_000, 1_000_000_000_000],
                      [31_000_000_000, 970_000_000_000])
        sale = event(15, "creator", False, 500_000_000,
                     [31_000_000_000, 970_000_000_000],
                     [30_500_000_000, 985_000_000_000])
        trade = {"status": "resolved", "stake_lamports": 10_000_000,
                 "exit_slot": 15, "exit_net_pct": -5.0}
        self.assertIsNone(MODULE.creator_exit_counterfactual(
            trade, [entry, sale], 0, "creator", 0.005
        ))

    def test_creator_sale_below_threshold_does_not_trigger(self):
        entry = event(10, "buyer", True, 1_000_000_000,
                      [30_000_000_000, 1_000_000_000_000],
                      [31_000_000_000, 970_000_000_000])
        sale = event(12, "creator", False, 100_000_000,
                     [31_000_000_000, 970_000_000_000],
                     [30_900_000_000, 973_000_000_000])
        trade = {"status": "resolved", "stake_lamports": 10_000_000,
                 "exit_slot": 15, "exit_net_pct": -5.0}
        self.assertIsNone(MODULE.creator_exit_counterfactual(
            trade, [entry, sale], 0, "creator", 0.005
        ))


if __name__ == "__main__":
    unittest.main()
