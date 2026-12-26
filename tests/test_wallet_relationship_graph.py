import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[1] / "analysis" / "build-wallet-relationship-graph.py"
spec = importlib.util.spec_from_file_location("wallet_relationship_graph", MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class WalletRelationshipTests(unittest.TestCase):
    def test_transfer_order_requires_strictly_earlier_slot(self):
        self.assertEqual(mod.classify_transfer_order(9,10),"strictly_pre_first_observed_trade")
        self.assertEqual(mod.classify_transfer_order(10,10),"same_slot_order_ambiguous")
        self.assertEqual(mod.classify_transfer_order(11,10),"after_first_observed_trade")
        self.assertEqual(mod.classify_transfer_order(None,10),"unknown_order")

if __name__ == "__main__":
    unittest.main()
