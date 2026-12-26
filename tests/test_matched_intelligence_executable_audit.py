import unittest
from analysis.matched_intelligence_executable_audit import rank, spearman, partial_spearman, summarize


class MatchedIntelligenceAuditTests(unittest.TestCase):
    def test_rank_averages_ties(self):
        self.assertEqual(rank([1, 1, 3]), [1.5, 1.5, 3.0])

    def test_spearman_monotonic(self):
        self.assertAlmostEqual(spearman([1, 2, 3], [5, 6, 7]), 1.0)

    def test_partial_controls_common_flow(self):
        rows = [{"x": i, "flow": i, "exit_net_pct": 2*i+1} for i in range(10)]
        self.assertIsNone(partial_spearman(rows, "x", ["flow"])["rho"])

    def test_unresolved_kept_separate(self):
        rows = [
            {"session": 1, "status": "resolved", "exit": "TP", "exit_net_pct": 4.0,
             "creator_net_sell": 1.0, "wallet_recurrence": 0.0, "net_buy_depth": 1.0,
             "unique_buyer_rate": 2.0, "price_impact": 0.2, "price_reclaim": 0.0,
             "buy_depth": 1.0, "sell_depth": 0.0, "effective_buyers": 2.0,
             "top_buyer_share": 0.5, "buy_acceleration": 0.0, "sell_acceleration": 0.0,
             "buy_flow_decay": 0.0, "late_net_flow": 0.0, "negative_net_flow": 0.0,
             "same_slot_buyer_breadth": 2.0},
            {"session": 1, "status": "unresolved", "exit": None, "exit_net_pct": None},
        ]
        result = summarize(rows, [{"session": 1, "matched": 2}])
        self.assertEqual(result["matched_cohort"], 2)
        self.assertEqual(result["resolved"], 1)
        self.assertEqual(result["unresolved"], 1)


if __name__ == "__main__":
    unittest.main()
