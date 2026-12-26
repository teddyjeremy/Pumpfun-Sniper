import unittest
from analysis.exit_gap_risk_audit import percentile, policy_audit


class ExitGapRiskAuditTests(unittest.TestCase):
    def test_percentile_uses_nearest_rank(self):
        self.assertEqual(percentile([1, 2, 3, 4, 5], 0.10), 1)
        self.assertEqual(percentile([1, 2, 3, 4, 5], 0.90), 5)

    def test_audit_keeps_unresolved_and_trigger_gap_separate(self):
        doc = {"policies": {"p": {
            "trades": [
                {"status":"resolved","trigger_to_fill_gap_pct_points":-6.0,
                 "trigger":{"trigger_net_pct":-10.0},"exit_net_pct":-16.0,
                 "stake_lamports":1000000000,"reason":"stop"},
                {"status":"unresolved","reason":"no_executable_post_entry_state"},
            ],
            "portfolio_exposure":{"peak_concurrent_positions":2,
                                  "peak_committed_stake_usd":2.0,
                                  "terminal_unresolved_stake_usd":1.0,
                                  "realized_net_pnl_usd":-0.16}
        }}}
        result = policy_audit(doc, "p")
        self.assertEqual(result["resolved"], 1)
        self.assertEqual(result["unresolved"], 1)
        self.assertEqual(result["trigger_to_fill_gap"]["gaps_worse_than_5pp"], 1)
        self.assertEqual(result["unresolved_reasons"]["no_executable_post_entry_state"], 1)


if __name__ == "__main__":
    unittest.main()
