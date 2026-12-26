import unittest
from analysis.risk_budget_sizing_audit import audit_document


class RiskBudgetAuditTests(unittest.TestCase):
    def test_cumulative_budget_multiple_and_resolved_returns(self):
        document = {
            "metadata": {"account_equity_usd":1000,"portfolio_risk_budget_pct":0.1},
            "policies": {"adaptive_trailing_stop_v2": {
                "trades": [
                    {"status":"resolved","stake_lamports":10000000,
                     "exit_net_pct":-10,"planned_stress_loss_usd":0.58},
                    {"status":"unresolved","stake_lamports":5000000,
                     "last_mark_net_pct":None,"planned_stress_loss_usd":0.29},
                    {"status":"abstained","stake_lamports":0},
                ],
                "portfolio_exposure": {
                    "realized_loss_usd":0.058,
                    "terminal_reserved_stress_loss_usd":0.29,
                    "realized_loss_plus_terminal_reserved_risk_usd":0.348,
                    "peak_concurrent_positions":1,
                }
            }}
        }
        result=audit_document(document,58)
        self.assertEqual(result["resolved"],1)
        self.assertEqual(result["resolved_mean_net_pct"],-10)
        self.assertAlmostEqual(result["risk_budget_usd"],1)
        self.assertAlmostEqual(result["realized_plus_open_risk_as_budget_multiple"],0.348)

    def test_unresolved_unmarked_stake_is_not_zero_loss(self):
        document = {"policies": {"adaptive_trailing_stop_v2": {
            "trades": [
                {"status":"resolved","stake_lamports":1000000000,
                 "exit_net_pct":-20,"planned_stress_loss_usd":10},
                {"status":"unresolved","stake_lamports":2000000000,
                 "last_mark_net_pct":None,"planned_stress_loss_usd":20},
            ],
            "portfolio_exposure":{"peak_concurrent_positions":2,
                                  "peak_committed_stake_usd":3.0}
        }}}
        result = audit_document(document, 58)
        self.assertEqual(result["unresolved_without_post_entry_mark"], 1)
        self.assertAlmostEqual(result["unmarked_unresolved_stake_usd"], 116.0)
        self.assertEqual(result["positions_exceeding_planned_stress_budget"], 1)
        self.assertAlmostEqual(result["largest_budget_breach_multiple"], 1.16)

    def test_loss_exceeding_per_position_budget_is_flagged(self):
        document = {"policies": {"adaptive_trailing_stop_v2": {
            "trades": [
                {"status":"resolved","stake_lamports":1000000000,
                 "exit_net_pct":-50,"planned_stress_loss_usd":10},
            ], "portfolio_exposure":{}
        }}}
        result = audit_document(document, 58)
        self.assertEqual(result["positions_exceeding_planned_stress_budget"], 1)
        self.assertAlmostEqual(result["largest_budget_breach_multiple"], 2.9)

    def test_unresolved_mark_is_diagnostic_not_realized_pnl(self):
        document = {"policies": {"adaptive_trailing_stop_v2": {
            "trades": [
                {"status":"unresolved","stake_lamports":1000000000,
                 "last_mark_net_pct":-30,"planned_stress_loss_usd":58}
            ], "portfolio_exposure":{}
        }}}
        result = audit_document(document, 58)
        self.assertEqual(result["realized_net_pnl_usd"], 0)
        self.assertAlmostEqual(result["sum_observed_position_losses_usd"], 17.4)


    def test_audit_uses_requested_adaptive_policy(self):
        trade = {"status":"resolved","stake_lamports":10000000,
                 "exit_net_pct":-5,"planned_stress_loss_usd":0.58}
        document = {"policies": {
            "adaptive_trailing_stop_v2": {"trades":[trade],
                "portfolio_exposure":{"realized_net_pnl_usd":-0.029}},
            "adaptive_combined_v3": {"trades":[
                {"status":"resolved","stake_lamports":10000000,
                 "exit_net_pct":-2,"planned_stress_loss_usd":0.58}],
                "portfolio_exposure":{"realized_net_pnl_usd":-0.012}}
        }}
        result = audit_document(document, 58, "adaptive_combined_v3")
        self.assertEqual(result["policy"], "adaptive_combined_v3")
        self.assertEqual(result["resolved_mean_net_pct"], -2)

    def test_audit_rejects_missing_policy(self):
        with self.assertRaises(ValueError):
            audit_document({"policies": {}}, 58, "adaptive_combined_v3")


if __name__ == "__main__":
    unittest.main()
