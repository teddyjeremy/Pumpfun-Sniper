import unittest
from analysis.cross_session_creator_sell_persistence_audit import external_sequence_label

class ExternalSequenceLabelTests(unittest.TestCase):
    def test_buy_then_buy(self):
        self.assertEqual(external_sequence_label(0.01, 0.02), "buy_then_buy")

    def test_buy_then_sell(self):
        self.assertEqual(external_sequence_label(0.01, -0.02), "buy_then_sell")

    def test_sell_then_buy(self):
        self.assertEqual(external_sequence_label(-0.01, 0.02), "sell_then_buy")

    def test_sell_then_sell(self):
        self.assertEqual(external_sequence_label(-0.01, -0.02), "sell_then_sell")

if __name__ == "__main__":
    unittest.main()
