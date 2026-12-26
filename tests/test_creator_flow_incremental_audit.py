import unittest
from analysis.creator_flow_incremental_audit import rank, corr, spearman, residualize


class CreatorFlowAuditTests(unittest.TestCase):
    def test_average_ranks_for_ties(self):
        self.assertEqual(rank([1, 1, 3]), [1.5, 1.5, 3.0])

    def test_perfect_spearman(self):
        self.assertAlmostEqual(spearman([1, 2, 3], [4, 5, 6]), 1.0)

    def test_residualization_removes_linear_rank_relation(self):
        x = [1.0, 2.0, 3.0, 4.0]
        y = [3.0, 5.0, 7.0, 9.0]
        residuals = residualize(y, x)
        self.assertTrue(all(abs(v) < 1e-9 for v in residuals))
        self.assertIsNone(corr(residuals, residuals))


if __name__ == "__main__":
    unittest.main()
