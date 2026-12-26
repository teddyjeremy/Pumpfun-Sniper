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


    def test_same_transaction_buy_precedes_exact_wallet_token_transfer(self):
        parsed = [
            {"instructionName":"buy_v3","instructionIndex":3,"innerInstructionIndex":15,
             "decoded":{"accounts":[{"name":"base_mint","pubkey":"MintA"},
                                    {"name":"user","pubkey":"WalletA"}]}},
            {"instructionName":"transfer_checked","instructionIndex":3,"innerInstructionIndex":16,
             "decoded":{"args":{"amount":"1000"},
                        "accounts":[{"name":"source_account","pubkey":"TokenA"},
                                   {"name":"destination_account","pubkey":"TokenB"},
                                   {"name":"mint","pubkey":"MintA"}]}},
        ]
        transfer = {"rawTokenAmount":1000,"fromTokenAccount":"TokenA",
                    "toTokenAccount":"TokenB","mint":"MintA","fromUserAccount":"WalletA"}
        result = mod.buy_before_token_transfer(parsed, transfer)
        self.assertTrue(result["matched_transfer_instruction"])
        self.assertTrue(result["same_transaction_buy_before_transfer"])
        self.assertEqual(result["buy_instruction_index"],15)
        self.assertEqual(result["transfer_instruction_index"],16)

if __name__ == "__main__":
    unittest.main()
