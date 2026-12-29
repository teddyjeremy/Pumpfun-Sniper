import unittest
from analysis.run15_creator_sell_state_transition_audit import classify_state

class CreatorSellStateTransitionTests(unittest.TestCase):
    def test_nonpositive_immediate_flow(self):
        self.assertEqual(classify_state(0.0, 2.0, 3.0), "creator_sell_nonpositive_immediate_flow")
        self.assertEqual(classify_state(-0.1, 2.0, 3.0), "creator_sell_nonpositive_immediate_flow")

    def test_immediate_absorption_that_fades(self):
        self.assertEqual(classify_state(1.0, 0.0, 2.0), "creator_sell_immediate_absorption_fades")
        self.assertEqual(classify_state(1.0, -0.1, -2.0), "creator_sell_immediate_absorption_fades")

    def test_sustained_flow_but_reserve_unobserved(self):
        self.assertEqual(classify_state(1.0, 0.1, None), "creator_sell_sustained_flow_reserve_unobserved")

    def test_sustained_flow_and_stable_reserve(self):
        self.assertEqual(classify_state(1.0, 0.1, 0.0), "creator_sell_sustained_flow_stable_or_improving_reserve")
        self.assertEqual(classify_state(1.0, 0.1, 4.2), "creator_sell_sustained_flow_stable_or_improving_reserve")

    def test_sustained_flow_but_deteriorating_reserve(self):
        self.assertEqual(classify_state(1.0, 0.1, -0.01), "creator_sell_sustained_flow_deteriorating_reserve")

if __name__ == "__main__":
    unittest.main()
