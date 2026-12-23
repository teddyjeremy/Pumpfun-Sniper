import unittest
from analysis.dynamic_regime_adaptation import CausalRobustNormalizer, RegimeGate, mixture_utility, shrinkage_threshold

class AdaptiveTests(unittest.TestCase):
    def test_no_future_leakage_and_prior_shrinkage(self):
        n = CausalRobustNormalizer({"flow":{"median":0.0,"scale":1.0}}, min_local=3, shrink_n=10)
        self.assertEqual(n.transform("flow", 2.0), 2.0)
        n.update("flow", 1.0); n.update("flow", 2.0)
        self.assertEqual(n.baseline("flow")["local_weight"], 0.0)
        n.update("flow", 3.0)
        self.assertGreater(n.baseline("flow")["local_weight"], 0.0)
        before = n.baseline("flow")["median"]
        n.update("flow", 100.0)
        self.assertNotEqual(n.baseline("flow")["median"], before)

    def test_robust_scale_resists_single_outlier(self):
        n = CausalRobustNormalizer({"x":{"median":0,"scale":1}}, min_local=5, shrink_n=1)
        for x in [1,1,1,1,1,1000]: n.update("x",x)
        self.assertLess(n.baseline("x")["scale"], 5)

    def test_gate_can_abstain_as_unknown(self):
        g = RegimeGate(temperature=1, unknown_below=.6, entropy_limit=1.5)
        self.assertEqual(g.predict({"a":1,"b":1})["state"], "unknown")
        self.assertEqual(g.predict({"a":8,"b":0})["state"], "a")

    def test_missing_expert_does_not_create_positive_utility(self):
        r = mixture_utility({"known":.5,"missing":.5},{"known":{"mean":.1,"sd":.01}})
        self.assertLess(r["lower_confidence_utility"], r["mean"])

    def test_threshold_shrinks_to_global_with_small_sample(self):
        x = shrinkage_threshold(1.0, 3.0, 1)
        self.assertGreater(x, 1.0)
        self.assertLess(x, 3.0)
        self.assertEqual(shrinkage_threshold(1.0, 3.0, 0), 1.0)

if __name__ == "__main__":
    unittest.main()
